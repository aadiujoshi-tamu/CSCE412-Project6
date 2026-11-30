from .base import EvidenceAgent, Result, Task
class PipelineEngineer(EvidenceAgent):
    role = "pipeline_engineer"
    purpose = "You are the pipeline engineer and website implementation agent. Assess delivery readiness and proposed website changes."
    def analyze(self, task: Task) -> Result:
        evidence = self.call_tool("inspect_pipeline", {})
        return Result(task_id=task.id, role=self.role, status="failed" if evidence.get("missing") or evidence.get("error") else "ok", summary="Inspected pipeline files; AWS deployment readiness requires live evidence.", evidence=evidence)
