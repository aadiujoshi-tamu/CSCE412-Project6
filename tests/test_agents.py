import hashlib
import json
from pathlib import Path
import pytest
from agents.base import Task
from agents.changes import ChangeProposal, apply, render_proposal
from agents.orchestrator import Orchestrator
from agents.test_agent import TestAgent as ReleaseTestAgent
from agents.verification_agent import VerificationAgent
from agents.logging import RunLogger

class FakeModel:
    def reason(self, *args, **kwargs): return 'Unit-test model adapter; no real invocation.'

def test_empty_evidence_cannot_pass_verification():
    agent = VerificationAgent(model=FakeModel())
    result = agent.run({'id':'1','role':agent.role,'objective':'verify'})
    assert result['status'] == 'failed'

def test_truthy_non_boolean_check_does_not_pass():
    agent = VerificationAgent(model=FakeModel())
    result = agent.run({'id':'1','role':agent.role,'objective':'verify','evidence':{'checks':{'release':'false'}}})
    assert result['status'] == 'failed'

def test_test_failure_blocks_even_if_model_says_anything():
    agent = ReleaseTestAgent(model=FakeModel())
    result = agent.run({'id':'1','role':agent.role,'objective':'test','evidence':{'junit':{'tests':2,'failures':1,'errors':0}}})
    assert result['status'] == 'failed'

def test_no_tests_is_failure():
    agent = ReleaseTestAgent(model=FakeModel())
    result = agent.run({'id':'1','role':agent.role,'objective':'test','evidence':{'junit':{'tests':0}}})
    assert result['status'] == 'failed'

def test_handoff_and_model_analysis_are_logged(tmp_path):
    logger = RunLogger(tmp_path / 'run.jsonl')
    agent = VerificationAgent(model=FakeModel(), logger=logger)
    orchestrator = Orchestrator([agent], logger)
    result = orchestrator.dispatch(Task(id='task', role=agent.role, objective='verify', evidence={'checks':{'https':True}}))
    assert result.status == 'ok' and 'ai_analysis' in result.evidence
    records = [json.loads(s) for s in logger.path.read_text().splitlines()]
    assert records[0]['sender'] == 'operator' and records[0]['recipient'] == agent.role
    assert records[1]['result']['task_id'] == 'task'
    orchestrator.dispatch(Task(id='next', role=agent.role, objective='check again', evidence={'checks':{'https':True}}))
    records = [json.loads(s) for s in logger.path.read_text().splitlines()]
    assert records[2]['task']['evidence']['upstream']['role'] == agent.role
    assert records[2]['task']['evidence']['upstream']['ai_analysis'] == result.evidence['ai_analysis']

def proposal(path='site/index.html', old='Hello', new='Howdy'):
    return ChangeProposal(summary='Change greeting', replacements=[{'path':path,'old':old,'new':new}])

def test_change_rejects_escape_ambiguous_and_stale_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path('site').mkdir(); file = Path('site/index.html'); file.write_text('Hello')
    with pytest.raises(ValueError): render_proposal(proposal('../secrets.html'))
    file.write_text('Hello Hello')
    with pytest.raises(ValueError): render_proposal(proposal())
    file.write_text('Hello')
    saved = {'proposal':proposal().model_dump(),'hashes':{'site/index.html':hashlib.sha256(b'Hello').hexdigest()}}
    file.write_text('Hello!')
    with pytest.raises(ValueError): apply(saved)
    assert file.read_text() == 'Hello!'

def test_change_applies_only_validated_replacements(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path); Path('site').mkdir(); Path('site/index.html').write_text('Hello')
    saved = {'proposal':proposal().model_dump(),'hashes':{'site/index.html':hashlib.sha256(b'Hello').hexdigest()}}
    paths, diff = apply(saved)
    assert paths == ['site/index.html'] and Path(paths[0]).read_text() == 'Howdy'
    assert '-Hello' in diff and '+Howdy' in diff

def test_unknown_tool_and_wrong_agent_are_rejected():
    agent = VerificationAgent(model=FakeModel())
    assert 'error' in agent.call_tool('shell', {'command':'anything'})
    assert agent.run({'id':'x','role':'other','objective':'verify'})['status'] == 'failed'
