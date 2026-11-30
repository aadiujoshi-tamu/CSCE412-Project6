"""Coordinates specialized agents without letting AI mutate infrastructure."""
from __future__ import annotations
from .base import Feedback, Result, Task
class Orchestrator:
    def __init__(self, agents, logger=None):
        self.agents = {a.role: a for a in agents}
        self.logger = logger
        self.previous = "operator"
        self.last_result = None
    def dispatch(self, task: Task) -> Result:
        if task.role not in self.agents: return Result(task_id=task.id, role="orchestrator", status="failed", summary="No agent assigned for role.")
        if self.last_result:
            task = task.model_copy(update={"evidence": {**task.evidence, "upstream": {
                "role": self.last_result.role, "status": self.last_result.status,
                "summary": self.last_result.summary,
                "ai_analysis": self.last_result.evidence.get("ai_analysis"),
            }}})
        if self.logger:
            self.logger.event("agent_message", sender=self.previous, recipient=task.role,
                              task=task.model_dump())
        result = Result.model_validate(self.agents[task.role].run(task.model_dump()))
        if self.logger: self.logger.event("agent_completed", role=task.role, result=result.model_dump())
        self.previous = task.role
        self.last_result = result
        return result
    def feedback(self, result: Result, accepted: bool, note: str) -> Feedback:
        feedback = Feedback(task_id=result.task_id, accepted=accepted, note=note)
        if self.logger: self.logger.event("feedback", feedback=feedback.model_dump())
        return feedback
