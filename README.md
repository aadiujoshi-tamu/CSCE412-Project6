# Project 6: AI-agent-assisted CI/CD

Five Python specialist agents use Amazon Bedrock Converse (Nova Micro) to assist website implementation, test interpretation, production verification, diagnosis and recovery planning. A typed coordinator passes results between agents. Real tool calls, messages, model responses, request IDs and token usage are retained as JSONL evidence.

The five-page Project 5 website is delivered through:

```text
GitHub main → Source → BuildTest → Release [CodeBuild Deploy → CodeBuild Verify]
                                                   private S3 → CloudFront → custom domain
```

Website: https://csce412aadiujoshi.shop

**Start with [DEMO_GUIDE.md](DEMO_GUIDE.md)** for the two-minute walkthrough, classroom commands and implementation questions.

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # only on a fresh checkout; preserve existing configured .env
```

Fill in the application settings. AWS authentication uses the normal CLI/SDK credential chain; do not put access keys in the repository. Run from the repository root:

```bash
python -m pytest -q
python -m agents.run demo
python scripts/show_logs.py --latest demo
```

## Agent-assisted classroom update

```bash
python -m agents.run propose --request 'The actual change requested by the instructor'
# Review the printed diff and artifacts/change-proposal.json.
python -m agents.run apply
# Inspect git diff and the site in a local browser.
python -m agents.run publish --message 'Implement classroom website update'
# Wait for all pipeline stages to succeed.
python -m agents.run verify --sha "$(git rev-parse HEAD)"
```

`publish` is explicit approval to commit and push reviewed website changes. It commits only changes under `site/` and blocks unrelated tracked edits. Infrastructure edits are reviewed separately. Proposed edits are validated against an existing-file allowlist, exact text matches and original file hashes. AI never controls a shell command or overrides a deterministic test result.

## AWS infrastructure

`pipeline/stack.json` is the deployable CloudFormation definition. It adds a private KMS-encrypted, versioned artifact bucket; scoped IAM service roles; three CodeBuild projects and encrypted CloudWatch log groups; and a V2 QUEUED CodePipeline. Deploy and Verify are ordered actions in one Release stage so its lock prevents another release from overwriting production during verification. Existing S3 website hosting, CloudFront OAC, DNS and certificate remain externally managed. `pipeline/make_template.py` regenerates it from `pipeline/pipeline.json`.

A GitHub CodeConnection must be authorized in the AWS console before deployment. With the connection ARN configured:

```bash
python pipeline/make_template.py
aws cloudformation deploy --stack-name csce412-project6 --template-file pipeline/stack.json --capabilities CAPABILITY_IAM --parameter-overrides ConnectionArn=YOUR_AVAILABLE_CONNECTION_ARN --region us-east-1
```

The old `pipeline/iam-policies/` files and direct CLI pipeline JSON are example scaffolds. The stack is the source of truth for deployed permissions and infrastructure. Model invocation permission is scoped to Nova Micro. Only the deployment role can modify the website bucket and invalidate its distribution; build and verification cannot modify the origin. The pipeline role reads only the chosen repository and starts the three named projects.

## Evidence and recovery

- Local agent evidence: `logs/*.jsonl` (ignored by Git).
- CI evidence: encrypted CloudWatch groups `/aws/codebuild/reliable-site-{build,deploy,verify}` and private S3 `agent-logs/<sha>/`.
- Tests: JUnit in `artifacts/junit.xml`, CodeBuild reports and private S3 `test-reports/<sha>/`.
- Release identity: public `release.json` stamped with the GitHub source SHA, explicitly passed across every stage.
- Archives: private S3 `releases/<sha>.zip`; passing releases copied to `known-good/<sha>.zip` and promoted through `known-good.json`.
- Status: private S3 `deployments/<sha>.json`.

Tests gate deployment. Verification checks the edge-served SHA, five primary pages, HTTPS redirect, custom 404 and direct S3 denial. A failed verification stops promotion. The recovery agent proposes a verified SHA; an operator explicitly runs `scripts/rollback.py` to restore it. Automatic rollback is not implemented. Tests cover structural and safety contracts, not every browser interaction.

Local schema/safety tests use a fake model to avoid AWS calls; a real `demo` run is required as evidence of functioning Bedrock-backed agents. Never present test doubles as real invocation logs.
