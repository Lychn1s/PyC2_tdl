"""
PyC2 智能体招标系统测试
"""
import pytest
from pyc2_tdl.core.scheduler import Scheduler, Agent, BidResult
from pyc2_tdl.core.event_bus import EventBus


class TestSchedulerBasic:
    """基础招标测试"""

    def test_upsert_and_get_agent(self):
        """测试添加和获取智能体"""
        scheduler = Scheduler()
        agent = Agent(agent_id="scout_0", battery=0.8)
        scheduler.upsert_agent(agent)

        retrieved = scheduler.get_agent("scout_0")
        assert retrieved is not None
        assert retrieved.agent_id == "scout_0"
        assert retrieved.battery == 0.8

    def test_list_agents(self):
        """测试列出所有智能体"""
        scheduler = Scheduler()
        for i in range(5):
            agent = Agent(agent_id=f"scout_{i}")
            scheduler.upsert_agent(agent)

        agents = scheduler.list_agents()
        assert len(agents) == 5

    def test_update_agent_state(self):
        """测试更新智能体状态"""
        scheduler = Scheduler()
        agent = Agent(agent_id="scout_0", position=(0.0, 0.0), battery=1.0)
        scheduler.upsert_agent(agent)

        scheduler.update_agent_state(
            "scout_0", position=(10.0, 20.0), battery=0.5
        )

        updated = scheduler.get_agent("scout_0")
        assert updated.position == (10.0, 20.0)
        assert updated.battery == 0.5


class TestBidding:
    """招标测试"""

    def test_bid_basic(self):
        """测试基础招标"""
        scheduler = Scheduler()

        # 添加 5 个 scout 智能体
        for i in range(5):
            agent = Agent(
                agent_id=f"scout_{i}",
                position=(float(i), 0.0),
                battery=0.8,
                capabilities={"move": True},
            )
            scheduler.upsert_agent(agent)

        # 招标 2 个智能体
        candidates = scheduler.bid(
            tactic_id="test_tactic",
            agent_count=2,
            target_position=(0.0, 0.0),
            priority=5,
        )

        assert len(candidates) == 2
        # scout_0 最近，应该排在第一位
        assert candidates[0].agent_id == "scout_0"

    def test_bid_with_battery_filter(self):
        """测试按电量过滤"""
        scheduler = Scheduler()

        # 添加电量不同的智能体
        for i in range(3):
            agent = Agent(
                agent_id=f"scout_{i}",
                battery=0.3 + i * 0.3,  # 0.3, 0.6, 0.9
            )
            scheduler.upsert_agent(agent)

        # 招标电量 >= 0.5 的智能体
        candidates = scheduler.bid(
            tactic_id="test_tactic",
            agent_count=2,
            requirements={"min_battery": 0.5},
        )

        assert len(candidates) == 2
        assert all(a.battery >= 0.5 for a in candidates)

    def test_bid_with_load_filter(self):
        """测试按负载过滤"""
        scheduler = Scheduler()

        for i in range(3):
            agent = Agent(
                agent_id=f"scout_{i}",
                load=0.3 * i,  # 0.0, 0.3, 0.6
            )
            scheduler.upsert_agent(agent)

        candidates = scheduler.bid(
            tactic_id="test_tactic",
            agent_count=2,
            requirements={"max_load": 0.4},
        )

        assert len(candidates) == 2
        assert all(a.load <= 0.4 for a in candidates)

    def test_bid_with_capability_filter(self):
        """测试按能力过滤"""
        scheduler = Scheduler()

        # scout_0 有 move 和 scan 能力
        agent0 = Agent(
            agent_id="scout_0",
            capabilities={"move": True, "scan": True},
        )
        scheduler.upsert_agent(agent0)

        # scout_1 只有 move 能力
        agent1 = Agent(
            agent_id="scout_1",
            capabilities={"move": True},
        )
        scheduler.upsert_agent(agent1)

        # 招标需要 scan 能力的智能体
        candidates = scheduler.bid(
            tactic_id="test_tactic",
            agent_count=2,
            requirements={"capabilities": {"scan": True}},
        )

        assert len(candidates) == 1
        assert candidates[0].agent_id == "scout_0"

    def test_bid_with_team_filter(self):
        """测试按集群过滤"""
        scheduler = Scheduler()

        # 添加 scout 和 carrier
        for i in range(3):
            scheduler.upsert_agent(Agent(agent_id=f"scout_{i}"))
            scheduler.upsert_agent(Agent(agent_id=f"carrier_{i}"))

        # 只招标 scout
        candidates = scheduler.bid(
            tactic_id="test_tactic",
            agent_count=5,
            requirements={"team": "scout"},
        )

        assert len(candidates) == 3
        assert all(a.agent_id.startswith("scout") for a in candidates)

    def test_bid_respects_assignment(self):
        """测试招标不会选择已分配的智能体"""
        scheduler = Scheduler()

        agent0 = Agent(agent_id="scout_0")
        agent1 = Agent(agent_id="scout_1")
        scheduler.upsert_agent(agent0)
        scheduler.upsert_agent(agent1)

        # 分配 scout_0 给某个战术
        agent0.assigned_tactic_id = "other_tactic"

        # 招标时不应该包含 scout_0
        candidates = scheduler.bid(
            tactic_id="test_tactic",
            agent_count=2,
        )

        assert len(candidates) == 1
        assert candidates[0].agent_id == "scout_1"

    def test_bid_respects_offline(self):
        """测试招标不会选择离线的智能体"""
        scheduler = Scheduler()

        agent0 = Agent(agent_id="scout_0", online=True)
        agent1 = Agent(agent_id="scout_1", online=False)
        scheduler.upsert_agent(agent0)
        scheduler.upsert_agent(agent1)

        candidates = scheduler.bid(
            tactic_id="test_tactic",
            agent_count=2,
        )

        assert len(candidates) == 1
        assert candidates[0].agent_id == "scout_0"


