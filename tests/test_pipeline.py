"""Guard the shared-production lock against verification/deployment races."""
import json
from pathlib import Path


def test_deploy_and_verify_hold_one_stage_lock_in_order():
    stages = json.loads(Path('pipeline/pipeline.json').read_text())['pipeline']['stages']
    actions = {action['name']: (stage_index, action)
               for stage_index, stage in enumerate(stages) for action in stage['actions']}
    deploy_stage, deploy = actions['Deploy']
    verify_stage, verify = actions['Verify']
    assert deploy_stage == verify_stage, 'A separate Verify stage permits a later Deploy to overwrite the site during verification'
    assert deploy['runOrder'] < verify['runOrder']
    assert deploy['inputArtifacts'] == verify['inputArtifacts'] == [{'name':'BuildArtifact'}]
