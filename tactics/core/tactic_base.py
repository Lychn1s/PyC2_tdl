from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence


class TacticStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILURE = "failure"
    ABORTED = "aborted"


class TacticResult(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    RUNNING = "running"


@dataclass(frozen=True)
class TacticDefinition:
    name: str
    description: str = ""
    gesture: str = ""
    params: List[Dict[str, Any]] = field(default_factory=list)


# 运行时的上下文对象，用于父策略向子策略的传递
@dataclass
class AgentContext:
    data: Dict[str, Any] = field(default_factory=dict)


class TacticBase(ABC):
    description: str = ""
    gesture: str = ""
    params: Sequence[Dict[str, Any]] = ()

    def __init__(self, tactic_id: str, context: Optional[AgentContext] = None, **kwargs: Any) -> None:
        self.tactic_id = tactic_id
        self.context = context or AgentContext()
        self.kwargs = kwargs
        self.status: TacticStatus = TacticStatus.PENDING
        self.assigned_agents: List[str] = []

    @classmethod
    def get_definition(cls) -> TacticDefinition:
        return TacticDefinition(
            name=cls.__name__,
            description=getattr(cls, "description", "") or "",
            gesture=getattr(cls, "gesture", "") or "",
            params=list(getattr(cls, "params", []) or []),
        )

    def on_start(self) -> None:
        self.status = TacticStatus.RUNNING

    @abstractmethod
    def on_update(self) -> TacticStatus:
        raise NotImplementedError

    def on_finish(self, result: TacticResult) -> None:
        if result == TacticResult.SUCCESS:
            self.status = TacticStatus.SUCCESS
        elif result == TacticResult.FAILURE:
            self.status = TacticStatus.FAILURE

    def cancel(self) -> None:
        self.status = TacticStatus.ABORTED


class CompositeTactic(TacticBase):
    def __init__(
        self,
        tactic_id: str,
        children: Optional[Sequence[TacticBase]] = None,
        context: Optional[AgentContext] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(tactic_id=tactic_id, context=context, **kwargs)
        self.children: List[TacticBase] = list(children or [])

    def on_start(self) -> None:
        super().on_start()
        for child in self.children:
            if child.status == TacticStatus.PENDING:
                child.on_start()

    def on_update(self) -> TacticStatus:
        if not self.children:
            return self.status

        child_statuses = [child.on_update() for child in self.children]

        if any(status == TacticStatus.FAILURE for status in child_statuses):
            self.status = TacticStatus.FAILURE
        elif all(status == TacticStatus.SUCCESS for status in child_statuses):
            self.status = TacticStatus.SUCCESS
        elif any(status == TacticStatus.RUNNING for status in child_statuses):
            self.status = TacticStatus.RUNNING

        return self.status

