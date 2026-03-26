"""Simple team move tactic - minimal demo."""
from pyc2_tdl.tactics.core.tactic_base import TacticBase, TacticStatus, TacticResult
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.primitives.move_to import MoveTo, Wait


class SimpleTeamMoveTactic(TacticBase):
    """
    Simple demo tactic:
      1. Scout moves forward 2s
      2. Scout waits 2s
      3. Scout turns left 3s
      4. Scout waits 1s
      5. Carrier moves forward 2s
    Mirrors the FlexBE SwarmMoveExample1 behavior.
    """

    description = "Minimal demo: scout forward/wait/turn, carrier forward"

    def __init__(self, executor: PrimitiveExecutor):
        super().__init__(tactic_id="simple_team_move")
        self._move = MoveTo(executor)
        self._wait = Wait(executor)
        self._step = 0

    # Steps: (description, callable)
    def _steps(self):
        return [
            ("Scout move forward 2s",  lambda: self._move.execute("scout",   linear_x=0.3,  angular_z=0.0, duration=2.0)),
            ("Scout wait 2s",          lambda: self._wait.execute(duration=2.0)),
            ("Scout turn left 3s",     lambda: self._move.execute("scout",   linear_x=0.0,  angular_z=0.3, duration=3.0)),
            ("Scout wait 1s",          lambda: self._wait.execute(duration=1.0)),
            ("Carrier move forward 2s",lambda: self._move.execute("carrier", linear_x=0.3,  angular_z=0.0, duration=2.0)),
        ]

    def on_start(self) -> None:
        super().on_start()   # sets self.status = TacticStatus.RUNNING
        self._step = 0
        print("[SimpleTeamMoveTactic] Started")

    def on_update(self) -> TacticStatus:
        steps = self._steps()

        if self._step >= len(steps):
            print("[SimpleTeamMoveTactic] All steps completed")
            self.status = TacticStatus.SUCCESS
            return self.status

        label, fn = steps[self._step]
        print(f"[Step {self._step}] {label}")
        try:
            success = fn()
        except Exception as e:
            print(f"[SimpleTeamMoveTactic] Error at step {self._step}: {e}")
            self.status = TacticStatus.FAILURE
            return self.status

        if success:
            self._step += 1
            # If this was the last step, mark success immediately
            if self._step >= len(steps):
                print("[SimpleTeamMoveTactic] All steps completed")
                self.status = TacticStatus.SUCCESS
        else:
            print(f"[SimpleTeamMoveTactic] Step {self._step} failed")
            self.status = TacticStatus.FAILURE

        return self.status

    def on_finish(self, result: TacticResult) -> None:
        super().on_finish(result)
        print(f"[SimpleTeamMoveTactic] Finished with result: {result}")
