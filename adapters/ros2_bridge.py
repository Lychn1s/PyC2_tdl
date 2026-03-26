from __future__ import annotations

import threading
from typing import Dict, Tuple, Type

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy


class ROS2Bridge:
    """
    Singleton-like bridge that owns a single rclpy Node and caches publishers.
    Keeps the adapters layer simple and avoids multiple rclpy.init()/shutdown() calls.
    """

    _lock = threading.Lock()
    _node: Node | None = None
    _publishers: Dict[Tuple[str, str], object] = {}

    @classmethod
    def init(cls, node_name: str = "pyc2_bridge") -> Node:
        with cls._lock:
            if not rclpy.ok():
                rclpy.init()
            if cls._node is None:
                cls._node = rclpy.create_node(
                    node_name,
                    enable_rosout=True,
                    start_parameter_services=False,
                    allow_undeclared_parameters=True,
                    automatically_declare_parameters_from_overrides=True,
                )
            return cls._node

    @classmethod
    def shutdown(cls) -> None:
        with cls._lock:
            if cls._node is not None:
                cls._node.destroy_node()
                cls._node = None
                cls._publishers.clear()
            if rclpy.ok():
                rclpy.shutdown()

    @classmethod
    def get_node(cls) -> Node:
        node = cls.init()
        return node

    @classmethod
    def get_publisher(cls, topic: str, msg_type: Type, reliable: bool = False):
        node = cls.init()
        key = (topic, msg_type.__name__)
        if key in cls._publishers:
            return cls._publishers[key]
        qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE if reliable else ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        pub = node.create_publisher(msg_type, topic, qos)
        cls._publishers[key] = pub
        return pub
