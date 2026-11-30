"""Demo and classroom workflow: python -m agents.run --help."""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from botocore.exceptions import BotoCoreError, ClientError

from . import changes
from .base import Task
from .diagnosis_agent import DiagnosisAgent
from .logging import RunLogger
from .model import BedrockModel
from .orchestrator import Orchestrator
from .pipeline_engineer import PipelineEngineer
from .recovery_agent import RecoveryAgent
from .test_agent import TestAgent
from .tools import TOOLS
from .verification_agent import VerificationAgent

def git(*arguments):
    return subprocess.check_output(["git", *arguments], text=True).strip()

def current_sha():
    return os.getenv("RELEASE_SHA") or os.getenv("CODEBUILD_RESOLVED_SOURCE_VERSION") or git("rev-parse", "HEAD")

def load_environment():
    # Only application settings; credentials always use the AWS credential chain.
    allowed = {"AWS_REGION", "SITE_DOMAIN", "WEBSITE_BUCKET", "ARTIFACT_BUCKET", "CLOUDFRONT_DISTRIBUTION_ID", "BEDROCK_MODEL_ID"}
    if Path(".env").is_file():
        for line in Path(".env").read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and key in allowed: os.environ.setdefault(key, value.strip().strip('"').strip("'"))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["demo", "propose", "apply", "publish", "verify", "ci-build", "ci-verify"])
    parser.add_argument("--request", help="Instructor's requested website change")
    parser.add_argument("--proposal", default="artifacts/change-proposal.json")
    parser.add_argument("--message", default="Apply agent-assisted website update")
    parser.add_argument("--sha")
    parser.add_argument("--contains", help="Exact expected text on public homepage")
    args = parser.parse_args()
    load_environment()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + args.command
    logger = RunLogger(Path("logs") / (run_id + ".jsonl"))
    logger.event("run_started", run_id=run_id, command=args.command, head=current_sha())
    model = BedrockModel(logger)
    classes = [PipelineEngineer, TestAgent, VerificationAgent, DiagnosisAgent, RecoveryAgent]
    orchestrator = Orchestrator([c(tools=TOOLS, model=model, logger=logger) for c in classes], logger)
    results = []

    def dispatch(role, objective, evidence=None):
        task = Task(id=f"{run_id}-{len(results)+1}", role=role, objective=objective, evidence=evidence or {})
        result = orchestrator.dispatch(task)
        results.append(result.model_dump())
        orchestrator.feedback(result, result.status == "ok", "Status follows deterministic evidence.")
        print(f"{role}: {result.status}: {result.summary}")
        return result

    try:
        if args.command == "propose":
            if not args.request: raise ValueError("--request is required")
            engineer = dispatch("pipeline_engineer", args.request)
            if engineer.status != "ok": raise ValueError("Pipeline inspection failed")
            saved = changes.propose(model, args.request)
            saved.update({"request": args.request, "run_id": run_id})
            path = Path(args.proposal)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(saved, indent=2) + "\n")
            logger.event("change_proposed", role="pipeline_engineer", **saved)
            print(saved["diff"])
            print(f"Review {path}, then run: python -m agents.run apply --proposal {path}")

        elif args.command == "apply":
            saved = json.loads(Path(args.proposal).read_text())
            paths, diff = changes.apply(saved)
            logger.event("change_applied", role="pipeline_engineer", request=saved.get("request"), files=paths, diff=diff, proposal_run_id=saved.get("run_id"))
            test = dispatch("test_agent", "Validate the applied website change", {"request": saved.get("request"), "diff": diff})
            dispatch("diagnosis_agent", "Explain test results and remaining review needs", {"test": test.model_dump(), "diff": diff})
            if test.status != "ok": raise ValueError("Tests failed. Changes remain local for correction; nothing was committed or pushed.")

        elif args.command == "publish":
            # Explicit publish command is approval to commit/push reviewed site changes.
            if git("branch", "--show-current") != "main": raise ValueError("Publish expects the main branch")
            status = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all"], text=True)
            lines = status.splitlines()
            site_changes = [line for line in lines if line[3:].startswith("site/")]
            unrelated_tracked = [line for line in lines if not line.startswith("??") and not line[3:].startswith("site/")]
            if not site_changes or unrelated_tracked or any(" -> " in line for line in site_changes):
                raise ValueError("Publish requires reviewed site/ changes and no unrelated tracked edits. Untracked editor files are left alone.")
            test = dispatch("test_agent", "Final pre-push tests")
            if test.status != "ok": raise ValueError("Tests failed; publish blocked")
            subprocess.run(["git", "add", "--", "site"], check=True)
            subprocess.run(["git", "commit", "-m", args.message], check=True)
            sha = git("rev-parse", "HEAD")
            logger.event("git_commit", sha=sha, message=args.message)
            subprocess.run(["git", "push", "origin", "main"], check=True)
            logger.event("git_push", sha=sha, remote="origin", branch="main")
            print(f"Pushed {sha}. Watch AWS CodePipeline, then run python -m agents.run verify --sha {sha}")

        elif args.command in ("verify", "ci-verify"):
            sha = args.sha or current_sha()
            verification = dispatch("verification_agent", "Verify the deployed commit and requested change", {"sha": sha, "contains": args.contains})
            dispatch("diagnosis_agent", "Explain public verification results", {"verification": verification.model_dump()})
            dispatch("recovery_agent", "Assess rollback options; propose only", {"verification": verification.model_dump()})
            if verification.status != "ok": raise ValueError("Public release verification failed")

        else:
            dispatch("pipeline_engineer", "Assess CI/CD files and workflow readiness")
            test = dispatch("test_agent", "Run and explain the actual test suite")
            if args.command == "demo":
                verification = dispatch("verification_agent", "Inspect the currently deployed website", {"sha": args.sha} if args.sha else {})
                dispatch("diagnosis_agent", "Correlate test and website results", {"test": test.model_dump(), "verification": verification.model_dump()})
                dispatch("recovery_agent", "Inspect the verified rollback candidate; propose only", {"verification": verification.model_dump()})
            else:
                dispatch("diagnosis_agent", "Interpret CI build results", {"test": test.model_dump()})
            if any(r["status"] == "failed" for r in results): raise ValueError("One or more agents failed; inspect the log")

        if any(result["status"] == "failed" for result in results):
            raise ValueError("An agent failed; inspect its evidence before continuing")
        logger.event("run_completed", run_id=run_id, results=results)
        print(f"Evidence log: {logger.path}")
        return 0
    except (ValueError, OSError, subprocess.SubprocessError, BotoCoreError, ClientError) as exc:
        logger.event("run_failed", error=str(exc), results=results)
        print(f"Failed: {exc}\nEvidence log: {logger.path}", file=sys.stderr)
        return 1

if __name__ == "__main__": raise SystemExit(main())
