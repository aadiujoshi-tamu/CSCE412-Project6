# Project 6 live demo guide

## Before class

Open this repository in your editor. Keep these five agent files in separate editor tabs:

1. `agents/pipeline_engineer.py` — reviews the delivery configuration; works with `agents/changes.py` to propose website edits through Bedrock.
2. `agents/test_agent.py` — runs pytest through an allowlisted tool, checks actual JUnit counts, and uses the model to explain results and missing coverage.
3. `agents/verification_agent.py` — checks the public site, expected release SHA, HTTPS redirects, custom 404 and forbidden direct S3 access; interprets real results.
4. `agents/diagnosis_agent.py` — receives test/verification results and uses the model to explain failures and corrections.
5. `agents/recovery_agent.py` — reads the verified known-good pointer and proposes a bounded rollback. It does not execute its own recommendation.

Also open `agents/base.py`, `agents/model.py`, `agents/orchestrator.py`, `agents/run.py`, and a successful `logs/*-demo.jsonl`. You have **five specialist agents plus a coordinator**, using a custom Python framework with Pydantic messages and Amazon Bedrock Converse. These are Python agents, not five managed Bedrock Agent resources.

Terminal setup (run from the project root):

```bash
source .venv/bin/activate
set -a
source .env
set +a
aws sts get-caller-identity --region us-east-1
python -m pytest -q
python -m agents.run demo --sha "$(git rev-parse HEAD)"
python scripts/show_logs.py --latest demo
```

Have the successful log already open; Part 1 does not require running the whole system live. Keep credentials and `.env` out of your presentation tabs.

Browser tabs:

- Website: https://csce412aadiujoshi.shop
- Release manifest: https://csce412aadiujoshi.shop/release.json
- Pipeline: https://us-east-1.console.aws.amazon.com/codesuite/codepipeline/pipelines/reliable-static-site/view?region=us-east-1
- CloudWatch build logs: https://us-east-1.console.aws.amazon.com/cloudwatch/home?region=us-east-1#logsV2:log-groups
- GitHub: https://github.com/aadiujoshi-tamu/CSCE412-Project6

## Part 1: a 90-second explanation

**0–15 seconds:** “This extends my Project 5 static website with five Bedrock-backed specialist agents and a GitHub-to-AWS delivery pipeline. I use Python, Pydantic for structured messages, and Amazon Nova Micro through Bedrock Converse.”

**15–45 seconds:** Point through the five tabs: “The pipeline engineer checks delivery configuration and proposes website edits. The test agent runs and interprets tests. The verification agent checks the real public release. The diagnosis agent explains evidence from the other agents. The recovery agent identifies a verified rollback candidate.”

**45–65 seconds:** Open `orchestrator.py` and `base.py`: “The orchestrator routes a typed Task to a role. Each Result includes status, evidence and an AI analysis. The next agent receives the upstream result. Tools are allowlisted Python functions; model output is not executed as a shell command. Tests and HTTP checks determine pass or fail.”

**65–90 seconds:** Open your successful JSONL log: “These are real timestamps, tool results, messages between agents, model responses, Bedrock request IDs and token counts. A model response cannot override a failing deterministic check. Here is the release SHA on the live website and the same SHA in the pipeline.”

Finish by waiting for the implementation question. Speak in your own words; do not claim checks that your selected log does not show.

## Part 2: implement the instructor's change

Start with a clean `git status`. Use the actual request announced in class.

```bash
python -m agents.run propose --request 'PUT THE INSTRUCTOR REQUEST HERE'
```

Read the printed diff and `artifacts/change-proposal.json`. Confirm it addresses the requested change and does not remove working content. The proposal step does not write website files.

```bash
python -m agents.run apply
```

This validates the file hashes and exact replacements, writes only website HTML/CSS/JS, runs pytest and asks the diagnosis agent to interpret the results. A failure leaves changes local for correction. Review the actual result:

```bash
git diff -- site/
python -m http.server 8000 --directory site
```

Open http://localhost:8000 to inspect the change. Stop the local server with Ctrl+C. If satisfied:

```bash
python -m agents.run publish --message 'Implement requested classroom website update'
```

This command explicitly commits and pushes reviewed site changes to `main`, after another test gate. It rejects unrelated tracked repository changes and leaves untracked editor files alone. A push automatically triggers CodePipeline. Watch all three stages turn green; Release contains ordered Deploy and Verify actions:

```text
GitHub Source → BuildTest → Release [Deploy → Verify]
```

After the pipeline succeeds:

```bash
python -m agents.run verify --sha "$(git rev-parse HEAD)"
python scripts/show_logs.py --latest verify
```

For a homepage text change, add `--contains 'exact expected text'` to verify that text automatically. For other pages or CSS/JS behavior, open the affected page and demonstrate the requested behavior in the browser. A matching SHA proves the release identity; it does not by itself prove the requested visual behavior.

Show your **propose**, **apply**, **publish** and **verify** logs. Show the visible change in the browser, the commit on GitHub, the green pipeline execution and the matching public release manifest.

## Questions you should be able to answer

