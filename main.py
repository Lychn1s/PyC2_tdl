"""PyC2 main entry point - minimal demo."""
import time
import rclpy
from std_msgs.msg import String
from pyc2_tdl.adapters.ros2_bridge import ROS2Bridge
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.tactics.core.tactic_base import TacticStatus, TacticResult
from pyc2_tdl.tactics.simple_team_move import SimpleTeamMoveTactic


def wait_for_subscriber(node, topic: str, msg_type, timeout: float = 15.0):
    """Wait until at least one subscriber is listening on the command topic."""
    from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
    qos = QoSProfile(
        reliability=ReliabilityPolicy.BEST_EFFORT,
        history=HistoryPolicy.KEEP_LAST,
        depth=1,
    )
    pub = node.create_publisher(msg_type, topic, qos)
    deadline = time.time() + timeout
    print(f"[Main] Waiting for handler to subscribe to {topic}...")
    while time.time() < deadline:
        rclpy.spin_once(node, timeout_sec=0.1)
        if pub.get_subscription_count() > 0:
            print(f"[Main] Handler detected on {topic}")
            node.destroy_publisher(pub)
            return True
        time.sleep(0.2)
    node.destroy_publisher(pub)
    print(f"[Main] WARNING: No handler found on {topic} after {timeout}s, proceeding anyway")
    return False


def main():
    """Main execution loop."""
    # ROS2Bridge is a singleton; init() is idempotent
    ROS2Bridge.init('pyc2_commander')
    node = ROS2Bridge.get_node()
    print("[Main] ROS2 node initialized")

    try:
        # Wait for pyc2_command_handler to be ready before sending commands
        wait_for_subscriber(node, '/pyc2/commands', String, timeout=15.0)

        # PrimitiveExecutor creates FlexBEAdapter internally,
        # which uses the same ROS2Bridge singleton node
        executor = PrimitiveExecutor()

        # Create and start tactic
        tactic = SimpleTeamMoveTactic(executor)
        tactic.on_start()

        # Main execution loop - on_update() blocks internally per step
        # (FlexBEAdapter.execute_team_* uses wait_result=True)
        print("[Main] Starting tactic execution loop...")
        while rclpy.ok():
            state = tactic.on_update()

            if state == TacticStatus.SUCCESS:
                print("[Main] Tactic succeeded!")
                tactic.on_finish(TacticResult.SUCCESS)
                break
            elif state == TacticStatus.FAILURE:
                print("[Main] Tactic failed!")
                tactic.on_finish(TacticResult.FAILURE)
                break
            # TacticStatus.RUNNING -> continue loop

        print("[Main] Execution complete")

    except KeyboardInterrupt:
        print("[Main] Interrupted by user")
    except Exception as e:
        print(f"[Main] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        ROS2Bridge.shutdown()


if __name__ == '__main__':
    main()
