from __future__ import annotations

from typing import Any, Dict

from .flexbe_adapter import FlexBEAdapter


class PrimitiveExecutor:
    """
    Thin wrapper around FlexBEAdapter to expose a stable execute() API for tactics.
    Initially supports "team_move" and "team_wait" primitives driven by JSON commands.
    """

    def __init__(self) -> None:
        self._adapter = FlexBEAdapter()

    def execute(self, primitive: str, params: Dict[str, Any]) -> bool:
        if primitive == "team_move":
            return self._adapter.execute_team_move(
                team_name=str(params["team_name"]),
                linear_x=float(params.get("linear_x", 0.0)),
                angular_z=float(params.get("angular_z", 0.0)),
                duration=float(params.get("duration", 1.0)),
                wait_result=bool(params.get("wait_result", True)),
                timeout=float(params.get("timeout", 15.0)),
            )
        if primitive == "team_wait":
            return self._adapter.execute_team_wait(
                duration=float(params.get("duration", 1.0)),
                wait_result=bool(params.get("wait_result", True)),
                timeout=float(params.get("timeout", 15.0)),
            )
        if primitive == "team_goto":
            behavior_timeout = float(params.get("timeout", 60.0))
            return self._adapter.execute_team_goto(
                team_name=str(params["team_name"]),
                x=float(params["x"]),
                y=float(params["y"]),
                tolerance=float(params.get("tolerance", 0.22)),
                timeout=behavior_timeout,
                wait_result=bool(params.get("wait_result", True)),
                result_timeout=float(params.get("result_timeout", behavior_timeout + 30.0)),
            )
        if primitive == "formation_goto":
            behavior_timeout = float(params.get("timeout", 60.0))
            return self._adapter.execute_formation_goto(
                members=list(params["members"]),
                x=float(params["x"]),
                y=float(params["y"]),
                tolerance=float(params.get("tolerance", 0.22)),
                timeout=behavior_timeout,
                wait_result=bool(params.get("wait_result", True)),
                result_timeout=float(params.get("result_timeout", behavior_timeout + 30.0)),
            )
        raise ValueError(f"Unknown primitive: {primitive}")
