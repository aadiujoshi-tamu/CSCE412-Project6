from .base import EvidenceAgent, Result, Task
class TestAgent(EvidenceAgent):
    role = "test_agent"
    purpose = "You are the test agent. Explain real pytest/JUnit results and identify missing coverage for the requested change."
    def analyze(self, task: Task) -> Result:
        report = task.evidence.get("junit") or self.call_tool("run_tests", {})
        if "tests" not in report or int(report["tests"]) <= int(report.get("skipped", 0)):
            return Result(task_id=task.id, role=self.role, status="failed", summary="No executed tests were supplied.", evidence=report)
        failures = int(report.get("failures", 0)) + int(report.get("errors", 0))
        return Result(task_id=task.id, role=self.role, status="ok" if not failures and report.get("returncode", 0) == 0 else "failed", summary="Tests passed." if not failures and report.get("returncode", 0) == 0 else "Tests failed.", evidence={"junit": report})
