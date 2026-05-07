"""
避障导航战术 - 验证招标系统和智能 Agent 的自动避障功能
"""
from pyc2_tdl.tactics.core.tactic_base import TacticBase, TacticStatus, TacticResult
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.core.scheduler import Scheduler
from pyc2_tdl.primitives import MoveTo, Wait


class ObstacleAvoidanceTactic(TacticBase):
    """
    避障导航战术：
    
    功能：
    1. 通过招标系统分配 Scout 智能体
    2. 让 Scout 在有障碍物的环境中导航
    3. 验证智能 Agent 的自动避障功能
    4. 监控 Agent 的红外传感器数据
    
    这个战术展示了：
    - 高优先级任务分配
    - 复杂的导航路径规划
    - 与智能 Agent 的协作
    """

    description = "避障导航战术 - 验证自动避障功能"

    def __init__(self, executor: PrimitiveExecutor, scheduler: Scheduler):
        super().__init__(tactic_id="obstacle_avoidance")
        self.executor = executor
        self.scheduler = scheduler
        self.move_primitive = MoveTo(executor)
        self.wait_primitive = Wait(executor)
        
        self.assigned_agents = []
        self._step = 0
        self._waypoints = [
            # 起点
            (0.0, 0.0, "起点"),
            # 向右移动，避开左侧障碍物
            (3.0, 0.0, "向右移动"),
            # 向上移动，避开中心障碍物
            (3.0, 3.0, "向上移动"),
            # 向右继续，避开上方障碍物
            (6.0, 3.0, "继续向右"),
            # 向下移动
            (6.0, 0.0, "向下移动"),
            # 返回起点
            (0.0, 0.0, "返回起点"),
        ]

    def on_start(self) -> None:
        """启动战术，分配高优先级的 Scout"""
        super().on_start()
        
        print(f"\n{'='*60}")
        print(f"[ObstacleAvoidanceTactic] 避障导航战术启动")
        print(f"{'='*60}")
        
        # 显示当前智能体状态
        stats = self.scheduler.get_agent_stats()
        print(f"\n[ObstacleAvoidanceTactic] 当前智能体状态:")
        print(f"  - 总数: {stats['total_agents']}")
        print(f"  - 在线: {stats['online_agents']}")
        print(f"  - 可用: {stats['available_agents']}")
        print(f"  - 已分配: {stats['assigned_agents']}")
        print(f"  - 平均电量: {stats['avg_battery']:.0%}")
        
        # 招标：需要 2 个 Scout，高优先级
        print(f"\n[ObstacleAvoidanceTactic] 招标 2 个 Scout（高优先级）...")
        candidates = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=2,
            requirements={
                "team": "scout",
                "min_battery": 0.6,
            },
            target_position=(0.0, 0.0),
            priority=9  # 高优先级
        )
        
        if len(candidates) < 2:
            print(f"[ObstacleAvoidanceTactic] ✗ 招标失败：只找到 {len(candidates)} 个 Scout")
            self.status = TacticStatus.FAILURE
            return
        
        # 分配任务
        result = self.scheduler.assign(
            agents=candidates,
            tactic_id=self.tactic_id,
            task_params={
                "mission": "obstacle_avoidance",
                "waypoints": self._waypoints
            }
        )
        
        self.assigned_agents = result.assigned_agents
        print(f"\n[ObstacleAvoidanceTactic] ✓ 分配了 {len(self.assigned_agents)} 个 Scout:")
        for agent in self.assigned_agents:
            print(f"    - {agent.agent_id}")
            print(f"      位置: {agent.position}")
            print(f"      电量: {agent.battery:.0%}")
            print(f"      负载: {agent.load:.0%}")
        
        print(f"\n[ObstacleAvoidanceTactic] 导航路径:")
        for i, (x, y, desc) in enumerate(self._waypoints):
            print(f"  {i}. ({x:5.1f}, {y:5.1f}) - {desc}")
        
        self._step = 0

    def on_update(self) -> TacticStatus:
        """执行避障导航"""
        if self.status != TacticStatus.RUNNING:
            return self.status
        
        if not self.assigned_agents:
            print("[ObstacleAvoidanceTactic] ✗ 没有分配的智能体")
            self.status = TacticStatus.FAILURE
            return self.status
        
        # 定义导航步骤
        steps = [
            # 第 1 段：向右移动（避开左侧障碍物）
            ("向右移动 3m（避开左侧障碍物）",
             lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
            
            # 第 2 段：等待
            ("等待 1s",
             lambda: self.wait_primitive.execute(duration=1.0)),
            
            # 第 3 段：向上移动（避开中心障碍物）
            ("向上移动 3m（避开中心障碍物）",
             lambda: self.move_primitive.execute("scout", linear_x=0.0, angular_z=0.3, duration=2.0)),
            
            ("继续向上移动",
             lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
            
            # 第 4 段：等待
            ("等待 1s",
             lambda: self.wait_primitive.execute(duration=1.0)),
            
            # 第 5 段：向右继续（避开上方障碍物）
            ("向右继续移动 3m",
             lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
            
            # 第 6 段：向下移动
            ("向下移动 3m",
             lambda: self.move_primitive.execute("scout", linear_x=0.0, angular_z=-0.3, duration=2.0)),
            
            ("继续向下移动",
             lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
            
            # 第 7 段：返回起点
            ("等待 1s",
             lambda: self.wait_primitive.execute(duration=1.0)),
            
            ("返回起点（向左移动）",
             lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
        ]
        
        if self._step >= len(steps):
            print(f"\n[ObstacleAvoidanceTactic] ✓ 导航完成")
            self.status = TacticStatus.SUCCESS
            return self.status
        
        label, fn = steps[self._step]
        print(f"\n[Step {self._step}/{len(steps)-1}] {label}")
        
        try:
            success = fn()
        except Exception as e:
            print(f"[ObstacleAvoidanceTactic] ✗ 步骤 {self._step} 出错: {e}")
            import traceback
            traceback.print_exc()
            self.status = TacticStatus.FAILURE
            return self.status
        
        if success:
            self._step += 1
            if self._step >= len(steps):
                print(f"\n[ObstacleAvoidanceTactic] ✓ 所有导航步骤完成")
                self.status = TacticStatus.SUCCESS
        else:
            print(f"[ObstacleAvoidanceTactic] ✗ 步骤 {self._step} 失败")
            self.status = TacticStatus.FAILURE
        
        return self.status

    def on_finish(self, result: TacticResult) -> None:
        """清理资源"""
        super().on_finish(result)
        
        print(f"\n{'='*60}")
        print(f"[ObstacleAvoidanceTactic] 战术完成")
        print(f"{'='*60}")
        print(f"结果: {result}")
        
        # 释放所有分配的智能体
        released = self.scheduler.release_all_for_tactic(self.tactic_id)
        print(f"\n[ObstacleAvoidanceTactic] 释放了 {len(released)} 个智能体:")
        for agent_id in released:
            print(f"  - {agent_id}")
        
        # 打印最终统计
        stats = self.scheduler.get_agent_stats()
        print(f"\n[ObstacleAvoidanceTactic] 最终统计:")
        print(f"  - 可用智能体: {stats['available_agents']}")
        print(f"  - 已分配智能体: {stats['assigned_agents']}")
        print(f"  - 平均电量: {stats['avg_battery']:.0%}")
        print(f"{'='*60}\n")


class FormationMoveTactic(TacticBase):
    """
    编队移动战术 - 验证多智能体协作
    
    功能：
    1. 分配多个 Scout 和 Carrier
    2. 让它们以编队形式移动
    3. 验证招标系统的多智能体分配
    """

    description = "编队移动战术 - 验证多智能体协作"

    def __init__(self, executor: PrimitiveExecutor, scheduler: Scheduler):
        super().__init__(tactic_id="formation_move")
        self.executor = executor
        self.scheduler = scheduler
        self.move_primitive = MoveTo(executor)
        self.wait_primitive = Wait(executor)
        
        self.scout_agents = []
        self.carrier_agents = []
        self._step = 0

    def on_start(self) -> None:
        """启动编队移动"""
        super().on_start()
        
        print(f"\n{'='*60}")
        print(f"[FormationMoveTactic] 编队移动战术启动")
        print(f"{'='*60}")
        
        # 招标 Scout
        print(f"\n[FormationMoveTactic] 招标 4 个 Scout...")
        scout_candidates = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=4,
            requirements={"team": "scout", "min_battery": 0.5},
            target_position=(0.0, 0.0),
            priority=7
        )
        
        if len(scout_candidates) >= 4:
            result = self.scheduler.assign(scout_candidates, self.tactic_id)
            self.scout_agents = result.assigned_agents
            print(f"[FormationMoveTactic] ✓ 分配了 {len(self.scout_agents)} 个 Scout")
        else:
            print(f"[FormationMoveTactic] ⚠ 只找到 {len(scout_candidates)} 个 Scout")
            self.scout_agents = scout_candidates
        
        # 招标 Carrier
        print(f"\n[FormationMoveTactic] 招标 2 个 Carrier...")
        carrier_candidates = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=2,
            requirements={"team": "carrier", "min_battery": 0.6},
            target_position=(0.0, 0.0),
            priority=5
        )
        
        if len(carrier_candidates) >= 2:
            result = self.scheduler.assign(carrier_candidates, self.tactic_id)
            self.carrier_agents = result.assigned_agents
            print(f"[FormationMoveTactic] ✓ 分配了 {len(self.carrier_agents)} 个 Carrier")
        else:
            print(f"[FormationMoveTactic] ⚠ 只找到 {len(carrier_candidates)} 个 Carrier")
            self.carrier_agents = carrier_candidates
        
        self._step = 0

    def on_update(self) -> TacticStatus:
        """执行编队移动"""
        if self.status != TacticStatus.RUNNING:
            return self.status
        
        if not self.scout_agents:
            print("[FormationMoveTactic] ✗ 没有分配的 Scout")
            self.status = TacticStatus.FAILURE
            return self.status
        
        steps = [
            ("编队前进 3s", lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
            ("编队等待 1s", lambda: self.wait_primitive.execute(duration=1.0)),
            ("编队左转 2s", lambda: self.move_primitive.execute("scout", linear_x=0.0, angular_z=0.3, duration=2.0)),
            ("编队前进 3s", lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
            ("编队右转 2s", lambda: self.move_primitive.execute("scout", linear_x=0.0, angular_z=-0.3, duration=2.0)),
            ("编队前进 3s", lambda: self.move_primitive.execute("scout", linear_x=0.3, angular_z=0.0, duration=3.0)),
        ]
        
        if self._step >= len(steps):
            print(f"\n[FormationMoveTactic] ✓ 编队移动完成")
            self.status = TacticStatus.SUCCESS
            return self.status
        
        label, fn = steps[self._step]
        print(f"\n[Step {self._step}] {label}")
        
        try:
            success = fn()
        except Exception as e:
            print(f"[FormationMoveTactic] ✗ 步骤 {self._step} 出错: {e}")
            self.status = TacticStatus.FAILURE
            return self.status
        
        if success:
            self._step += 1
            if self._step >= len(steps):
                self.status = TacticStatus.SUCCESS
        else:
            self.status = TacticStatus.FAILURE
        
        return self.status

    def on_finish(self, result: TacticResult) -> None:
        """清理资源"""
        super().on_finish(result)
        
        print(f"\n[FormationMoveTactic] 战术完成，结果: {result}")
        
        released = self.scheduler.release_all_for_tactic(self.tactic_id)
        print(f"[FormationMoveTactic] 释放了 {len(released)} 个智能体")
