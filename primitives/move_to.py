"""Move and Wait primitives - wrapper around PrimitiveExecutor."""
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor


class MoveTo:
    """Execute a team move command."""

    def __init__(self, executor: PrimitiveExecutor):
        self.executor = executor

    def execute(self, team_name: str, linear_x: float, angular_z: float, duration: float) -> bool:
        """
        Execute team move.

        Args:
            team_name: 'scout' or 'carrier'
            linear_x: forward velocity
            angular_z: angular velocity
            duration: duration in seconds

        Returns:
            True if successful, False otherwise
        """
        params = {
            "team_name": team_name,
            "linear_x": linear_x,
            "angular_z": angular_z,
            "duration": duration,
            "wait_result": True,
        }
        return self.executor.execute("team_move", params)


class Wait:
    """Execute a wait command."""

    def __init__(self, executor: PrimitiveExecutor):
        self.executor = executor

    def execute(self, duration: float) -> bool:
        """
        Execute wait.

        Args:
            duration: duration in seconds

        Returns:
            True if successful, False otherwise
        """
        params = {
            "duration": duration,
            "wait_result": True,
        }
        return self.executor.execute("team_wait", params)
