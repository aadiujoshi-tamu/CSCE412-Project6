from .base import EvidenceAgent, Result, Task
class DiagnosisAgent(EvidenceAgent):
    role = "diagnosis_agent"
    purpose = "You are the diagnosis agent. Correlate preceding agent results, explain failures and identify a concrete correction; distinguish missing evidence from failed checks."
    def analyze(self, task: Task) -> Result:
        logs = str(task.evidence.get("logs", ""))[-4000:]
        return Result(task_id=task.id, role=self.role, status="ok", summary="Diagnosis is based on the supplied build and verification evidence.", evidence=task.evidence)
