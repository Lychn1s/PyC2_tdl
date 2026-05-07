from __future__ import annotations

import json
import time
import uuid
import threading
from typing import Any, Dict, Optional

import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from std_msgs.msg import String

from .ros2_bridge import ROS2Bridge


class FlexBEAdapter:
    """
    FlexBE 侧：实现一个订阅 /pyc2/commands 的节点，解析 JSON 后触发相应状态机，
    完成后在 /pyc2/results 发回结果。

    Protocol (suggested):
      - Command topic (std_msgs/String):
        {
          "command_id": "<uuid>",
          "command": "team_move" | "team_wait" | ...,
          "params": { ... }
        }

      - Result topic (std_msgs/String):
        {
          "command_id": "<same-uuid>",
          "status": "success" | "failure" | "canceled",
          "message": "optional diagnostic"
        }

    """

    def __init__(
        self,
        command_topic: str = "/pyc2/commands",
        result_topic: str = "/pyc2/results",
    ) -> None:
        self._node = ROS2Bridge.get_node()
        self._command_topic = command_topic
        self._result_topic = result_topic
        self._pub = ROS2Bridge.get_publisher(self._command_topic, String, reliable=False)

        # Lazy subscription for results
        self._result_sub = None
        self._pending: Dict[str, Dict[str, Any]] = {}
        self._events: Dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    # --------------- public high-level helpers ---------------

    def execute_team_move(
        self,
        *,
        team_name: str,
        linear_x: float,
        angular_z: float,
        duration: float,
        wait_result: bool = False,
        timeout: float = 10.0,
    ) -> bool:
        payload = {
            "command": "team_move",
            "params": {
                "team_name": team_name,
                "linear_x": float(linear_x),
                "angular_z": float(angular_z),
                "duration": float(duration),
            },
        }
        result = self._send_command(payload, wait_result=wait_result, timeout=timeout)
        if not wait_result:
            return True
        return bool(result and result.get("status") == "success")

    def execute_team_wait(
        self,
        *,
        duration: float,
        wait_result: bool = False,
        timeout: float = 10.0,
    ) -> bool:
        payload = {
            "command": "team_wait",
            "params": {
                "duration": float(duration),
            },
        }
        result = self._send_command(payload, wait_result=wait_result, timeout=timeout)
        if not wait_result:
            return True
        return bool(result and result.get("status") == "success")

    def execute_team_goto(
        self,
        *,
        team_name: str,
        x: float,
        y: float,
        tolerance: float = 0.22,
        timeout: float = 60.0,
        wait_result: bool = True,
        result_timeout: float = 90.0,
    ) -> bool:
        """Drive every member of `team_name` to absolute goal (x, y).

        Dispatches to FlexBE `TeamGotoBehavior` via /pyc2/commands.
        `result_timeout` must exceed the behavior's internal `timeout`.
        """
        payload = {
            "command": "team_goto",
            "params": {
                "team_name": team_name,
                "x": float(x),
                "y": float(y),
                "tolerance": float(tolerance),
                "timeout": float(timeout),
            },
        }
        result = self._send_command(payload, wait_result=wait_result, timeout=result_timeout)
        if not wait_result:
            return True
        return bool(result and result.get("status") == "success")

    def execute_formation_goto(
        self,
        *,
        members,
        x: float,
        y: float,
        tolerance: float = 0.22,
        timeout: float = 60.0,
        wait_result: bool = True,
        result_timeout: float = 90.0,
    ) -> bool:
        """Drive an explicit member list through formation_coordinator to (x, y).

        Dispatches to FlexBE `FormationGotoBehavior` via /pyc2/commands.
        """
        payload = {
            "command": "formation_goto",
            "params": {
                "members": list(members),
                "x": float(x),
                "y": float(y),
                "tolerance": float(tolerance),
                "timeout": float(timeout),
            },
        }
        result = self._send_command(payload, wait_result=wait_result, timeout=result_timeout)
        if not wait_result:
            return True
        return bool(result and result.get("status") == "success")

    # --------------- core send/wait logic ---------------

    def _ensure_result_subscribed(self) -> None:
        if self._result_sub is not None:
            return
        qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
        )
        self._result_sub = self._node.create_subscription(
            String, self._result_topic, self._on_result_msg, qos
        )

    def _on_result_msg(self, msg: String) -> None:
        try:
            data = json.loads(msg.data)
        except Exception:
            return
        cmd_id = data.get("command_id")
        if not cmd_id:
            return
        with self._lock:
            self._pending[cmd_id] = data
            ev = self._events.get(cmd_id)
            if ev:
                ev.set()

    def _send_command(
        self,
        body: Dict[str, Any],
        *,
        wait_result: bool,
        timeout: float,
    ) -> Optional[Dict[str, Any]]:
        cmd_id = str(uuid.uuid4())
        payload = {"command_id": cmd_id, **body}
        msg = String()
        msg.data = json.dumps(payload, ensure_ascii=False)

        import logging
        log = logging.getLogger("FlexBEAdapter")

        log.debug(f"[FlexBEAdapter] Sending command: {payload}")

        # Prepare event BEFORE publishing to avoid race condition
        if wait_result:
            self._ensure_result_subscribed()
            ev = threading.Event()
            with self._lock:
                self._events[cmd_id] = ev

        # Publish command
        self._pub.publish(msg)
        log.debug(f"[FlexBEAdapter] Command published to {self._command_topic}")

        if not wait_result:
            return None

        deadline = time.time() + float(timeout)
        log.debug(f"[FlexBEAdapter] Waiting for result, timeout={timeout}s")
        try:
            while time.time() < deadline:
                try:
                    rclpy.spin_once(self._node, timeout_sec=0.05)
                except Exception as e:
                    log.error(f"[FlexBEAdapter] spin_once error: {e}")
                    break
                if ev.is_set():
                    log.debug(f"[FlexBEAdapter] Got result for {cmd_id}")
                    break
            else:
                log.warning(f"[FlexBEAdapter] Timeout waiting for result of {cmd_id}")

            with self._lock:
                result = self._pending.pop(cmd_id, None)
            log.debug(f"[FlexBEAdapter] Result: {result}")
            return result
        finally:
            with self._lock:
                self._events.pop(cmd_id, None)
