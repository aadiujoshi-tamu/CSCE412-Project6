from .base import EvidenceAgent, Result, Task
class VerificationAgent(EvidenceAgent):
    role = "verification_agent"
    purpose = "You are the verification agent. Evaluate actual public HTTP, TLS, release SHA and private-origin checks."
    def analyze(self, task: Task) -> Result:
        evidence = task.evidence if "checks" in task.evidence else self.call_tool("verify_production", task.evidence)
        checks = evidence.get("checks", {})
        failed = [name for name, passed in checks.items() if passed is not True]
        if not checks: failed = ["missing_evidence"]
        return Result(task_id=task.id, role=self.role, status="ok" if not failed else "failed", summary="Production verification passed." if not failed else "Production checks failed: " + ", ".join(failed), evidence={"checks": checks})
