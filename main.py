"""PyC2 主程序 - 支持多种战术选择（含 Webots 联调入口）。"""
import json
import time

import rclpy

from pyc2_tdl.adapters.ros2_bridge import ROS2Bridge
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.core.event_bus import EventBus
from pyc2_tdl.core.scheduler import Agent, Scheduler
from pyc2_tdl.tactics.core.tactic_base import TacticResult, TacticStatus
from pyc2_tdl.tactics.obstacle_avoidance import FormationMoveTactic, ObstacleAvoidanceTactic
from pyc2_tdl.tactics.simple_team_move import ImprovedTeamMoveTactic, SimpleTeamMoveTactic
from pyc2_tdl.tactics.staged_formation_mission import StagedFormationMission


SCOUT_COUNT = 10
CARRIER_COUNT = 20


def setup_real_agents(scheduler: Scheduler) -> None:
    """注册面向 Webots 仿真的 agent 池: 10 scout + 20 carrier.

    agent_id 与 Webots `smart_agent_controller` 的命名保持一致 (`scout_0..9` /
    `carrier_0..19`)。初始位置用 (0, 0) 占位; 真实位姿由 FlexBE TeamGotoState
    执行期间通过 `/{robot}/true_pose` 取得, 这里只影响 Scheduler.bid 的评分。
    """
    print("\n[Main] 初始化 Webots agent 池...")

    for i in range(SCOUT_COUNT):
        scheduler.upsert_agent(
            Agent(
                agent_id=f"scout_{i}",
                position=(0.0, 0.0),
                battery=0.9,
                load=0.0,
                capabilities={"move": True, "scan": True},
                online=True,
            )
        )

    for i in range(CARRIER_COUNT):
        scheduler.upsert_agent(
            Agent(
                agent_id=f"carrier_{i}",
                position=(0.0, 0.0),
                battery=0.9,
                load=0.0,
                capabilities={"move": True, "carry": True},
                online=True,
            )
        )

    print(
        f"[Main] ✓ 注册了 {SCOUT_COUNT} 个 scout + {CARRIER_COUNT} 个 carrier"
        f" (共 {len(scheduler.list_agents())} 个)"
    )


class PoseSyncer:
    """订阅所有机器人的 /{robot}/true_pose，实时更新 Scheduler 中的位置。

    这样 scheduler.bid() 在按距离评分时能拿到真实的当前位置，
    而不是注册时的 (0,0) 占位值。
    """

    def __init__(self, node, scheduler: Scheduler):
        from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
        from std_msgs.msg import String

        self._scheduler = scheduler
        self._received = set()

        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
        )

        all_ids = [a.agent_id for a in scheduler.list_agents()]
        self._expected = set(all_ids)
        self._subs = []
        for robot_id in all_ids:
            sub = node.create_subscription(
                String,
                f"/{robot_id}/true_pose",
                self._make_cb(robot_id),
                qos,
            )
            self._subs.append(sub)

    def _make_cb(self, robot_id: str):
        def cb(msg):
            try:
                payload = json.loads(msg.data)
                x = float(payload["x"])
                y = float(payload["y"])
                self._scheduler.update_agent_state(robot_id, position=(x, y))
                self._received.add(robot_id)
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                pass
        return cb

    @property
    def all_received(self) -> bool:
        return self._received >= self._expected

    @property
    def received_count(self) -> int:
        return len(self._received)

    @property
    def total_count(self) -> int:
        return len(self._expected)

    def wait_initial_poses(self, node, timeout: float = 20.0) -> bool:
        """阻塞等待所有机器人至少发过一次 true_pose，超时返回 False。"""
        deadline = time.time() + timeout
        print(f"[PoseSyncer] 等待 {self.total_count} 台机器人的初始位姿 (timeout={timeout}s)...")
        while time.time() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
            if self.all_received:
                print(f"[PoseSyncer] ✓ 全部 {self.total_count} 台机器人位姿已就绪")
                return True
        missing = self._expected - self._received
        print(f"[PoseSyncer] ⚠ 超时，已收到 {self.received_count}/{self.total_count}，"
              f"缺失: {sorted(missing)}")
        return False


