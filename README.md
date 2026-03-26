# PyC2 TDL

> **Tactic-Driven Layer** — PyC2 的战术编排与 FlexBE 执行引擎桥接框架

PyC2 TDL 是一个轻量级的**战术编排框架**，负责高层任务调度与编排，通过适配层与 FlexBE 行为引擎和 ROS2 机器人集群对接。它实现了「PyC2 下达战术 → 适配层翻译 → FlexBE 执行原语 → 机器人集群运动」的完整链路。

---

## 架构概览

```
PyC2 TDL（本仓库）
├── tactics/          战术层：定义高层任务序列
├── primitives/       原语层：最小动作单元封装
├── adapters/         适配层：桥接 FlexBE / ROS2
└── core/             核心层：调度、注册、事件总线
        │
        │  /pyc2/commands  (std_msgs/String JSON, ROS2 topic)
        ▼
pyc2_command_handler  （FlexBE 侧 ROS2 节点）
        │
        │  /{team}_team/cmd_vel  (geometry_msgs/Twist)
        ▼
ros2_robot_controller （Webots 内部控制器）
        │
        ▼
Webots 仿真 / 真实机器人集群
```

---

## 目录结构

```text
pyc2_tdl/
├── main.py                            # 程序入口，驱动循环
├── core/
│   ├── registry.py                    # 战术注册中心（自动发现 + 元数据导出）
│   ├── scheduler.py                   # 智能体调度器（招标 / 能力过滤 / 分配）
│   └── event_bus.py                   # 异步事件总线（发布 / 订阅）
├── adapters/
│   ├── ros2_bridge.py                 # ROS2 单例节点与 Publisher 缓存
│   ├── flexbe_adapter.py              # 命令发布 + 结果等待
│   └── primitive_executor.py          # 原语执行统一入口
├── primitives/
│   └── move_to.py                     # MoveTo / Wait 原语封装
└── tactics/
    ├── core/
    │   └── tactic_base.py             # TacticBase 抽象基类
    └── simple_team_move.py            # Demo 战术：5步集群运动
```

---

## 环境要求

| 依赖 | 版本 |
|------|------|
| Python | 3.12+ |
| ROS2 | Jazzy |
| RMW | `rmw_fastrtps_cpp` |
| Webots | R2025a（可选）|

> ROS2 Jazzy 默认使用 CycloneDDS，本项目强制使用 FastRTPS（WSL2 兼容）。

---

## 快速开始

### 1. 配置 ROS2 环境

```bash
# 一键配置（首次运行后每个新终端都需要 source）
source /root/setup_ros_env.sh
```

`setup_ros_env.sh` 内容：

```bash
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export FASTRTPS_DEFAULT_PROFILES_FILE=/root/fastrtps_no_shm.xml
export ROS_LOG_DIR=/tmp/ros_log
```

### 2. 启动 FlexBE 端命令监听器

```bash
# 终端 1
source /root/setup_ros_env.sh
cd /root/flexbe_ws && source install/setup.bash
ros2 run flexbe_webots_swarm_flexbe_states pyc2_command_handler
```

预期输出：
```
[INFO] [pyc2_command_handler]: PyC2CommandHandler ready, listening on /pyc2/commands
```

### 3. 运行 PyC2 主程序

```bash
# 终端 2
source /root/setup_ros_env.sh
cd /root
python3 -m pyc2_tdl.main
```

预期输出：
```
[Main] ROS2 node initialized
[Main] Waiting for handler to subscribe to /pyc2/commands...
[Main] Handler detected on /pyc2/commands
[SimpleTeamMoveTactic] Started
[Main] Starting tactic execution loop...
[Step 0] Scout move forward 2s
[Step 1] Scout wait 2s
[Step 2] Scout turn left 3s
[Step 3] Scout wait 1s
[Step 4] Carrier move forward 2s
[SimpleTeamMoveTactic] All steps completed
[Main] Tactic succeeded!
```

### 4. 接入 Webots 仿真（可选）

```bash
# 终端 3（带正确 ROS2 环境启动 Webots）
bash /root/launch_webots.sh
```

打开 Webots 后点击播放按钮，`supervisor.py` 会自动生成 10 个 scout + 10 个 carrier 机器人，每个机器人订阅 `/{team}_team/cmd_vel`。