**Where is the AI?** `agents/model.py` calls `boto3.client('bedrock-runtime').converse()`. Each specialist supplies a different purpose and evidence. The website edit is generated by the model, parsed into a Pydantic `ChangeProposal`, and validated before applying. The model ID is `amazon.nova-micro-v1:0`, normally in `us-east-1`.

**Are they really five agents if they share a model?** They have different roles, objectives, tools and evidence. They share a model adapter and message schema. They run in sequence in this custom coordinator; they are not five separate servers or five separately trained models.

**How do agents communicate?** `Task` carries the objective and evidence. `Result` carries status, summary, evidence and an optional proposed action. `Orchestrator.dispatch()` attaches the preceding agent's result as `upstream` and logs sender/recipient messages. Diagnosis also receives the concrete test and verification results. `Feedback` records whether the deterministic result was accepted.

**What tools do they use?** Fixed Python functions inspect configuration, run pytest, make HTTP requests and read the known-good release pointer. `EvidenceAgent.call_tool()` rejects unknown names and records calls/results. Git commit and push use a fixed argument list in the explicit publish command. No arbitrary model-written shell script runs.

**What prevents bad AI edits?** Pydantic rejects malformed proposals. Changes must target existing HTML/CSS/JS under `site/`, cannot escape through paths or symlinks, must match one exact old string, and must match the original file hash at apply time. The user reviews the diff. Tests still gate publishing. These controls do not prove arbitrary JavaScript is safe or that the design is correct; review and browser checks remain necessary.

**What is CI versus CD here?** CI runs automated checks against a commit and packages the tested site. CD uploads that artifact to the private origin, invalidates CloudFront and verifies the public result. CodePipeline orchestrates stages; CodeBuild executes their commands. This project deploys static files using CodeBuild and S3; it does not need the separate CodeDeploy service.

**Why a separate artifact bucket?** Build outputs, release archives, logs, JUnit reports and the known-good pointer must not appear among public website files. The artifact bucket is private, versioned, KMS encrypted and requires HTTPS.

**How does a push trigger AWS?** CodeConnections authorizes the GitHub source action for the repository's `main` branch. The source action emits the commit ID. All build actions receive that exact value as `RELEASE_SHA`.

**Why carry the SHA explicitly?** Later CodeBuild stages receive packaged artifacts, not a Git checkout. Their resolved source version is not a reliable substitute for the original GitHub commit. `site/release.json` is stamped with `RELEASE_SHA`, and verification compares the public manifest to that expected SHA.

**How are overlapping pushes kept safe?** QUEUED mode locks each stage, not the whole pipeline. Deploy and Verify share one Release stage, with run orders 1 and 2. A later release cannot overwrite the production site while the preceding release is still being verified. Source and build work may overlap safely because artifacts are separated by commit SHA.

**Why invalidate CloudFront?** Uploading S3 files does not immediately remove cached edge responses. The deploy stage creates a `/*` invalidation and waits for completion before public verification.

**How is S3 private while the site is public?** CloudFront Origin Access Control and the bucket policy authorize the distribution to fetch objects. Visitors use the custom domain through CloudFront. Anonymous direct S3 access must return 403.

**What happens if tests fail?** The build exits nonzero; CodePipeline does not advance to Deploy. JUnit and agent logs remain evidence. The AI explains the failure but cannot waive the gate.

**What happens if verification fails?** The Verify stage fails and does not promote the candidate as known-good. Diagnosis interprets the failed checks; recovery proposes a previously verified SHA. There is no automatic rollback in this implementation. An operator can explicitly run `python scripts/rollback.py --sha FULL_VERIFIED_SHA`; it downloads only from `known-good/`, restores the site, invalidates CloudFront and rechecks the release.

**What are the limits?** This is a small static-site system. Local tests check structure, links and agent safety contracts; browser interaction must still be demonstrated. Agents run sequentially. Existing files can be edited, but the change tool does not create new files. A model or AWS failure is recorded and blocks the affected operation instead of pretending success. CloudTrail has no configured trail in the inspected region; application and CloudWatch logs provide demo evidence but are not a complete long-term account audit.

## If something fails during class

- Invalid proposal: no site mutation occurs; narrow the request and generate another proposal. Up to three validation attempts are logged.
- Tests fail: show the failing test and diagnosis log; correct locally before publishing.
- Push fails: read the terminal error; keep the local commit. Do not reset or force-push. Correct connectivity/authentication, then `git push origin main` and retain the failure log.
- Source fails: verify the connection remains AVAILABLE and the GitHub app can access this repository.
- Build fails: open the failed CodeBuild stage and its CloudWatch log; use the first actual error.
- Website is old: compare `release.json` with the intended SHA, inspect pipeline status and the invalidation step.
- Never claim a deployment succeeded because the local page looks right. Use the live domain, SHA and successful AWS execution together.

## Practice aloud

Without reading code, explain: (1) the five roles, (2) one actual handoff, (3) the exact Bedrock call, (4) why a failed test blocks deployment, (5) how you prove the public site is the right commit, and (6) what rollback can and cannot do. Then locate each implementation in your editor within ten seconds.