def wait_for_subscriber(node, topic: str, msg_type, timeout: float = 15.0):
    """等待处理器订阅 `topic`, 超时返回 False 但不阻塞后续流程。"""
    from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy

    qos = QoSProfile(
        reliability=ReliabilityPolicy.BEST_EFFORT,
        history=HistoryPolicy.KEEP_LAST,
        depth=1,
    )
    pub = node.create_publisher(msg_type, topic, qos)
    deadline = time.time() + timeout

    print(f"[Main] 等待处理器订阅 {topic}...")
    while time.time() < deadline:
        rclpy.spin_once(node, timeout_sec=0.1)
        if pub.get_subscription_count() > 0:
            print("[Main] ✓ 处理器已连接")
            node.destroy_publisher(pub)
            return True
        time.sleep(0.2)

    node.destroy_publisher(pub)
    print("[Main] ⚠ 处理器未连接，继续执行")
    return False


MENU = [
    ("1", "SimpleTeamMoveTactic", "简单团队移动（基础版本）"),
    ("2", "ImprovedTeamMoveTactic", "改进的团队移动（使用招标系统）"),
    ("3", "ObstacleAvoidanceTactic", "避障导航（验证自动避障）"),
    ("4", "FormationMoveTactic", "编队移动（多智能体协作）"),
    ("5", "StagedFormationMission", "三波次编队导航 — Scheduler 就近选人 + FormationGoto [默认]"),
]


def select_tactic() -> str:
    print("\n" + "=" * 60)
    print("选择要执行的战术：")
    print("=" * 60)
    for key, name, desc in MENU:
        print(f"{key}. {name} - {desc}")
    print("=" * 60)

    choice = input("请输入选择 (1-5，默认 5): ").strip()
    return choice or "5"


def build_tactic(choice: str, executor: PrimitiveExecutor, scheduler: Scheduler):
    if choice == "1":
        print("\n[Main] 选择: SimpleTeamMoveTactic")
        return SimpleTeamMoveTactic(executor)
    if choice == "2":
        print("\n[Main] 选择: ImprovedTeamMoveTactic")
        return ImprovedTeamMoveTactic(executor, scheduler)
    if choice == "3":
        print("\n[Main] 选择: ObstacleAvoidanceTactic")
        return ObstacleAvoidanceTactic(executor, scheduler)
    if choice == "4":
        print("\n[Main] 选择: FormationMoveTactic")
        return FormationMoveTactic(executor, scheduler)
    if choice == "5":
        print("\n[Main] 选择: StagedFormationMission")
        return StagedFormationMission(executor, scheduler)

    print("\n[Main] 无效选择，使用默认: StagedFormationMission")
    return StagedFormationMission(executor, scheduler)


def main():
    ROS2Bridge.init("pyc2_commander")
    node = ROS2Bridge.get_node()
    print("[Main] ROS2 节点已初始化")

    try:
        event_bus = EventBus()
        scheduler = Scheduler(event_bus=event_bus)
        setup_real_agents(scheduler)

        executor = PrimitiveExecutor()

        from std_msgs.msg import String
        wait_for_subscriber(node, "/pyc2/commands", String, timeout=15.0)

        pose_syncer = PoseSyncer(node, scheduler)
        pose_syncer.wait_initial_poses(node, timeout=20.0)

        choice = select_tactic()
        tactic = build_tactic(choice, executor, scheduler)

        tactic.on_start()
        print("\n[Main] 开始执行战术...")
        print("=" * 60)

        while rclpy.ok():
            state = tactic.on_update()
            if state == TacticStatus.SUCCESS:
                print("\n[Main] ✓ 战术成功完成")
                tactic.on_finish(TacticResult.SUCCESS)
                break
            if state == TacticStatus.FAILURE:
                print("\n[Main] ✗ 战术执行失败")
                tactic.on_finish(TacticResult.FAILURE)
                break

            time.sleep(0.1)
            rclpy.spin_once(node, timeout_sec=0.01)

        print("=" * 60)
        print("[Main] 执行完成")

        stats = scheduler.get_agent_stats()
        print("\n[Main] 最终统计:")
        print(f"  - 总智能体: {stats['total_agents']}")
        print(f"  - 在线: {stats['online_agents']}")
        print(f"  - 可用: {stats['available_agents']}")
        print(f"  - 已分配: {stats['assigned_agents']}")
        print(f"  - 平均电量: {stats['avg_battery']:.0%}")

    except KeyboardInterrupt:
        print("\n[Main] 被用户中断")
    except Exception as exc:
        print(f"\n[Main] 错误: {exc}")
        import traceback
        traceback.print_exc()
    finally:
        ROS2Bridge.shutdown()


if __name__ == "__main__":
    main()