class TestAssignment:
    """分配测试"""

    def test_assign_basic(self):
        """测试基础分配"""
        scheduler = Scheduler()

        agents = [
            Agent(agent_id="scout_0"),
            Agent(agent_id="scout_1"),
        ]
        for agent in agents:
            scheduler.upsert_agent(agent)

        result = scheduler.assign(
            agents=agents,
            tactic_id="test_tactic",
            task_params={"area": (0.0, 0.0)},
        )

        assert isinstance(result, BidResult)
        assert len(result.assigned_agents) == 2
        assert all(a.assigned_tactic_id == "test_tactic" for a in agents)

    def test_release_agent(self):
        """测试释放智能体"""
        scheduler = Scheduler()

        agent = Agent(agent_id="scout_0", assigned_tactic_id="test_tactic")
        scheduler.upsert_agent(agent)

        scheduler.release("scout_0")

        assert agent.assigned_tactic_id is None

    def test_release_all_for_tactic(self):
        """测试释放某个战术的所有智能体"""
        scheduler = Scheduler()

        for i in range(3):
            agent = Agent(
                agent_id=f"scout_{i}",
                assigned_tactic_id="test_tactic",
            )
            scheduler.upsert_agent(agent)

        released = scheduler.release_all_for_tactic("test_tactic")

        assert len(released) == 3
        assert all(
            scheduler.get_agent(aid).assigned_tactic_id is None for aid in released
        )


class TestScoring:
    """评分函数测试"""

    def test_score_distance(self):
        """测试距离评分"""
        scheduler = Scheduler()

        agent_near = Agent(agent_id="scout_0", position=(0.0, 0.0))
        agent_far = Agent(agent_id="scout_1", position=(50.0, 0.0))

        score_near = scheduler._score_agent(agent_near, (0.0, 0.0), priority=5)
        score_far = scheduler._score_agent(agent_far, (0.0, 0.0), priority=5)

        # 近的应该分数更高
        assert score_near > score_far

    def test_score_battery(self):
        """测试电量评分"""
        scheduler = Scheduler()

        agent_high_battery = Agent(agent_id="scout_0", battery=0.9)
        agent_low_battery = Agent(agent_id="scout_1", battery=0.1)

        score_high = scheduler._score_agent(
            agent_high_battery, None, priority=5
        )
        score_low = scheduler._score_agent(agent_low_battery, None, priority=5)

        # 电量高的应该分数更高
        assert score_high > score_low

    def test_score_load(self):
        """测试负载评分"""
        scheduler = Scheduler()

        agent_low_load = Agent(agent_id="scout_0", load=0.1)
        agent_high_load = Agent(agent_id="scout_1", load=0.9)

        score_low = scheduler._score_agent(agent_low_load, None, priority=5)
        score_high = scheduler._score_agent(agent_high_load, None, priority=5)

        # 负载低的应该分数更高
        assert score_low > score_high

    def test_score_priority(self):
        """测试优先级评分"""
        scheduler = Scheduler()

        agent = Agent(agent_id="scout_0")

        score_high_priority = scheduler._score_agent(agent, None, priority=10)
        score_low_priority = scheduler._score_agent(agent, None, priority=0)

        # 优先级高的应该分数更高
        assert score_high_priority > score_low_priority


class TestEventBusIntegration:
    """EventBus 集成测试"""

    def test_assign_publishes_event(self):
        """测试分配时发布事件"""
        event_bus = EventBus()
        scheduler = Scheduler(event_bus=event_bus)

        events = []

        def handler(event):
            events.append(event)

        event_bus.subscribe("agent_assigned", handler)

        agent = Agent(agent_id="scout_0")
        scheduler.upsert_agent(agent)

        scheduler.assign([agent], "test_tactic")

        assert len(events) == 1
        assert events[0].name == "agent_assigned"
        assert events[0].payload["tactic_id"] == "test_tactic"

    def test_release_publishes_event(self):
        """测试释放时发布事件"""
        event_bus = EventBus()
        scheduler = Scheduler(event_bus=event_bus)

        events = []

        def handler(event):
            events.append(event)

        event_bus.subscribe("agent_released", handler)

        agent = Agent(agent_id="scout_0", assigned_tactic_id="test_tactic")
        scheduler.upsert_agent(agent)

        scheduler.release("scout_0")

        assert len(events) == 1
        assert events[0].name == "agent_released"
        assert events[0].payload["agent_id"] == "scout_0"


class TestStats:
    """统计测试"""

    def test_get_agent_stats(self):
        """测试获取智能体统计"""
        scheduler = Scheduler()

        for i in range(5):
            agent = Agent(
                agent_id=f"scout_{i}",
                battery=0.5 + i * 0.1,
                online=(i < 4),  # 最后一个离线
            )
            scheduler.upsert_agent(agent)

        stats = scheduler.get_agent_stats()

        assert stats["total_agents"] == 5
        assert stats["online_agents"] == 4
        assert stats["available_agents"] == 4

    def test_get_agents_by_team(self):
        """测试按集群获取智能体"""
        scheduler = Scheduler()

        for i in range(3):
            scheduler.upsert_agent(Agent(agent_id=f"scout_{i}"))
            scheduler.upsert_agent(Agent(agent_id=f"carrier_{i}"))

        scouts = scheduler.get_agents_by_team("scout")
        carriers = scheduler.get_agents_by_team("carrier")

        assert len(scouts) == 3
        assert len(carriers) == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
