"""StagedFormationMission — 三波次编队导航任务。

通过 Scheduler 就近竞标选人，用 FormationGoto 指定 members 列表执行。
每波次之间有 Wait 间隔。

Wave 1: 离 (3.2, -0.4) 最近的 5 台 Carrier
Wave 2: 离 (-2.4, 1.8) 最近的 4 台 Carrier
Wave 3: 离 (0.0, 0.4) 最近的 8 台 Scout
"""
from enum import Enum, auto
from typing import List

from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.core.scheduler import Agent, Scheduler
from pyc2_tdl.primitives import FormationGoto, Wait
from pyc2_tdl.tactics.core.tactic_base import TacticBase, TacticResult, TacticStatus


class _Phase(Enum):
    DISPATCH_WAVE1 = auto()
    WAIT_1_2 = auto()
    DISPATCH_WAVE2 = auto()
    WAIT_2_3 = auto()
    DISPATCH_WAVE3 = auto()
    DONE = auto()


# tolerance 语义: 每个成员距 *自己 sub_goal* 的判定半径 (anchor+offset 模式)
# 不是"距全局目标半径"。0.15 对应 carrier (~0.20m 直径) / scout (~0.15m 直径) 的合理停车精度。
_WAVES = [
    {
        "name": "wave1",
        "team": "carrier",
        "count": 5,
        "goal": (3.2, -0.4),
        "tolerance": 0.15,
        "timeout": 1440.0,
    },
    {
        "name": "wave2",
        "team": "carrier",
        "count": 4,
        "goal": (-2.4, 1.8),
        "tolerance": 0.15,
        "timeout": 1440.0,
    },
    {
        "name": "wave3",
        "team": "scout",
        "count": 8,
        "goal": (0.0, 0.4),
        "tolerance": 0.15,
        "timeout": 1440.0,
    },
]

INTER_WAVE_PAUSE = 2.0


class StagedFormationMission(TacticBase):
    """三波次编队导航: Scheduler 就近竞标 → FormationGoto 指定 members。"""

    description = "三波次编队导航 — Scheduler 就近选人 + FormationGoto"

    def __init__(self, executor: PrimitiveExecutor, scheduler: Scheduler):
        super().__init__(tactic_id="staged_formation_mission")
        self.executor = executor
        self.scheduler = scheduler
        self._formation_goto = FormationGoto(executor)
        self._wait = Wait(executor)
        self._phase: _Phase = _Phase.DISPATCH_WAVE1
        self._wave_members: dict[str, List[str]] = {}

    def _bid_for_wave(self, wave: dict) -> List[Agent]:
        agents = self.scheduler.bid(
            tactic_id=self.tactic_id,
            agent_count=wave["count"],
            requirements={"team": wave["team"]},
            target_position=wave["goal"],
            priority=8,
        )
        if agents:
            self.scheduler.assign(agents, self.tactic_id, {"wave": wave["name"]})
        return agents

    def on_start(self) -> None:
        super().on_start()
        print("\n[StagedFormationMission] 启动三波次编队导航")
        print(f"  Wave1: {_WAVES[0]['count']} carrier → {_WAVES[0]['goal']}")
        print(f"  Wave2: {_WAVES[1]['count']} carrier → {_WAVES[1]['goal']}")
        print(f"  Wave3: {_WAVES[2]['count']} scout  → {_WAVES[2]['goal']}")
        self._phase = _Phase.DISPATCH_WAVE1

    def _dispatch_wave(self, wave_idx: int) -> bool:
        wave = _WAVES[wave_idx]
        agents = self._bid_for_wave(wave)
        member_ids = [a.agent_id for a in agents]
        self._wave_members[wave["name"]] = member_ids

        if not member_ids:
            print(f"[StagedFormationMission] ✗ {wave['name']}: 没有可用 agent")
            return False

        x, y = wave["goal"]
        print(f"\n[StagedFormationMission] {wave['name']}: "
              f"{len(member_ids)} {wave['team']} → ({x}, {y})")
        print(f"  members: {member_ids}")
        print(f"  tolerance={wave['tolerance']}  timeout={wave['timeout']}s")

        ok = self._formation_goto.execute(
            members=member_ids,
            x=x,
            y=y,
            tolerance=wave["tolerance"],
            timeout=wave["timeout"],
        )

        if ok:
            print(f"[StagedFormationMission] ✓ {wave['name']} 完成")
        else:
            print(f"[StagedFormationMission] ✗ {wave['name']} 失败/超时")

        self.scheduler.release_all_for_tactic(self.tactic_id)
        return ok

    def _do_pause(self, label: str) -> bool:
        print(f"\n[StagedFormationMission] {label}: {INTER_WAVE_PAUSE}s 间隔")
        return self._wait.execute(duration=INTER_WAVE_PAUSE)

    def on_update(self) -> TacticStatus:
        if self.status != TacticStatus.RUNNING:
            return self.status

        if self._phase is _Phase.DISPATCH_WAVE1:
            if not self._dispatch_wave(0):
                self.status = TacticStatus.FAILURE
                return self.status
            self._phase = _Phase.WAIT_1_2
            return self.status

        if self._phase is _Phase.WAIT_1_2:
            if not self._do_pause("WAIT_1→2"):
                self.status = TacticStatus.FAILURE
                return self.status
            self._phase = _Phase.DISPATCH_WAVE2
            return self.status

        if self._phase is _Phase.DISPATCH_WAVE2:
            if not self._dispatch_wave(1):
                self.status = TacticStatus.FAILURE
                return self.status
            self._phase = _Phase.WAIT_2_3
            return self.status

        if self._phase is _Phase.WAIT_2_3:
            if not self._do_pause("WAIT_2→3"):
                self.status = TacticStatus.FAILURE
                return self.status
            self._phase = _Phase.DISPATCH_WAVE3
            return self.status

        if self._phase is _Phase.DISPATCH_WAVE3:
            if not self._dispatch_wave(2):
                self.status = TacticStatus.FAILURE
                return self.status
            self._phase = _Phase.DONE
            self.status = TacticStatus.SUCCESS
            return self.status

        self.status = TacticStatus.SUCCESS
        return self.status

    def on_finish(self, result: TacticResult) -> None:
        super().on_finish(result)
        released = self.scheduler.release_all_for_tactic(self.tactic_id)
        print(f"\n[StagedFormationMission] 完成 (result={result})")
        print(f"  释放 {len(released)} 个 agent")
        for wave_name, members in self._wave_members.items():
            print(f"  {wave_name}: {members}")
