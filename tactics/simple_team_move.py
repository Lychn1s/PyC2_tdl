"""
改进的团队移动战术 - 支持招标系统和智能 Agent
"""
from pyc2_tdl.tactics.core.tactic_base import TacticBase, TacticStatus, TacticResult
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.core.scheduler import Scheduler
from pyc2_tdl.primitives import MoveTo, Wait


class ImprovedTeamMoveTactic(TacticBase):
    """
    改进的团队移动战术：
    1. 通过招标系统分配 Scout 和 Carrier
    2. 让 Scout 执行复杂的运动序列
    3. 让 Carrier 执行简单的运动
    4. 支持自动避障
    
    这个战术展示了如何：
    - 使用 Scheduler 进行智能体招标
    - 分配任务给选中的智能体
    - 释放智能体以供其他战术使用
    """

    description = "改进的团队移动战术 - 支持招标系统"

    def __init__(self, executor: PrimitiveExecutor, scheduler: Scheduler):
        super().__init__(tactic_id="improved_team_move")
        self.executor = executor
        self.scheduler = scheduler
        self.move_primitive = MoveTo(executor)
        self.wait_primitive = Wait(executor)
        
        self.assigned_scouts = []
        self.assigned_carriers = []
        self._step = 0
        self._max_steps = 5

    def on_start(self) -> None:
        """启动战术，通过招标系统分配智能体"""
        super().on_start()
        
        print(f"\n[ImprovedTeamMoveTactic] 开始执行")
        print(f"[ImprovedTeamMoveTactic] 当前可用智能体统计:")
        stats = self.scheduler.get_agent_stats()
        print(f"  - 总数: {stats['total_agents']}")
        print(f"  - 在线: {stats['online_agents']}")
        print(f"  - 可用: {stats['available_agents']}")
        print(f"  - 平均电量: {stats['avg_battery']:.0%}")
        
        # 第 1 步：招标 Scout
        print(f"\n[ImprovedTeamMoveTactic] 招标 3 个 Scout...")
        scout_candidates = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=3,
            requirements={
                "team": "scout",
                "min_battery": 0.5,
            },
            target_position=(0.0, 0.0),
            priority=8
        )
        
        if len(scout_candidates) < 3:
            print(f"[ImprovedTeamMoveTactic] ✗ Scout 招标失败：只找到 {len(scout_candidates)} 个")
            self.status = TacticStatus.FAILURE
            return
        
        # 分配 Scout
        scout_result = self.scheduler.assign(
            agents=scout_candidates,
            tactic_id=self.tactic_id,
            task_params={"mission": "movement"}
        )
        self.assigned_scouts = scout_result.assigned_agents
        print(f"[ImprovedTeamMoveTactic] ✓ 分配了 {len(self.assigned_scouts)} 个 Scout:")
        for agent in self.assigned_scouts:
            print(f"    - {agent.agent_id} (电量: {agent.battery:.0%}, 位置: {agent.position})")
        
        # 第 2 步：招标 Carrier
        print(f"\n[ImprovedTeamMoveTactic] 招标 2 个 Carrier...")
        carrier_candidates = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=2,
            requirements={
                "team": "carrier",
                "min_battery": 0.6,
            },
            target_position=(5.0, 0.0),
            priority=6
        )
        
        if len(carrier_candidates) < 2:
            print(f"[ImprovedTeamMoveTactic] ✗ Carrier 招标失败：只找到 {len(carrier_candidates)} 个")
            # Carrier 不是必需的，继续执行
        else:
            carrier_result = self.scheduler.assign(
                agents=carrier_candidates,
                tactic_id=self.tactic_id,
                task_params={"mission": "transport"}
            )
            self.assigned_carriers = carrier_result.assigned_agents
            print(f"[ImprovedTeamMoveTactic] ✓ 分配了 {len(self.assigned_carriers)} 个 Carrier:")
            for agent in self.assigned_carriers:
                print(f"    - {agent.agent_id} (电量: {agent.battery:.0%}, 位置: {agent.position})")
        
        self._step = 0

    def on_update(self) -> TacticStatus:
        """执行运动序列"""
        if self.status != TacticStatus.RUNNING:
            return self.status
        
        if not self.assigned_scouts:
            print("[ImprovedTeamMoveTactic] ✗ 没有分配的 Scout")
            self.status = TacticStatus.FAILURE
            return self.status
        
        # 定义运动步骤
        steps = [
            ("Scout 前进 2s（避开左侧障碍物）", 
             lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=2.0)),
            
            ("Scout 等待 1s", 
             lambda: self.wait_primitive.execute(duration=1.0)),
            
            ("Scout 右转 2s（绕过中心障碍物）", 
             lambda: self.move_primitive.execute("scout", linear_x=0.0, angular_z=-0.3, duration=2.0)),
            
            ("Scout 前进 3s（向右移动）", 
             lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
            
            ("Carrier 前进 2s（如果有分配）", 
             lambda: self._execute_carrier_move()),
        ]
        
        if self._step >= len(steps):
            print(f"\n[ImprovedTeamMoveTactic] ✓ 所有步骤完成")
            self.status = TacticStatus.SUCCESS
            return self.status
        
        label, fn = steps[self._step]
        print(f"\n[Step {self._step}] {label}")
        
        try:
            success = fn()
        except Exception as e:
            print(f"[ImprovedTeamMoveTactic] ✗ 步骤 {self._step} 出错: {e}")
            self.status = TacticStatus.FAILURE
            return self.status
        
        if success:
            self._step += 1
            if self._step >= len(steps):
                print(f"\n[ImprovedTeamMoveTactic] ✓ 所有步骤完成")
                self.status = TacticStatus.SUCCESS
        else:
            print(f"[ImprovedTeamMoveTactic] ✗ 步骤 {self._step} 失败")
            self.status = TacticStatus.FAILURE
        
        return self.status

    def _execute_carrier_move(self) -> bool:
        """执行 Carrier 运动（如果有分配）"""
        if not self.assigned_carriers:
            print("  (没有分配 Carrier，跳过)")
            return True
        
        return self.move_primitive.execute("carrier", linear_x=0.2, angular_z=0.0, duration=2.0)

    def on_finish(self, result: TacticResult) -> None:
        """清理资源，释放所有分配的智能体"""
        super().on_finish(result)
        
        print(f"\n[ImprovedTeamMoveTactic] 战术完成，结果: {result}")
        
        # 释放所有分配的智能体
        released_scouts = self.scheduler.release_all_for_tactic(self.tactic_id)
        released_carriers = self.scheduler.release_all_for_tactic(self.tactic_id)
        
        print(f"[ImprovedTeamMoveTactic] 释放了 {len(released_scouts)} 个 Scout")
        print(f"[ImprovedTeamMoveTactic] 释放了 {len(released_carriers)} 个 Carrier")
        
        # 打印最终统计
        stats = self.scheduler.get_agent_stats()
        print(f"\n[ImprovedTeamMoveTactic] 最终统计:")
        print(f"  - 可用智能体: {stats['available_agents']}")
        print(f"  - 已分配智能体: {stats['assigned_agents']}")
        print(f"  - 平均电量: {stats['avg_battery']:.0%}")


