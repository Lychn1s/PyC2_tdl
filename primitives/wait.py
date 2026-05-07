"""Wait primitive - passive wait wrapper."""
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor


class Wait:
    """Execute a wait command."""

    def __init__(self, executor: PrimitiveExecutor):
        self.executor = executor

    def execute(self, duration: float) -> bool:
        params = {
            "duration": duration,
            "wait_result": True,
        }
        return self.executor.execute("team_wait", params)
