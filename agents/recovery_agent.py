from .base import EvidenceAgent, Result, Task
class RecoveryAgent(EvidenceAgent):
    role = "recovery_agent"
    purpose = "You are the recovery agent. Assess the verified known-good release and determine whether rollback is appropriate. Propose only; never execute a rollback yourself."
    def analyze(self, task: Task) -> Result:
        evidence = self.call_tool("known_good", {})
        known_good = evidence.get("sha")
        return Result(task_id=task.id, role=self.role, status="ok" if known_good else "needs_approval", summary=f"Verified rollback candidate: {known_good}." if known_good else "No verified rollback candidate is available; do not roll back.", evidence={**task.evidence, "known_good": evidence}, proposed_action=f"python scripts/rollback.py --sha {known_good}" if known_good else None)
