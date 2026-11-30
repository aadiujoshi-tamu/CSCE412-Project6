"""Generate the reviewable CloudFormation definition from pipeline/pipeline.json."""
import copy
import json
from pathlib import Path

ref = lambda name: {'Ref': name}
sub = lambda text: {'Fn::Sub': text}
att = lambda name, attr='Arn': {'Fn::GetAtt': [name, attr]}

def context(why, *must):
    return {'com.aws.cloudformation.Context': {'why': why, 'must': list(must)}}

def statement(actions, resources, **extra):
    return {'Effect': 'Allow', 'Action': actions, 'Resource': resources, **extra}

def resource(kind, properties, why, *must):
    return {'Type': kind, 'Metadata': context(why, *must), 'Properties': properties}

def role(service, source, statements, why):
    trust = {'Version':'2012-10-17', 'Statement':[{'Effect':'Allow','Principal':{'Service':service},'Action':'sts:AssumeRole','Condition':{'StringEquals':{'aws:SourceAccount':ref('AWS::AccountId')},'ArnLike':{'aws:SourceArn':sub(source)}}}]}
    return resource('AWS::IAM::Role', {'AssumeRolePolicyDocument':trust,'Policies':[{'PolicyName':'Project6Access','PolicyDocument':{'Version':'2012-10-17','Statement':statements}}]}, why, 'Trust only this account and the named pipeline/build projects; scope resource permissions.')

