"""TeamGoto primitive - move a whole team to (x, y)."""
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor


class TeamGoto:
    """Drive every member of a team to an absolute (x, y) goal.

    Executed by FlexBE behavior `TeamGotoBehavior`, which publishes
    `"GOTO x y"` (std_msgs/String) to `/{team_name}_team/control` and
    waits until all members' `/{robot}/true_pose` are within tolerance.
    """

    def __init__(self, executor: PrimitiveExecutor):
        self.executor = executor

    def execute(
        self,
        team_name: str,
        x: float,
        y: float,
        tolerance: float = 0.22,
        timeout: float = 60.0,
    ) -> bool:
        params = {
            "team_name": team_name,
            "x": float(x),
            "y": float(y),
            "tolerance": float(tolerance),
            "timeout": float(timeout),
            "wait_result": True,
        }
        return self.executor.execute("team_goto", params)
