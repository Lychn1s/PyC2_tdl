"""
示例战术：搜索区域（使用招标系统）
"""
from pyc2_tdl.tactics.core.tactic_base import TacticBase, TacticStatus, TacticResult
from pyc2_tdl.core.scheduler import Scheduler
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.primitives import MoveTo


class SearchAreaTactic(TacticBase):
    """
    搜索指定区域的战术。
    
    流程：
    1. 通过招标系统分配 3 个 scout 智能体
    2. 让它们分别前往区域的三个角落
    3. 等待所有智能体完成搜索
    4. 释放所有分配的智能体
    """

    description = "搜索指定区域"

    def __init__(
        self,
        scheduler: Scheduler,
        executor: PrimitiveExecutor,
        target_area: tuple,
    ):
        super().__init__(tactic_id="search_area")
        self.scheduler = scheduler
        self.executor = executor
        self.move_primitive = MoveTo(executor)
        self.target_area = target_area  # (center_x, center_y)
        self.assigned_agents = []
        self._step = 0

    def on_start(self) -> None:
        """启动战术，发起招标"""
        super().on_start()

        print(f"[SearchAreaTactic] 开始搜索区域 {self.target_area}")

        # 发起招标：需要 3 个 scout，电量 >= 0.5
        candidates = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=3,
            requirements={
                "min_battery": 0.5,
                "team": "scout",
                "capabilities": {"move": True},
            },
            target_position=self.target_area,
            priority=8,
        )

        if len(candidates) < 3:
            print(
                f"[SearchAreaTactic] 招标失败：只找到 {len(candidates)} 个智能体，需要 3 个"
            )
            self.status = TacticStatus.FAILURE
            return

        # 分配任务
        result = self.scheduler.assign(
            agents=candidates,
            tactic_id=self.tactic_id,
            task_params={"area": self.target_area},
        )

        self.assigned_agents = result.assigned_agents
        print(
            f"[SearchAreaTactic] 成功分配了 {len(self.assigned_agents)} 个智能体："
        )
        for agent in self.assigned_agents:
            print(f"  - {agent.agent_id} (电量: {agent.battery:.1%}, 位置: {agent.position})")

        self._step = 0

    def on_update(self) -> TacticStatus:
        """执行搜索逻辑"""
        if self.status != TacticStatus.RUNNING:
            return self.status

        if not self.assigned_agents:
            print("[SearchAreaTactic] 没有分配的智能体")
            self.status = TacticStatus.FAILURE
            return self.status

        # 简化的搜索逻辑：让每个智能体前往区域的不同位置
        center_x, center_y = self.target_area
        search_points = [
            (center_x - 5, center_y - 5),  # 左下
            (center_x + 5, center_y - 5),  # 右下
            (center_x, center_y + 5),      # 上中
        ]

        if self._step < len(self.assigned_agents):
            agent = self.assigned_agents[self._step]
            target = search_points[self._step]

            print(
                f"[SearchAreaTactic] Step {self._step}: {agent.agent_id} 前往 {target}"
            )

            # 计算距离和方向
            dx = target[0] - agent.position[0]
            dy = target[1] - agent.position[1]
            distance = (dx**2 + dy**2) ** 0.5

            if distance < 1.0:
                # 已到达目标
                print(f"[SearchAreaTactic] {agent.agent_id} 已到达搜索点")
                self._step += 1
            else:
                # 前往目标
                success = self.move_primitive.execute(
                    "scout",
                    linear_x=0.3,
                    angular_z=0.0,
                    duration=2.0,
                )
                if not success:
                    print(f"[SearchAreaTactic] {agent.agent_id} 移动失败")
                    self.status = TacticStatus.FAILURE
                    return self.status

        else:
            # 所有智能体都完成了搜索
            print("[SearchAreaTactic] 所有智能体完成搜索")
            self.status = TacticStatus.SUCCESS

        return self.status

    def on_finish(self, result: TacticResult) -> None:
        """清理资源，释放所有分配的智能体"""
        super().on_finish(result)

        print(f"[SearchAreaTactic] 战术完成，结果: {result}")

        # 释放所有分配的智能体
        released = self.scheduler.release_all_for_tactic(self.tactic_id)
        print(f"[SearchAreaTactic] 释放了 {len(released)} 个智能体")

        # 打印最终统计
        stats = self.scheduler.get_agent_stats()
        print(f"[SearchAreaTactic] 最终统计: {stats}")


class PatrolTactic(TacticBase):
    """
    巡逻战术：让分配的智能体在指定区域巡逻。
    
    展示如何使用招标系统的另一个例子。
    """

    description = "在指定区域巡逻"

    def __init__(
        self,
        scheduler: Scheduler,
        executor: PrimitiveExecutor,
        patrol_area: tuple,
    ):
        super().__init__(tactic_id="patrol")
        self.scheduler = scheduler
        self.executor = executor
        self.move_primitive = MoveTo(executor)
        self.patrol_area = patrol_area
        self.assigned_agents = []
        self._patrol_count = 0
        self._max_patrols = 3

    def on_start(self) -> None:
        """启动巡逻战术"""
        super().on_start()

        print(f"[PatrolTactic] 开始巡逻区域 {self.patrol_area}")

        # 招标：需要 2 个 carrier，电量 >= 0.6
        candidates = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=2,
            requirements={
                "min_battery": 0.6,
                "team": "carrier",
            },
            target_position=self.patrol_area,
            priority=5,
        )

        if len(candidates) < 2:
            print(f"[PatrolTactic] 招标失败：只找到 {len(candidates)} 个智能体")
            self.status = TacticStatus.FAILURE
            return

        result = self.scheduler.assign(
            agents=candidates,
            tactic_id=self.tactic_id,
            task_params={"area": self.patrol_area},
        )

        self.assigned_agents = result.assigned_agents
        print(f"[PatrolTactic] 分配了 {len(self.assigned_agents)} 个智能体进行巡逻")

    def on_update(self) -> TacticStatus:
        """执行巡逻逻辑"""
        if self.status != TacticStatus.RUNNING:
            return self.status

        if self._patrol_count >= self._max_patrols:
            print(f"[PatrolTactic] 完成 {self._max_patrols} 次巡逻")
            self.status = TacticStatus.SUCCESS
            return self.status

        # 让所有智能体前进
        for agent in self.assigned_agents:
            success = self.move_primitive.execute(
                "carrier",
                linear_x=0.2,
                angular_z=0.0,
                duration=3.0,
            )
            if not success:
                print(f"[PatrolTactic] {agent.agent_id} 巡逻失败")
                self.status = TacticStatus.FAILURE
                return self.status

        self._patrol_count += 1
        print(f"[PatrolTactic] 完成第 {self._patrol_count} 次巡逻")

        return self.status

    def on_finish(self, result: TacticResult) -> None:
        """清理资源"""
        super().on_finish(result)

        released = self.scheduler.release_all_for_tactic(self.tactic_id)
        print(f"[PatrolTactic] 释放了 {len(released)} 个智能体")