def main():
    template = {'AWSTemplateFormatVersion':'2010-09-09', 'Description':'Project 6 agent-assisted GitHub CI/CD for an existing private S3/CloudFront website; preserves the existing hosting resources.',
      'Metadata':{'AWSToolsMetrics':{'AWSAgentToolkit':'aws-cloudformation@3'}},
      'Parameters':{
        'ConnectionArn':{'Type':'String','AllowedPattern':'arn:aws:(codeconnections|codestar-connections):.*:connection/.*'},
        'WebsiteBucket':{'Type':'String','Default':'csce412aadiujoshi-shop-site'},
        'DistributionId':{'Type':'String','Default':'E17P4IRE3QA351'},
        'SiteDomain':{'Type':'String','Default':'csce412aadiujoshi.shop'},
        'Repository':{'Type':'String','Default':'aadiujoshi-tamu/CSCE412-Project6'},
      }, 'Resources':{}, 'Outputs':{}}
    resources=template['Resources']
    resources['ArtifactKey']=resource('AWS::KMS::Key', {'Description':'Encrypt Project 6 artifacts and agent/build logs','EnableKeyRotation':True,'KeyPolicy':{'Version':'2012-10-17','Statement':[
        {'Sid':'EnableAccountIAM','Effect':'Allow','Principal':{'AWS':sub('arn:${AWS::Partition}:iam::${AWS::AccountId}:root')},'Action':'kms:*','Resource':'*'},
        {'Sid':'CloudWatchEncryption','Effect':'Allow','Principal':{'Service':sub('logs.${AWS::Region}.amazonaws.com')},'Action':['kms:Encrypt','kms:Decrypt','kms:ReEncrypt*','kms:GenerateDataKey*','kms:DescribeKey'],'Resource':'*','Condition':{'ArnLike':{'kms:EncryptionContext:aws:logs:arn':sub('arn:${AWS::Partition}:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/reliable-site-*')}}}
    ]}}, 'Retained key protects release artifacts and CloudWatch agent logs.', 'Keep the key while retained artifacts exist.')
    resources['ArtifactKey'].update(DeletionPolicy='Retain',UpdateReplacePolicy='Retain')
    resources['Artifacts']=resource('AWS::S3::Bucket', {
        'BucketName':sub('${AWS::StackName}-artifacts-${AWS::AccountId}-${AWS::Region}'),
        'PublicAccessBlockConfiguration':{k:True for k in ['BlockPublicAcls','IgnorePublicAcls','BlockPublicPolicy','RestrictPublicBuckets']},
        'VersioningConfiguration':{'Status':'Enabled'},
        'BucketEncryption':{'ServerSideEncryptionConfiguration':[{'ServerSideEncryptionByDefault':{'SSEAlgorithm':'aws:kms','KMSMasterKeyID':att('ArtifactKey')},'BucketKeyEnabled':True}]}
    }, 'Separate immutable-by-release-SHA archives and evidence from public site assets.', 'Keep private and encrypted; retain data when stack is removed.')
    resources['Artifacts'].update(DeletionPolicy='Retain',UpdateReplacePolicy='Retain')
    resources['ArtifactBucketPolicy']=resource('AWS::S3::BucketPolicy', {'Bucket':ref('Artifacts'),'PolicyDocument':{'Version':'2012-10-17','Statement':[{'Effect':'Deny','Principal':'*','Action':'s3:*','Resource':[att('Artifacts'),sub('${Artifacts.Arn}/*')],'Condition':{'Bool':{'aws:SecureTransport':'false'}}}]}}, 'Reject unencrypted transport.', 'Allow only HTTPS.')
    artifact_access=[statement(['s3:GetBucketLocation','s3:GetBucketVersioning','s3:GetBucketAcl','s3:ListBucket'],att('Artifacts')),statement(['s3:GetObject','s3:GetObjectVersion','s3:PutObject','s3:PutObjectAcl'],sub('${Artifacts.Arn}/*')),statement(['kms:Decrypt','kms:Encrypt','kms:GenerateDataKey','kms:DescribeKey'],att('ArtifactKey'))]
    log_access=statement(['logs:CreateLogStream','logs:PutLogEvents'],sub('arn:${AWS::Partition}:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/reliable-site-*:log-stream:*'))
    model_access=statement(['bedrock:InvokeModel'],sub('arn:${AWS::Partition}:bedrock:${AWS::Region}::foundation-model/amazon.nova-micro-v1:0'))
    reports=statement(['codebuild:CreateReportGroup','codebuild:CreateReport','codebuild:UpdateReport','codebuild:BatchPutTestCases','codebuild:BatchPutCodeCoverages'],sub('arn:${AWS::Partition}:codebuild:${AWS::Region}:${AWS::AccountId}:report-group/reliable-site-build-*'))
    resources['BuildRole']=role('codebuild.amazonaws.com','arn:${AWS::Partition}:codebuild:${AWS::Region}:${AWS::AccountId}:project/reliable-site-*', artifact_access+[log_access,model_access,reports], 'Build and verification can invoke Nova and write evidence; cannot change the website origin.')
    resources['DeployRole']=role('codebuild.amazonaws.com','arn:${AWS::Partition}:codebuild:${AWS::Region}:${AWS::AccountId}:project/reliable-site-deploy',artifact_access+[log_access,
        statement(['s3:ListBucket'],sub('arn:${AWS::Partition}:s3:::${WebsiteBucket}')),
        statement(['s3:GetObject','s3:PutObject','s3:DeleteObject'],sub('arn:${AWS::Partition}:s3:::${WebsiteBucket}/*')),
        statement(['cloudfront:CreateInvalidation','cloudfront:GetInvalidation'],sub('arn:${AWS::Partition}:cloudfront::${AWS::AccountId}:distribution/${DistributionId}'))], 'Deploy can synchronize only the existing site and invalidate only its distribution.')
    use_connection=statement(['codeconnections:UseConnection','codestar-connections:UseConnection'],ref('ConnectionArn'),Condition={'StringEqualsIfExists':{'codeconnections:FullRepositoryId':ref('Repository'),'codeconnections:ProviderAction':['GetBranch','GetCommit','GetRepository','GitPull','StartUploadArchiveToS3','GetUploadArchiveToS3Status','ListBranches','ListCommitFiles','GetFile','GetFolder']}})
    # ProviderAction identifies provider API operations, not IAM read/write verbs.
    # Repository and the allowlist of read-only provider actions constrain the connection.
    archive_status=statement(['codeconnections:UseConnection','codestar-connections:UseConnection'],ref('ConnectionArn'),Condition={'StringEquals':{'codeconnections:ProviderAction':'GetUploadArchiveToS3Status'}})
    resources['PipelineRole']=role('codepipeline.amazonaws.com','arn:${AWS::Partition}:codepipeline:${AWS::Region}:${AWS::AccountId}:reliable-static-site',artifact_access+[
        statement(['codebuild:StartBuild','codebuild:BatchGetBuilds'],[sub('arn:${AWS::Partition}:codebuild:${AWS::Region}:${AWS::AccountId}:project/reliable-site-'+s) for s in ['build','deploy','verify']]),use_connection,archive_status], 'Pipeline can read the selected GitHub repository and run only the three project builds.')
    for suffix, logical in [('build','Build'),('deploy','Deploy'),('verify','Verify')]:
        log_id=logical+'Logs'
        resources[log_id]=resource('AWS::Logs::LogGroup', {'LogGroupName':'/aws/codebuild/reliable-site-'+suffix,'RetentionInDays':14,'KmsKeyId':att('ArtifactKey')}, 'Keep stage output and agent events available for the live demonstration.', 'Encrypt logs and limit retention.')
        resources[logical+'Project']=resource('AWS::CodeBuild::Project', {
            'Name':'reliable-site-'+suffix, 'ServiceRole':att('DeployRole' if suffix=='deploy' else 'BuildRole'),
            'Source':{'Type':'CODEPIPELINE','BuildSpec':f'pipeline/buildspec-{suffix}.yml'},
            'Artifacts':{'Type':'CODEPIPELINE'},'EncryptionKey':att('ArtifactKey'),
            'Environment':{'Type':'LINUX_CONTAINER','ComputeType':'BUILD_GENERAL1_SMALL','Image':'aws/codebuild/standard:7.0','PrivilegedMode':False,
                'EnvironmentVariables':[{'Name':k,'Value':v,'Type':'PLAINTEXT'} for k,v in {'AWS_REGION':ref('AWS::Region'),'WEBSITE_BUCKET':ref('WebsiteBucket'),'ARTIFACT_BUCKET':ref('Artifacts'),'CLOUDFRONT_DISTRIBUTION_ID':ref('DistributionId'),'SITE_DOMAIN':ref('SiteDomain'),'BEDROCK_MODEL_ID':'amazon.nova-micro-v1:0'}.items()]},
            'TimeoutInMinutes':15,'QueuedTimeoutInMinutes':30,
            'LogsConfig':{'CloudWatchLogs':{'Status':'ENABLED','GroupName':ref(log_id)}}
        }, 'Isolated stage runner with no GitHub secret and no inbound network service.', 'Source comes from CodePipeline; deploy only after tests pass.')
    pipeline=copy.deepcopy(json.loads(Path('pipeline/pipeline.json').read_text())['pipeline'])
    pipeline.pop('version',None)
    # CloudFormation uses PascalCase, the CLI definition uses lowerCamelCase.
    caps={'name':'Name','roleArn':'RoleArn','artifactStore':'ArtifactStore','type':'Type','location':'Location','pipelineType':'PipelineType','executionMode':'ExecutionMode','stages':'Stages','actions':'Actions','actionTypeId':'ActionTypeId','category':'Category','owner':'Owner','provider':'Provider','version':'Version','configuration':'Configuration','outputArtifacts':'OutputArtifacts','inputArtifacts':'InputArtifacts','runOrder':'RunOrder','namespace':'Namespace','triggers':'Triggers','providerType':'ProviderType','gitConfiguration':'GitConfiguration','sourceActionName':'SourceActionName','push':'Push','branches':'Branches','includes':'Includes'}
    def convert(value, config=False):
        if isinstance(value,list): return [convert(v,config) for v in value]
        if isinstance(value,dict): return {(k if config else caps.get(k,k)):convert(v, config or k=='configuration') for k,v in value.items()}
        return value
    props=convert(pipeline)
    props['RoleArn']=att('PipelineRole');props['ArtifactStore']={'Type':'S3','Location':ref('Artifacts'),'EncryptionKey':{'Type':'KMS','Id':att('ArtifactKey')}}
    props['Stages'][0]['Actions'][0]['Configuration'].update(ConnectionArn=ref('ConnectionArn'),FullRepositoryId=ref('Repository'))
    project_resources={'reliable-site-build':'BuildProject','reliable-site-deploy':'DeployProject','reliable-site-verify':'VerifyProject'}
    for stage in props['Stages'][1:]:
        for action in stage['Actions']:
            action['Configuration']['ProjectName']=ref(project_resources[action['Configuration']['ProjectName']])
    resources['Pipeline']=resource('AWS::CodePipeline::Pipeline',props, 'Keep deployment and verification in one locked Release stage.', 'Deploy then verify under the same stage lock; use the source SHA and verify the edge-served release before promotion.')
    resources['Pipeline']['DependsOn']=['ArtifactBucketPolicy']
    template['Outputs']={
        'ArtifactBucket':{'Value':ref('Artifacts'),'Description':'Private release archives, test reports and agent JSONL logs'},
        'PipelineName':{'Value':ref('Pipeline'),'Description':'GitHub main branch delivery pipeline'},
        'PipelineURL':{'Value':sub('https://${AWS::Region}.console.aws.amazon.com/codesuite/codepipeline/pipelines/${Pipeline}/view?region=${AWS::Region}'),'Description':'Live pipeline console'},
    }
    Path('pipeline/stack.json').write_text(json.dumps(template,indent=2)+'\n')

if __name__=='__main__': main()