---

## ROS2 通信协议

### 命令话题：`/pyc2/commands`（`std_msgs/String`）

```json
{
  "command_id": "<uuid>",
  "command": "team_move" | "team_wait",
  "params": {
    "team_name": "scout" | "carrier",
    "linear_x": 0.3,
    "angular_z": 0.0,
    "duration": 2.0
  }
}
```

### 结果话题：`/pyc2/results`（`std_msgs/String`）

```json
{
  "command_id": "<same-uuid>",
  "status": "success" | "failure" | "canceled",
  "message": "optional diagnostic"
}
```

---

## 核心模块说明

### `core/`

| 模块 | 说明 |
|------|------|
| `registry.py` | `TacticRegistry`：用 `@TacticRegistry.register_tactic` 装饰器注册战术类，支持自动发现和元数据导出 |
| `scheduler.py` | `Scheduler`：维护 Agent 列表，支持按能力、电量、位置过滤和排序的招标分配 |
| `event_bus.py` | `EventBus`：轻量级发布/订阅总线，用于战术间异步通信（超时、完成、掉线等事件）|

### `adapters/`

| 模块 | 说明 |
|------|------|
| `ros2_bridge.py` | 单例模式管理 ROS2 Node 和 Publisher，避免重复初始化 |
| `flexbe_adapter.py` | 发布 JSON 命令到 `/pyc2/commands`，阻塞等待 `/pyc2/results` 回传（带超时保护和竞态修复）|
| `primitive_executor.py` | 统一原语调用入口，屏蔽 FlexBE 协议细节 |

### `primitives/`

| 原语 | 说明 |
|------|------|
| `MoveTo` | 驱动指定集群以 `linear_x` / `angular_z` 速度运动 `duration` 秒 |
| `Wait` | 等待 `duration` 秒 |

### `tactics/`

| 战术 | 说明 |
|------|------|
| `SimpleTeamMoveTactic` | Demo 战术，依次执行：Scout 前进 2s → 等待 2s → 左转 3s → 等待 1s → Carrier 前进 2s |

---

## 新增战术指南

```python
# tactics/my_tactic.py
from pyc2_tdl.tactics.core.tactic_base import TacticBase, TacticStatus, TacticResult
from pyc2_tdl.adapters.primitive_executor import PrimitiveExecutor
from pyc2_tdl.primitives.move_to import MoveTo
from pyc2_tdl.core.registry import TacticRegistry

@TacticRegistry.register_tactic
class MyTactic(TacticBase):
    description = "我的自定义战术"

    def __init__(self, executor: PrimitiveExecutor):
        super().__init__(tactic_id="my_tactic")
        self._move = MoveTo(executor)

    def on_start(self) -> None:
        super().on_start()

    def on_update(self) -> TacticStatus:
        success = self._move.execute("scout", linear_x=0.5, angular_z=0.0, duration=3.0)
        if success:
            self.status = TacticStatus.SUCCESS
        else:
            self.status = TacticStatus.FAILURE
        return self.status

    def on_finish(self, result: TacticResult) -> None:
        super().on_finish(result)
```

---

## 路线图

- [x] 最小链路跑通（PyC2 → FlexBE → 机器人集群）
- [x] `team_move` / `team_wait` 原语
- [x] `SimpleTeamMoveTactic` Demo 战术
- [x] ROS2 FastRTPS + WSL2 兼容
- [ ] `search_area` 原语
- [ ] `overhead_scan` 复合战术
- [ ] `logic_gates/` 组合逻辑（AND / OR / Sequence / Parallel）
- [ ] `Scheduler.score()` 智能体评分实现
- [ ] 多战术并行执行
- [ ] 行为树包装

---

## 相关仓库

| 仓库 | 说明 |
|------|------|
| `flexbe_webots_swarm` | FlexBE 状态包 + `pyc2_command_handler` 节点 |
| `webots_ws` | Webots 仿真世界 + 机器人控制器 |

---

## 设计原则

**PyC2 不直接依赖具体 FlexBE 状态实现细节；PyC2 只调用 Adapter。**

这意味着如果未来替换掉 FlexBE，只需重写 `adapters/` 层，上层 tactics 和 primitives 无需改动。
