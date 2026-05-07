from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from pyc2_tdl.core.event_bus import EventBus


@dataclass
class Agent:
    """智能体数据模型"""
    agent_id: str
    position: Tuple[float, float] = (0.0, 0.0)
    battery: float = 1.0
    load: float = 0.0
    capabilities: Dict[str, Any] = field(default_factory=dict)
    online: bool = True
    assigned_tactic_id: Optional[str] = None
    last_update_time: float = field(default_factory=time.time)


@dataclass
class BidResult:
    """招标结果"""
    request_id: str
    assigned_agents: List[Agent]
    timestamp: float
    reason: str


class Scheduler:
    """智能体招标与分配调度器"""

    def __init__(self, event_bus: Optional[EventBus] = None) -> None:
        self._agents: Dict[str, Agent] = {}
        self._event_bus = event_bus
        self._bid_history: List[BidResult] = []

    # ============ Agent 管理 ============

    def upsert_agent(self, agent: Agent) -> None:
        """添加或更新智能体"""
        self._agents[agent.agent_id] = agent

    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """获取单个智能体"""
        return self._agents.get(agent_id)

    def list_agents(self) -> List[Agent]:
        """列出所有智能体"""
        return list(self._agents.values())

    def update_agent_state(
        self,
        agent_id: str,
        position: Optional[Tuple[float, float]] = None,
        battery: Optional[float] = None,
        load: Optional[float] = None,
        online: Optional[bool] = None,
    ) -> None:
        """更新智能体状态（通常由 ROS2 话题回调触发）"""
        agent = self._agents.get(agent_id)
        if not agent:
            return

        if position is not None:
            agent.position = position
        if battery is not None:
            agent.battery = max(0.0, min(1.0, battery))
        if load is not None:
            agent.load = max(0.0, min(1.0, load))
        if online is not None:
            agent.online = online

        agent.last_update_time = time.time()

    # ============ 招标与分配 ============

    def bid(
        self,
        tactic_id: str,
        agent_count: int,
        requirements: Optional[Dict[str, Any]] = None,
        target_position: Optional[Tuple[float, float]] = None,
        priority: int = 5,
    ) -> List[Agent]:
        """
        发起招标，返回排序后的候选智能体列表。

        Args:
            tactic_id: 发起招标的战术 ID
            agent_count: 需要的智能体数量
            requirements: 需求条件，支持：
                - min_battery: 最小电量 [0.0, 1.0]
                - max_load: 最大负载 [0.0, 1.0]
                - capabilities: 必需能力 {"move": True, "scan": True}
                - team: 指定集群 ("scout" | "carrier")
            target_position: 目标位置 (x, y)
            priority: 优先级 (0-10)

        Returns:
            排序后的智能体列表（最多 agent_count 个）
        """
        req = dict(requirements or {})

        # 第 1 步：过滤在线智能体
        candidates = [a for a in self._agents.values() if a.online]

        # 第 2 步：过滤未被分配的智能体
        candidates = [a for a in candidates if a.assigned_tactic_id is None]

        # 第 3 步：按电量过滤
        if "min_battery" in req:
            min_bat = float(req["min_battery"])
            candidates = [a for a in candidates if a.battery >= min_bat]

        # 第 4 步：按负载过滤
        if "max_load" in req:
            max_load = float(req["max_load"])
            candidates = [a for a in candidates if a.load <= max_load]

        # 第 5 步：按能力过滤
        if "capabilities" in req:
            need = req["capabilities"] or {}

            def has_capabilities(a: Agent) -> bool:
                for k, v in need.items():
                    if a.capabilities.get(k) != v:
                        return False
                return True

            candidates = [a for a in candidates if has_capabilities(a)]

        # 第 6 步：按集群过滤
        if "team" in req:
            team = req["team"]
            candidates = [a for a in candidates if a.agent_id.startswith(team)]

        # 第 7 步：评分排序
        candidates.sort(
            key=lambda a: self._score_agent(a, target_position, priority),
            reverse=True,
        )

        # 第 8 步：返回前 N 个
        return candidates[: max(0, int(agent_count))]

    def assign(
        self,
        agents: List[Agent],
        tactic_id: str,
        task_params: Optional[Dict[str, Any]] = None,
    ) -> BidResult:
        """
        把任务分配给选中的智能体。

        Args:
            agents: 要分配的智能体列表
            tactic_id: 战术 ID
            task_params: 任务参数

        Returns:
            BidResult 对象
        """
        for agent in agents:
            agent.assigned_tactic_id = tactic_id

        result = BidResult(
            request_id=str(uuid.uuid4()),
            assigned_agents=agents,
            timestamp=time.time(),
            reason=f"Assigned to tactic {tactic_id}",
        )

        self._bid_history.append(result)

        # 发布事件
        if self._event_bus:
            self._event_bus.publish(
                "agent_assigned",
                {
                    "tactic_id": tactic_id,
                    "agents": [a.agent_id for a in agents],
                    "timestamp": result.timestamp,
                    "task_params": task_params or {},
                },
            )

        return result

    def release(self, agent_id: str) -> None:
        """释放智能体，使其可被重新分配"""
        agent = self._agents.get(agent_id)
        if agent:
            old_tactic = agent.assigned_tactic_id
            agent.assigned_tactic_id = None

            # 发布事件
            if self._event_bus:
                self._event_bus.publish(
                    "agent_released",
                    {
                        "agent_id": agent_id,
                        "previous_tactic": old_tactic,
                        "timestamp": time.time(),
                    },
                )

    def release_all_for_tactic(self, tactic_id: str) -> List[str]:
        """释放分配给某个战术的所有智能体"""
        released = []
        for agent in self._agents.values():
            if agent.assigned_tactic_id == tactic_id:
                self.release(agent.agent_id)
                released.append(agent.agent_id)
        return released

    # ============ 评分函数 ============

    def _score_agent(
        self,
        agent: Agent,
        target_position: Optional[Tuple[float, float]],
        priority: int,
    ) -> float:
        """
        计算单个智能体的综合评分。

        评分 = 距离分 (0.3) + 电量分 (0.3) + 负载分 (0.2) + 优先级分 (0.2)

        Args:
            agent: 智能体
            target_position: 目标位置
            priority: 战术优先级 (0-10)

        Returns:
            综合评分 [0.0, 1.0]
        """
        score = 0.0

        # 距离分（如果有目标位置）
        if target_position:
            dist = math.sqrt(
                (agent.position[0] - target_position[0]) ** 2
                + (agent.position[1] - target_position[1]) ** 2
            )
            # 假设最大有效距离 100m
            dist_score = max(0, 1 - dist / 100) * 0.3
            score += dist_score
        else:
            score += 0.3  # 没有位置要求时满分

        # 电量分
        battery_score = agent.battery * 0.3
        score += battery_score

        # 负载分（负载越低越好）
        load_score = (1 - agent.load) * 0.2
        score += load_score

        # 优先级分
        priority_score = (priority / 10) * 0.2
        score += priority_score

        return score

    # ============ 查询与统计 ============

    def get_bid_history(self, limit: int = 10) -> List[BidResult]:
        """获取最近的招标历史"""
        return self._bid_history[-limit:]

    def get_agent_stats(self) -> Dict[str, Any]:
        """获取智能体统计信息"""
        agents = self.list_agents()
        online_count = sum(1 for a in agents if a.online)
        assigned_count = sum(1 for a in agents if a.assigned_tactic_id is not None)
        avg_battery = sum(a.battery for a in agents) / len(agents) if agents else 0.0
        avg_load = sum(a.load for a in agents) / len(agents) if agents else 0.0

        return {
            "total_agents": len(agents),
            "online_agents": online_count,
            "assigned_agents": assigned_count,
            "available_agents": online_count - assigned_count,
            "avg_battery": avg_battery,
            "avg_load": avg_load,
        }

    def get_agents_by_team(self, team: str) -> List[Agent]:
        """按集群获取智能体"""
        return [a for a in self._agents.values() if a.agent_id.startswith(team)]
