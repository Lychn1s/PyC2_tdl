# PyC2 与 FlexBE 整合架构简述

## 1. 目标
PyC2 负责高层战术编排、资源调度和逻辑组合；FlexBE 负责具体执行状态与底层机器人控制。两者通过适配层连接，而不是直接耦合在一起。

---

## 2. 建议文件树

```text
pyc2_engine/
├── core/
│   ├── tactic_base.py
│   ├── registry.py
│   ├── scheduler.py
│   └── event_bus.py
├── adapters/
│   ├── flexbe_adapter.py
│   ├── primitive_executor.py
│   └── ros2_bridge.py
├── primitives/
│   ├── move_to.py
│   ├── search_area.py
│   ├── hover.py
│   └── return_home.py
├── tactics/
│   ├── overhead_scan.py
│   ├── recovery_land.py
│   ├── patrol.py
│   └── formation_move.py
├── logic_gates/
│   └── nodes.py
└── main.py
```

---

## 3. 各模块职责

### core/
- **tactic_base.py**：定义战术生命周期接口 `on_start / on_update / on_finish`
- **registry.py**：自动注册战术类，提取元数据
- **scheduler.py**：做任务招标和智能体分配
- **event_bus.py**：处理异步事件，如超时、掉线、完成回调

### adapters/
- **flexbe_adapter.py**：把 PyC2 的高层指令翻译成 FlexBE 可执行的状态调用
- **primitive_executor.py**：统一原语执行入口
- **ros2_bridge.py**：封装 ROS2 topic/pub/sub 通信

### primitives/
- 定义最小动作单元，如移动、搜索、悬停、返航
- 原语不直接写业务编排，只负责执行单个动作

### tactics/
- 组合多个原语形成可复用战术
- 如：扫描、回收、巡逻、编队移动

### logic_gates/
- 实现 AND / OR / NOT / Sequence / Parallel 等组合逻辑

### main.py
- 启动引擎，初始化调度器、事件总线、FlexBE 适配器，进入心跳循环

---

## 4. PyC2 和 FlexBE 的边界

### PyC2 负责
- 战术定义
- 战术组合
- 调度与资源分配
- 战术元数据管理
- 逻辑控制与任务流转

### FlexBE 负责
- 状态机执行
- 单步动作控制
- 与 swarm topic 的直接交互
- 控制具体机器人/小队动作

### 关键原则
**PyC2 不直接依赖具体 FlexBE 状态实现细节；PyC2 只调用 Adapter。**

也就是说：
- PyC2 说“执行 move_to”
- Adapter 再决定把它映射到 `team_move_state.py`、`team_wait_state.py` 或后续新增状态

这样以后如果你替换掉 FlexBE，PyC2 上层基本不用重写。

---

## 5. 后续实施顺序

### 第一步（先打通最小链路）
1. 实现 `tactic_base.py`
2. 实现 `registry.py`
3. 实现 `flexbe_adapter.py`
4. 用一个最简单原语 `move_to.py` 跑通 PyC2 -> FlexBE -> Robot

### 第二步（补齐基础能力）
5. 实现 `scheduler.py`
6. 实现 `event_bus.py`
7. 实现 `search_area.py` 和一个简单复合战术 `overhead_scan.py`

### 第三步（增强组合能力）
8. 实现 `logic_gates/nodes.py`
9. 实现复合战术和嵌套战术
10. 做多智能体任务分配和并行执行

### 第四步（后续扩展）
11. 行为树包装
12. 动态协议同步
13. 自定义参数类型扩展

---

## 6. 最终一句话总结
**FlexBE 作为执行层保留，PyC2 作为战术与调度层新增，中间通过 Adapter 解耦。**