# 保留原始的 SimpleTeamMoveTactic 用于向后兼容
class SimpleTeamMoveTactic(TacticBase):
    """
    简单的团队移动战术 - 不使用招标系统
    用于向后兼容和基础测试
    """

    description = "简单的团队移动战术 - 基础版本"

    def __init__(self, executor: PrimitiveExecutor):
        super().__init__(tactic_id="simple_team_move")
        self._move = MoveTo(executor)
        self._wait = Wait(executor)
        self._step = 0

    def _steps(self):
        return [
            ("Scout 前进 2s", lambda: self._move.execute("scout", linear_x=0.3, angular_z=0.0, duration=2.0)),
            ("Scout 等待 2s", lambda: self._wait.execute(duration=2.0)),
            ("Scout 左转 3s", lambda: self._move.execute("scout", linear_x=0.0, angular_z=0.3, duration=3.0)),
            ("Scout 等待 1s", lambda: self._wait.execute(duration=1.0)),
            ("Carrier 前进 2s", lambda: self._move.execute("carrier", linear_x=0.3, angular_z=0.0, duration=2.0)),
        ]

    def on_start(self) -> None:
        super().on_start()
        self._step = 0
        print("[SimpleTeamMoveTactic] 启动")

    def on_update(self) -> TacticStatus:
        steps = self._steps()

        if self._step >= len(steps):
            print("[SimpleTeamMoveTactic] ✓ 所有步骤完成")
            self.status = TacticStatus.SUCCESS
            return self.status

        label, fn = steps[self._step]
        print(f"[Step {self._step}] {label}")
        try:
            success = fn()
        except Exception as e:
            print(f"[SimpleTeamMoveTactic] ✗ 步骤 {self._step} 出错: {e}")
            self.status = TacticStatus.FAILURE
            return self.status

        if success:
            self._step += 1
            if self._step >= len(steps):
                print("[SimpleTeamMoveTactic] ✓ 所有步骤完成")
                self.status = TacticStatus.SUCCESS
        else:
            print(f"[SimpleTeamMoveTactic] ✗ 步骤 {self._step} 失败")
            self.status = TacticStatus.FAILURE

        return self.status

    def on_finish(self, result: TacticResult) -> None:
        super().on_finish(result)
        print(f"[SimpleTeamMoveTactic] 完成，结果: {result}")
