"""MoveTo primitive - velocity-based team move wrapper."""
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor


class MoveTo:
    """Execute a team move command (velocity × duration)."""

    def __init__(self, executor: PrimitiveExecutor):
        self.executor = executor

    def execute(self, team_name: str, linear_x: float, angular_z: float, duration: float) -> bool:
        params = {
            "team_name": team_name,
            "linear_x": linear_x,
            "angular_z": angular_z,
            "duration": duration,
            "wait_result": True,
        }
        return self.executor.execute("team_move", params)
