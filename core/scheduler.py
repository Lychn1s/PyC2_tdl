from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


@dataclass
class Agent:
    agent_id: str
    position: Tuple[float, float] = (0.0, 0.0)
    battery: float = 1.0
    load: float = 0.0
    capabilities: Dict[str, Any] = field(default_factory=dict)
    online: bool = True


class Scheduler:
    def __init__(self) -> None:
        self._agents: Dict[str, Agent] = {}

    def upsert_agent(self, agent: Agent) -> None:
        self._agents[agent.agent_id] = agent

    def get_agent(self, agent_id: str) -> Optional[Agent]:
        return self._agents.get(agent_id)

    def list_agents(self) -> List[Agent]:
        return list(self._agents.values())

    def bid(
        self,
        agent_count: int,
        requirements: Optional[Dict[str, Any]] = None,
        target_position: Optional[Tuple[float, float]] = None,
    ) -> List[Agent]:
        req = dict(requirements or {})

        candidates = [a for a in self._agents.values() if a.online]
        if "min_battery" in req:
            candidates = [a for a in candidates if a.battery >= float(req["min_battery"])]

        if "capabilities" in req:
            need = req["capabilities"] or {}

            def ok(a: Agent) -> bool:
                for k, v in need.items():
                    if a.capabilities.get(k) != v:
                        return False
                return True

            candidates = [a for a in candidates if ok(a)]

        def score(a: Agent) -> float:
            pass

        candidates.sort(key=score)
        return candidates[: max(0, int(agent_count))]

