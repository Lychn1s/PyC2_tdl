"""FormationGoto primitive - move an explicit member list via formation_coordinator."""
from typing import Sequence

from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor


class FormationGoto:
    """Drive a caller-specified set of robots to (x, y) through the
    formation_coordinator node.

    Executed by FlexBE behavior `FormationGotoBehavior`, which publishes
    a JSON command to `/formation_coordinator/control` and waits until
    every named member's `/{robot}/true_pose` is within tolerance.
    """

    def __init__(self, executor: PrimitiveExecutor):
        self.executor = executor

    def execute(
        self,
        members: Sequence[str],
        x: float,
        y: float,
        tolerance: float = 0.22,
        timeout: float = 60.0,
    ) -> bool:
        params = {
            "members": list(members),
            "x": float(x),
            "y": float(y),
            "tolerance": float(tolerance),
            "timeout": float(timeout),
            "wait_result": True,
        }
        return self.executor.execute("formation_goto", params)
