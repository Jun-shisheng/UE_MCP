# Soft UE CLI — UE Agent 完整参考手册

> 本文档可直接注入 agent system prompt，用于驱动 AI 操作 Unreal Engine 5.7。

---

## 架构概述

```
AI Agent (Claude Code / Claude Desktop / Cursor)
    │
    │  终端执行: python -m soft_ue_cli <command>
    │  或 MCP stdio 直连
    ▼
soft-ue-cli (Python CLI, 本地)
    │
    │  HTTP/JSON-RPC  →  http://127.0.0.1:8080
    ▼
SoftUEBridge 插件 (C++ UGameInstanceSubsystem, UE 内部)
    │
    │  调用 UE C++ API（游戏线程）
    ▼
Unreal Engine 5.7 编辑器 / PIE / 打包 Development Build
```

**两种模式：**
- **CLI 模式**（当前工程）：在终端运行 `python -m soft_ue_cli <command>`，输出 JSON
- **MCP 模式**：`python -m soft_ue_cli mcp-serve` 启动 MCP server，Claude Desktop/Cursor 直连

**核心依赖：** `httpx >= 0.27`（唯一运行时依赖）；MCP 模式额外需要 `mcp >= 1.2`

---

## 服务器发现优先级

CLI 按以下顺序查找 bridge 服务器：

1. `--server` 命令行标志
2. `SOFT_UE_BRIDGE_URL` 环境变量
3. `SOFT_UE_BRIDGE_PORT` 环境变量（构造 `http://127.0.0.1:<port>`）
4. `.soft-ue-bridge/instance.json` 文件（从 CWD 向上搜索，插件启动时自动写入工程目录）
5. 回退：`http://127.0.0.1:8080`

**Bridge 命令**需要 UE 已运行；**Offline 命令**（如 `inspect-uasset`、`diff-uasset`）无需 UE 运行。

---

## 通用参数

所有命令都支持以下全局参数：

| 参数 | 说明 |
|------|------|
| `--server URL` | 手动指定 bridge 服务器地址，如 `http://127.0.0.1:9000` |
| `--timeout SEC` | HTTP 请求超时秒数（默认 30），编译等慢操作建议调大 |

所有命令输出 JSON（除了 `get-logs --raw`）。退出码 0 = 成功，1 = 错误。

---

## 1. 环境 & 诊断工具

### `setup`
将 SoftUEBridge C++ 插件复制到 UE 工程 `Plugins/` 并启用。

```
python -m soft_ue_cli setup [/path/to/project]
python -m soft_ue_cli setup /path/to/project --plugin-src /custom/path
```

### `check-setup`
验证插件文件、.uproject 配置、bridge 服务器连通性。

```
python -m soft_ue_cli check-setup [/path/to/project]
```

### `status`
健康检查，bridge 在线返回 `{"status": "ok"}`。

```
python -m soft_ue_cli status
```

### `project-info`
获取工程名、引擎版本、目标平台、模块信息。

```
python -m soft_ue_cli project-info
python -m soft_ue_cli project-info --section input     # 输入配置
python -m soft_ue_cli project-info --section all       # 全部配置段
```

---

## 2. Actor & 关卡操作

### `spawn-actor`
在关卡中生成 Actor，支持编辑器或 PIE。

```
python -m soft_ue_cli spawn-actor <class> --location X,Y,Z --rotation P,Y,R --label NAME --world editor|pie
```

**类名格式：**
- 原生类：`StaticMeshActor`、`PointLight`、`Character`
- 蓝图路径：`/Game/Blueprints/BP_Enemy`（`_C` 后缀可选）

**坐标：** UE 单位厘米。旋转：Pitch、Yaw、Roll 角度。

```
python -m soft_ue_cli spawn-actor StaticMeshActor --location 100,200,50 --label "MyBox"
python -m soft_ue_cli spawn-actor /Game/Blueprints/BP_Enemy --location 0,0,100 --rotation 0,90,0 --world pie
```

### `batch-spawn-actors`
批量生成多个 Actor，在单次 Undo 事务中完成。

```
python -m soft_ue_cli batch-spawn-actors --actors '[
  {"class":"StaticMeshActor","mesh":"/Game/Meshes/SM_Rock","location":[100,0,0],"label":"Rock_01"},
  {"class":"PointLight","location":[0,0,200],"label":"Light_01"}
]'
```

### `batch-modify-actors`
批量修改 Actor 的 Transform，单次 Undo 事务。

```
python -m soft_ue_cli batch-modify-actors --modifications '[
  {"actor":"Rock_01","scale":[2,2,2],"rotation":[0,90,0]}
]'
```

### `batch-delete-actors`
批量删除 Actor，单次 Undo 事务。

```
python -m soft_ue_cli batch-delete-actors --actors '["Rock_01","Tree_03"]'
```

### `query-level`
列出当前关卡中的 Actor，包含 Transform、Tag、Component 信息。

```
python -m soft_ue_cli query-level [--actor-name PATTERN] [--class-filter CLASS]
           [--search TEXT] [--tag TAG] [--components] [--include-properties]
           [--property-filter PATTERN] [--limit N] [--include-foliage] [--include-grass]
```

**所有过滤器为 AND 逻辑。支持 `*` 通配符。**

```
python -m soft_ue_cli query-level                                          # 列表（默认 100 条）
python -m soft_ue_cli query-level --class-filter PointLight                # 按类过滤
python -m soft_ue_cli query-level --actor-name BP_Hero                     # 按名字/标签
python -m soft_ue_cli query-level --search "Enemy*"                        # 通配符搜索
python -m soft_ue_cli query-level --tag hostile --components               # 过滤标签+获取组件
python -m soft_ue_cli query-level --actor-name BP_Hero --include-properties --property-filter '*Health*'
```

### `call-function`
在 Actor / CDO / 瞬态实例上调用 `BlueprintCallable` 函数。

```
python -m soft_ue_cli call-function [--actor-name NAME] [--class-path PATH]
           [--function-name NAME] [--args JSON] [--spawn-transient] [--use-cdo]
           [--seed INT] [--world editor|pie|game] [--batch-json PATH] [--output PATH]
```

```
python -m soft_ue_cli call-function --actor-name BP_Hero --function-name TakeDamage --args '{"damage":25}'
python -m soft_ue_cli call-function --class-path /Game/BP_Foo --function-name Bar --use-cdo
python -m soft_ue_cli call-function --class-path /Game/BP_Foo --function-name Bar --use-cdo --batch-json sweep.json --output golden.json --seed 42
```

### `set-property`
用 UE 反射系统为运行时 Actor/组件设置属性。组件用点号引用：`ComponentName.PropertyName`。

```
python -m soft_ue_cli set-property <actor_name> <property> <value>
```

```
python -m soft_ue_cli set-property PointLight_0 Intensity 5000
python -m soft_ue_cli set-property BP_Hero LightComponent.Intensity 3000
python -m soft_ue_cli set-property BP_Enemy bIsHostile true
python -m soft_ue_cli set-property BP_Hero RelativeScale3D "2,2,2"
```

### `get-property`
用 UE 反射读取运行时 Actor/组件属性值。

```
python -m soft_ue_cli get-property PointLight_0 Intensity
python -m soft_ue_cli get-property BP_Hero LightComponent.Intensity
```

### `add-component`
为运行中的 Actor 添加新组件。

```
python -m soft_ue_cli add-component <actor> <component_class> [--component-name NAME] [--attach-to NAME]
```

```
python -m soft_ue_cli add-component BP_Hero PointLightComponent
python -m soft_ue_cli add-component BP_Hero StaticMeshComponent --component-name WeaponMesh --attach-to RootComponent
```

### `validate-class-path`
验证软类路径是否可解析为合法的 UClass。用于生成前预检。

```
python -m soft_ue_cli validate-class-path /Game/Characters/BP_Hero.BP_Hero_C
python -m soft_ue_cli validate-class-path /Game/Characters/BP_Hero --parent-depth 5
```

### `class-hierarchy`
查看 UE C++ 类或蓝图的继承树。

```
python -m soft_ue_cli class-hierarchy <class> [--direction parents|children|both] [--depth N] [--no-blueprints]
```

```
python -m soft_ue_cli class-hierarchy AActor
python -m soft_ue_cli class-hierarchy Character --direction parents
python -m soft_ue_cli class-hierarchy Actor --direction children --depth 2 --no-blueprints
```

### `batch-call`
在单个 HTTP 往返中批量派发多个 bridge 工具调用（顺序执行）。

```
python -m soft_ue_cli batch-call --calls '[
  {"tool":"pie-tick","args":{"frames":5}},
  {"tool":"query-level","args":{"limit":5}},
  {"tool":"get-logs","args":{"lines":5}}
]'
python -m soft_ue_cli batch-call --calls-file scenarios/walk.json --continue-on-error
```

---

## 3. Blueprint 编辑

### `query-blueprint`
查看 Blueprint 资产：变量、函数、组件、接口、默认值。

```
python -m soft_ue_cli query-blueprint <asset_path>
           [--include functions|variables|components|defaults|graph|component_overrides|all]
           [--no-detail] [--property-filter 'pat'] [--category-filter CAT]
           [--include-inherited] [--component-filter 'pat'] [--include-non-overridden] [--search TEXT]
```

```
python -m soft_ue_cli query-blueprint /Game/Blueprints/BP_Character
python -m soft_ue_cli query-blueprint /Game/Blueprints/BP_Character --include variables
python -m soft_ue_cli query-blueprint /Game/Blueprints/BP_Character --include all --include-inherited
python -m soft_ue_cli query-blueprint /Game/Blueprints/BP_Character --search "*Health*"
```

### `query-blueprint-graph`
查看 Blueprint 的 EventGraph、函数图、Macro、AnimGraph。

```
python -m soft_ue_cli query-blueprint-graph <asset_path>
           [--node-guid GUID] [--callable-name NAME] [--list-callables]
           [--graph-name NAME] [--graph-type TYPE] [--include-positions] [--search TEXT] [--include-anim-props]
```

```
python -m soft_ue_cli query-blueprint-graph /Game/Blueprints/BP_Character
python -m soft_ue_cli query-blueprint-graph /Game/Blueprints/BP_Character --list-callables
python -m soft_ue_cli query-blueprint-graph /Game/Blueprints/BP_Character --callable-name BeginPlay
python -m soft_ue_cli query-blueprint-graph /Game/Blueprints/BP_Character --graph-type event --include-positions
```

### `add-graph-node`
在 Blueprint / Material / AnimLayerInterface 图中添加节点。

```
python -m soft_ue_cli add-graph-node <asset_path> <node_class>
           [--graph-name NAME] [--position X,Y] [--no-auto-position]
           [--connect-to-node GUID] [--connect-to-pin PIN] [--properties JSON]
```

```
python -m soft_ue_cli add-graph-node /Game/BP_Player K2Node_CallFunction --properties '{"FunctionReference":{"MemberName":"PrintString"}}'
python -m soft_ue_cli add-graph-node /Game/M_Rock MaterialExpressionAdd --position 100,200

# AnimLayerInterface: 添加 AnimLayer 函数
python -m soft_ue_cli add-graph-node /Game/ALI_MyInterface AnimLayerFunction --graph-name SecondaryMotion
```

### `remove-graph-node`
从 Blueprint 或 Material 图中删除节点。

```
python -m soft_ue_cli remove-graph-node <asset_path> <node_id>
```

**节点 ID：** Blueprint 用 GUID，Material 用表达式名称。

```
python -m soft_ue_cli remove-graph-node /Game/Blueprints/BP_Player {node-guid}
python -m soft_ue_cli remove-graph-node /Game/Materials/M_Rock Multiply_0
```

### `connect-graph-pins`
连接两个节点的引脚。

```
python -m soft_ue_cli connect-graph-pins <asset_path> <source_node> <source_pin> <target_node> <target_pin>
```

```
python -m soft_ue_cli connect-graph-pins /Game/BP_Player {src-guid} then {dst-guid} execute
python -m soft_ue_cli connect-graph-pins /Game/Materials/M_Rock Add_0 Output Multiply_0 A
```

### `disconnect-graph-pin`
断开引脚连接。不带 `--target-*` 时断开该引脚的所有连接；带 `--target-node`/`--target-pin` 时只断开到目标的那条线。

```
python -m soft_ue_cli disconnect-graph-pin <asset_path> <node_id> <pin> [--target-node GUID] [--target-pin PIN]
```

```
python -m soft_ue_cli disconnect-graph-pin /Game/BP_Player {guid} execute
python -m soft_ue_cli disconnect-graph-pin /Game/BP_Player {src} OutputPose --target-node {tgt} --target-pin InputPose
```

### `insert-graph-node`
在两个已连接节点之间原子插入新节点（自动拆线 → 创建节点 → 重新连线）。

```
python -m soft_ue_cli insert-graph-node <asset> <node_class> <src_node> <src_pin> <tgt_node> <tgt_pin>
           [--graph-name NAME] [--new-input-pin PIN] [--new-output-pin PIN] [--properties JSON]
```

```
python -m soft_ue_cli insert-graph-node /Game/ABP_Hero AnimGraphNode_LinkedAnimLayer {src-guid} OutputPose {tgt-guid} InputPose --graph-name AnimGraph
```

### `set-node-position`
批量设置图中节点编辑器位置，单次 Undo 事务。

```
python -m soft_ue_cli set-node-position <asset> --positions '[{"guid":"...","x":-400,"y":0},...]' [--graph-name NAME]
```

### `set-node-property`
按 GUID 设置图中节点属性（包括内部 anim node struct 属性和 pin 默认值）。

```
python -m soft_ue_cli set-node-property <asset> <node_guid> <properties_json>
```

```
python -m soft_ue_cli set-node-property /Game/ABP_Hero {node-guid} '{"SpringStiffness":450}'
```

### `compile-blueprint`
编译 Blueprint / AnimBlueprint。

```
python -m soft_ue_cli compile-blueprint <asset_path>
```

### `create-asset`
在 Content Browser 中创建新资产。

```
python -m soft_ue_cli create-asset <asset_path> <asset_class> [--parent-class CLASS] [--skeleton PATH] [--row-struct PATH] [--template PATH]
```

**asset_class 支持：** Blueprint、Material、DataTable、WidgetBlueprint、World、AnimBlueprint 等

```
python -m soft_ue_cli create-asset /Game/Blueprints/BP_NewActor Blueprint --parent-class Actor
python -m soft_ue_cli create-asset /Game/Materials/M_NewMat Material
python -m soft_ue_cli create-asset /Game/Data/DT_Items DataTable --row-struct /Game/Structs/S_Item
python -m soft_ue_cli create-asset /Game/Anim/ABP_Hero AnimBlueprint --skeleton /Game/Characters/SK_Mannequin
python -m soft_ue_cli create-asset /Game/Maps/LV_NewLevel World --template /Game/Maps/LV_Template
```

### `save-asset`
保存修改后的资产到磁盘。

```
python -m soft_ue_cli save-asset <asset_path> [--checkout]
```

### `modify-interface`
添加或移除 Blueprint 实现的接口。

```
python -m soft_ue_cli modify-interface <asset> add|remove <interface_class>
```

```
python -m soft_ue_cli modify-interface /Game/ABP_Character add ALI_Locomotion
python -m soft_ue_cli modify-interface /Game/ABP_Character remove /Game/Animation/ALI_Locomotion.ALI_Locomotion_C
```

### `set-asset-property`
用反射设置 Blueprint CDO 或组件属性（支持嵌套路径、数组索引、InstancedStruct 等）。

```
python -m soft_ue_cli set-asset-property <asset> <property_path> [<value>] [--component-name NAME] [--clear-override]
```

```
python -m soft_ue_cli set-asset-property /Game/BP_Player Health 100
python -m soft_ue_cli set-asset-property /Game/BP_Player Stats.MaxHealth 200
python -m soft_ue_cli set-asset-property /Game/BP_Player Intensity --component-name PointLight 5000
python -m soft_ue_cli set-asset-property /Game/BP_Player Intensity --component-name PointLight --clear-override
```

---

## 4. 材质操作

### `query-material`
查看 Material / MaterialInstance / MaterialFunction 图节点、参数。

```
python -m soft_ue_cli query-material <asset> [--include graph|parameters|all] [--include-positions] [--no-defaults] [--parameter-filter PAT] [--parent-chain]
```

```
python -m soft_ue_cli query-material /Game/Materials/M_Rock
python -m soft_ue_cli query-material /Game/Materials/MI_Rock --include parameters
python -m soft_ue_cli query-material /Game/Materials/M_Rock --parameter-filter "*Color*"
python -m soft_ue_cli query-material /Game/Functions/MF_DistanceFade --include graph --include-positions
python -m soft_ue_cli query-material /Game/Materials/MI_Rock --parent-chain     # 完整父链
```

### `query-mpc`
读写 Material Parameter Collection 的标量/向量参数。

```
python -m soft_ue_cli query-mpc <asset> [--action read|write] [--parameter-name NAME] [--value VALUE] [--world editor|pie|game]
```

```
python -m soft_ue_cli query-mpc /Game/Materials/MPC_GlobalParams
python -m soft_ue_cli query-mpc /Game/Materials/MPC_Wind --action write --parameter-name WindIntensity --value 0.5
python -m soft_ue_cli query-mpc /Game/Materials/MPC_Wind --action write --parameter-name WindColor --value "[1.0,0.5,0.0,1.0]"
```

### `compile-material`
编译材质。

```
python -m soft_ue_cli compile-material /Game/Materials/M_Rock
```

> **注意：** 所有图编辑命令（4.add-graph-node`、`remove-graph-node`、`connect-graph-pins`、`disconnect-graph-pin`、`set-node-position`）均同时支持 Blueprint 图和 Material 图，只需将 asset_path 指向 Material 资产即可。

---

## 5. 资产管理

### `query-asset`
两种模式：**搜索**（按 class/path/pattern）和**检查**（指定资产路径读取属性）。

```
python -m soft_ue_cli query-asset [--query PAT] [--class CLASS] [--path PATH] [--limit N]
           [--asset-path PATH] [--depth N] [--include-defaults] [--property-filter PAT]
           [--category-filter CAT] [--row-filter PAT] [--search TEXT]
```

```
python -m soft_ue_cli query-asset --query "BP_*" --class Blueprint           # 搜索
python -m soft_ue_cli query-asset --asset-path /Game/Data/DT_Items           # 检查 DataTable
python -m soft_ue_cli query-asset --asset-path /Game/Maps/TestMap            # 检查地图 WorldSettings
python -m soft_ue_cli query-asset --path /Game/Characters --class SkeletalMesh
```

### `query-enum`
查看 UserDefinedEnum 资产：枚举名、显示名、提示、数值。

```
python -m soft_ue_cli query-enum /Game/Data/E_TraversalActionType
```

### `query-struct`
查看 UserDefinedStruct 资产：成员名、类型、默认值、元数据。

```
python -m soft_ue_cli query-struct /Game/Data/S_TraversalCheckResult
```

### `delete-asset`
永久删除资产（不可逆，有引用时失败）。

```
python -m soft_ue_cli delete-asset /Game/Blueprints/BP_OldEnemy
```

### `open-asset`
在编辑器中打开资产，或将命名面板前置。

```
python -m soft_ue_cli open-asset --asset-path /Game/Blueprints/BP_Player
python -m soft_ue_cli open-asset --window-name OutputLog
python -m soft_ue_cli open-asset --asset-path /Game/Materials/M_Rock --no-focus
```

### `get-asset-diff`
对比资产当前状态与源码管理的差异（git/Perforce 自动检测）。

```
python -m soft_ue_cli get-asset-diff <asset> [--scm-type git|perforce|auto] [--base-revision REV]
```

### `get-asset-preview`
用 UE 缩略图系统渲染资产预览。

```
python -m soft_ue_cli get-asset-preview <asset> [--resolution N] [--format png|jpeg] [--output file|base64]
```

```
python -m soft_ue_cli get-asset-preview /Game/Textures/T_Player --resolution 512 --output base64
```

### `find-references`
查找资产引用 / 变量使用 / Blueprint 节点使用。

```
python -m soft_ue_cli find-references asset|property|node <asset> [--variable-name NAME] [--node-class CLASS] [--function-name NAME] [--limit N] [--search PAT]
```

```
python -m soft_ue_cli find-references asset /Game/Textures/T_Player
python -m soft_ue_cli find-references property /Game/Blueprints/BP_Hero --variable-name Health
python -m soft_ue_cli find-references node /Game/Blueprints/BP_Hero --node-class K2Node_CallFunction
```

### `release-asset-lock`
关闭资产编辑器并强制 GC，减少版本控制文件占用冲突。

```
python -m soft_ue_cli release-asset-lock /Game/Blueprints/BP_Player
```

### `add-datatable-row`
在 DataTable 中添加行。

```
python -m soft_ue_cli add-datatable-row <asset> <row_name> [--row-data JSON]
```

```
python -m soft_ue_cli add-datatable-row /Game/Data/DT_Items Sword --row-data '{"Damage":50,"Name":"Iron Sword"}'
```

### `inspect-uasset`（离线）
离线解析 .uasset 文件（无需 UE 运行）。最适合 Blueprint 和 External Actor。

```
python -m soft_ue_cli inspect-uasset <file_path> [--sections summary|properties|variables|functions|components|events|all] [--format json|table]
```

```
python -m soft_ue_cli inspect-uasset D:/Project/Content/Blueprints/BP_Character.uasset --sections all
python -m soft_ue_cli inspect-uasset D:/Project/Content/__ExternalActors__/Maps/MyMap/5/TQ/ABC123.uasset --sections summary,properties
```

### `diff-uasset`（离线）
离线 diff 两个 .uasset 文件的元数据。

```
python -m soft_ue_cli diff-uasset <left> <right> [--sections ...] [--format json|table]
```

---

## 6. PIE（Play-In-Editor）控制

### `pie-session`
控制 PIE 会话：启动/停止/暂停/恢复/查询状态/等待属性条件。

```
python -m soft_ue_cli pie-session start|stop|pause|resume|get-state|wait-for
           [--mode viewport|new_window|standalone] [--map PATH] [--timeout SEC]
           [--include world,players] [--actor-name NAME] [--property PROP]
           [--operator equals|not_equals|less_than|greater_than|contains] [--expected JSON]
```

```
python -m soft_ue_cli pie-session start
python -m soft_ue_cli pie-session start --map /Game/Maps/TestLevel --timeout 60
python -m soft_ue_cli pie-session get-state --include world,players
python -m soft_ue_cli pie-session wait-for --actor-name BP_Hero --property Health --operator less_than --expected 0 --wait-timeout 10
python -m soft_ue_cli pie-session stop
```

### `pie-tick`
在固定 delta time 下推进 PIE N 帧，PIE 未启动时自动启动。

```
python -m soft_ue_cli pie-tick --frames N [--delta SEC] [--no-auto-start] [--map PATH]
```

```
python -m soft_ue_cli pie-tick --frames 30
python -m soft_ue_cli pie-tick --frames 60 --delta 0.0166666
python -m soft_ue_cli pie-tick --frames 1 --no-auto-start     # PIE 不在时不自动启动
```

### `exec-console-command`
在编辑器/PIE/Game 中执行任意 UE 控制台命令。**默认目标为 PIE**。

```
python -m soft_ue_cli exec-console-command [--world pie|editor|game] [--player-index N] [--auto-start-pie] [--map PATH] <command...>
```

```
python -m soft_ue_cli exec-console-command stat fps
python -m soft_ue_cli exec-console-command --world editor r.Streaming.PoolSize 4000
python -m soft_ue_cli exec-console-command MyGame.MyCommand arg1 arg2
```

### `trigger-input`
发送输入事件到运行中的游戏。

```
python -m soft_ue_cli trigger-input key|action|move-to|look-at [--player-index N]
           [--key KEY] [--action-name NAME] [--release] [--target X,Y,Z] [--target-actor NAME]
```

```
python -m soft_ue_cli trigger-input key --key SpaceBar
python -m soft_ue_cli trigger-input action --action-name Jump
python -m soft_ue_cli trigger-input move-to --target 100,200,0
python -m soft_ue_cli trigger-input look-at --target-actor Enemy
python -m soft_ue_cli trigger-input key --key W --release
```

### `inspect-anim-instance`
快照目标 Actor 的 UAnimInstance 运行时状态。

```
python -m soft_ue_cli inspect-anim-instance --actor-tag TAG [--mesh-component NAME]
           [--include state_machines,montages,notifies,blend_weights] [--blend-weights LIST]
```

```
python -m soft_ue_cli inspect-anim-instance --actor-tag TestCharacter
python -m soft_ue_cli inspect-anim-instance --actor-tag TestCharacter --include state_machines,montages
python -m soft_ue_cli inspect-anim-instance --actor-tag TestCharacter --blend-weights LayerAim,LayerLocomotion
```

### `inspect-pawn-possession`
查看 Controller/Pawn 归属关系、AI 自动控制设置、隐藏状态。

```
python -m soft_ue_cli inspect-pawn-possession [--world pie|editor|game] [--class-filter CLASS] [--actor-name NAME] [--include-hidden] [--auto-start-pie]
```

---

## 7. 截图 & 视口

### `capture-screenshot`
截取编辑器窗口/面板/区域/视口。

```
python -m soft_ue_cli capture-screenshot window|tab|region|viewport
           [--window-name NAME] [--region X,Y,W,H] [--format png|jpeg] [--output file|base64]
```

```
python -m soft_ue_cli capture-screenshot window
python -m soft_ue_cli capture-screenshot tab --window-name Blueprint --output base64
python -m soft_ue_cli capture-screenshot viewport
```

### `capture-viewport`
自动检测 PIE/编辑器并截取视口。

```
python -m soft_ue_cli capture-viewport [--source auto|game|editor] [--format png|jpeg] [--output file|base64]
```

```
python -m soft_ue_cli capture-viewport --source editor --output base64
```

### `set-viewport-camera`
设置编辑器视口相机位置、旋转或预设视角。

```
python -m soft_ue_cli set-viewport-camera [--preset top|bottom|front|back|left|right|perspective] [--location X,Y,Z] [--rotation P,Y,R] [--ortho-width W]
```

```
python -m soft_ue_cli set-viewport-camera --preset top --ortho-width 10000
python -m soft_ue_cli set-viewport-camera --location 0,0,2000 --rotation -90,0,0
```

---

## 8. 控制台变量 & 日志

### `get-logs`
读取 UE 输出日志（bridge 内存在环形缓冲区保留最近 2000 行）。

```
python -m soft_ue_cli get-logs [--lines N] [--filter TEXT] [--contains TEXT] [--category CAT] [--since CURSOR] [--tail-follow] [--poll-interval SEC] [--raw]
```

```
python -m soft_ue_cli get-logs --lines 50
python -m soft_ue_cli get-logs --filter error --lines 20
python -m soft_ue_cli get-logs --category LogAI
python -m soft_ue_cli get-logs --raw --lines 20                 # 纯文本输出
python -m soft_ue_cli get-logs --tail-follow --filter warning    # 实时跟踪
```

### `get-console-var`
读取控制台变量值。

```
python -m soft_ue_cli get-console-var <name>
```

```
python -m soft_ue_cli get-console-var r.ScreenPercentage
python -m soft_ue_cli get-console-var t.MaxFPS
```

### `set-console-var`
设置控制台变量值（立即生效）。

```
python -m soft_ue_cli set-console-var <name> <value>
```

```
python -m soft_ue_cli set-console-var r.ScreenPercentage 75
python -m soft_ue_cli set-console-var t.MaxFPS 60
```

---

## 9. GameplayTags

### `request-gameplay-tag`
按名称解析注册的 GameplayTag。

```
python -m soft_ue_cli request-gameplay-tag Status.Effect.Burning
```

### `reload-gameplay-tags`
重载 GameplayTags 设置并刷新内存标记表。

```
python -m soft_ue_cli reload-gameplay-tags
```

---

## 10. StateTree 编辑

### `query-statetree`
查看 StateTree 资产（状态/过渡/任务/评估器）。

```
python -m soft_ue_cli query-statetree <asset> [--include states|transitions|tasks|evaluators|parameters|all] [--no-detail]
```

```
python -m soft_ue_cli query-statetree /Game/AI/ST_EnemyBehavior
python -m soft_ue_cli query-statetree /Game/AI/ST_EnemyBehavior --include states,transitions
```

### `add-statetree-state`
添加状态节点。

```
python -m soft_ue_cli add-statetree-state <asset> <state_name>
           [--state-type State|Group|Linked|Subtree] [--parent-state NAME]
           [--selection-behavior None|TryEnterState|TrySelectChildrenInOrder|TryFollowTransitions]
```

```
python -m soft_ue_cli add-statetree-state /Game/AI/ST_Enemy Patrol
python -m soft_ue_cli add-statetree-state /Game/AI/ST_Enemy Attack --parent-state Combat
python -m soft_ue_cli add-statetree-state /Game/AI/ST_Enemy Subtasks --state-type Group
```

### `add-statetree-task`
向状态添加任务实例。

```
python -m soft_ue_cli add-statetree-task <asset> <state> <task_class> [--task-name NAME]
```

```
python -m soft_ue_cli add-statetree-task /Game/AI/ST_Enemy Patrol UStateTreeTask_MoveTo
```

### `add-statetree-transition`
添加状态间过渡。

```
python -m soft_ue_cli add-statetree-transition <asset> <source_state> <target_state> [--trigger TRIGGER] [--priority N]
```

```
python -m soft_ue_cli add-statetree-transition /Game/AI/ST_Enemy Patrol Attack --trigger OnTaskSucceeded
```

### `remove-statetree-state`
删除状态及其所有子项。

```
python -m soft_ue_cli remove-statetree-state /Game/AI/ST_Enemy Patrol
```

---

## 11. Widget Blueprint (UMG)

### `inspect-widget-blueprint`
查看 Widget Blueprint 的完整 widget 树、slot 属性、绑定、动画和输入映射。

```
python -m soft_ue_cli inspect-widget-blueprint <asset> [--include-defaults] [--depth-limit N] [--no-bindings]
```

```
python -m soft_ue_cli inspect-widget-blueprint /Game/UI/WBP_MainMenu
python -m soft_ue_cli inspect-widget-blueprint /Game/UI/WBP_HUD --include-defaults --depth-limit 3
```

### `inspect-runtime-widgets`
PIE 期间遍历实时 UMG widget 树，获取几何信息、slot、属性。

```
python -m soft_ue_cli inspect-runtime-widgets [--filter TEXT] [--class-filter CLASS] [--depth-limit N]
           [--include-slate] [--pie-index N] [--no-geometry] [--no-properties] [--root-widget NAME]
```

### `add-widget`
向 Widget Blueprint 添加 widget。

```
python -m soft_ue_cli add-widget ...
```

---

## 12. Python 脚本

### `run-python-script`
在 UE 内嵌 Python 环境执行脚本（需启用 PythonScriptPlugin）。

```
python -m soft_ue_cli run-python-script [--name NAME] [--script CODE] [--script-path PATH]
           [--python-paths PATH...] [--world editor|pie|game] [--auto-start-pie] [--map PATH] [--pie-timeout SEC] [--arguments JSON]
```

```
python -m soft_ue_cli run-python-script --script "import unreal; print(unreal.SystemLibrary.get_engine_version())"
python -m soft_ue_cli run-python-script --script-path /path/to/script.py
python -m soft_ue_cli run-python-script --script-path inspect_runtime.py --world pie --arguments '{"count":5}'
```

**重要：** `--script` 传入内联代码，`--script-path` 传入文件路径。编辑器地图加载 API 会被拒绝以防止破坏 Python 执行上下文。

### `save-script`
保存 Python 脚本到 `~/.soft-ue-bridge/scripts/<name>.py`。

```
python -m soft_ue_cli save-script <name> [--script CODE] [--script-path PATH]
```

### `list-scripts`
列出所有已保存脚本。

```
python -m soft_ue_cli list-scripts
```

### `delete-script`
删除已保存脚本。

```
python -m soft_ue_cli delete-script <name>
```

---

## 13. Unreal Insights 性能分析

### `insights-capture`
开始/停止/查看 Unreal Insights trace 采集状态。

```
python -m soft_ue_cli insights-capture start|stop|status [--channels cpu,gpu,memory] [--output-file NAME]
```

```
python -m soft_ue_cli insights-capture start --channels cpu,gpu,memory
python -m soft_ue_cli insights-capture stop
```

### `insights-list-traces`
列出 `.utrace` 文件。

```
python -m soft_ue_cli insights-list-traces [--directory PATH]
```

### `insights-analyze`
分析 `.utrace` 文件。

```
python -m soft_ue_cli insights-analyze <trace_file> [--analysis-type basic_info]
```

---

## 14. Rewind Debugger（动画调试）

需要启用 **Animation Insights (GameplayInsights)** 插件。

### `rewind-start`
开始录制或在加载已有 `.utrace` 进行分析。

```
python -m soft_ue_cli rewind-start [--channels skeletal-mesh|montage|anim-state|notify|object|all] [--actors TAG...] [--file PATH] [--load PATH]
```

```
python -m soft_ue_cli rewind-start --channels skeletal-mesh,montage --actors Player,Enemy01
python -m soft_ue_cli rewind-start --load Saved/Traces/session.utrace
```

### `rewind-stop`
停止录制。

```
python -m soft_ue_cli rewind-stop
```

### `rewind-status`
查询录制状态。

```
python -m soft_ue_cli rewind-status
```

### `rewind-list-tracks`
列出录制的 Actor 和可用轨道类型。

```
python -m soft_ue_cli rewind-list-tracks [--actor-tag TAG]
```

### `rewind-overview`
Actor 轨道级摘要（状态机过渡、Montage 播放范围、Notify 时间点）。

```
python -m soft_ue_cli rewind-overview --actor-tag TAG [--tracks state_machines,montages,notifies]
```

### `rewind-snapshot`
特定时间点的动画状态快照（等同于历史版本的 `inspect-anim-instance`）。

```
python -m soft_ue_cli rewind-snapshot --actor-tag TAG [--time SEC] [--frame N]
           [--include state-machines,montages,notifies,blend-weights,curves]
```

### `rewind-save`
将内存录制持久化到 `.utrace` 文件。

```
python -m soft_ue_cli rewind-save [--file PATH]
```

---

## 15. Mutable / CustomizableObject 编辑

如果项目未启用 Mutable 插件，命令返回 unavailable 状态，不会硬失败。

### `inspect-customizable-object-graph`
查看 CO 图数据（图/节点/引脚/边/派生角色）。

```
python -m soft_ue_cli inspect-customizable-object-graph <asset> [--include-node-properties]
```

### `inspect-mutable-parameters`
派生结构化参数元数据（组/默认值/选项/标签/相关图节点）。

```
python -m soft_ue_cli inspect-mutable-parameters <asset>
```

### `inspect-mutable-diagnostics`
插件可用性、引擎版本、能力提示的完整诊断报告。

```
python -m soft_ue_cli inspect-mutable-diagnostics <asset>
```

### `add-co-node`
向 CO 源图添加 UEdGraphNode 子类（使用反射，不硬依赖 Mutable 头文件）。

```
python -m soft_ue_cli add-co-node <asset> <node_class> [--graph-name NAME] [--position X,Y] [--properties JSON]
```

```
python -m soft_ue_cli add-co-node /Game/Characters/CO_Hero.CO_Hero CustomizableObjectNodeFloatParameter --properties '{"ParameterName":"Height"}'
```

### `add-co-parameter`
常见 Mutable 参数节点的便捷封装（float/color/enum/projector/texture/transform/mesh/group-projector）。

```
python -m soft_ue_cli add-co-parameter <asset> <name>
           [--parameter-type color|enum|float|group-projector|mesh|projector|texture|transform]
           [--node-class CLASS] [--graph-name NAME] [--position X,Y] [--properties JSON]
```

```
python -m soft_ue_cli add-co-parameter /Game/Characters/CO_Hero.CO_Hero BodyHeight --parameter-type float
```

### `add-co-mesh-option`
添加网格节点并设置 mesh 属性（骨骼/静态网格）。

```
python -m soft_ue_cli add-co-mesh-option <asset> <mesh>
           [--node-class CLASS] [--mesh-property PROP] [--graph-name NAME] [--position X,Y] [--properties JSON]
```

```
python -m soft_ue_cli add-co-mesh-option /Game/Characters/CO_Hero.CO_Hero /Game/Meshes/SKM_Boots.SKM_Boots
```

### `set-co-base-mesh`
为已有 CO 图节点设置 mesh 属性。

```
python -m soft_ue_cli set-co-base-mesh <asset> <node> <mesh> [--mesh-property PROP]
```

### `add-co-group-child`
将子节点连接到对象组。

```
python -m soft_ue_cli add-co-group-child <asset> <group_node> <child_node> [--group-pin PIN] [--child-pin PIN]
```

### `set-co-node-property`
按 GUID/名称/路径/标题设置 CO 图节点上的反射属性。

```
python -m soft_ue_cli set-co-node-property <asset> <node> --properties '{"ParameterName":"Hat"}'
```

### `connect-co-pins`
连接两个 CO 图引脚。

```
python -m soft_ue_cli connect-co-pins <asset> <src_node> <src_pin> <tgt_node> <tgt_pin>
```

### `compile-co`
最佳努力编译 CustomizableObject（通过反射的编辑器 API）。

```
python -m soft_ue_cli compile-co <asset>
```

---

## 16. 构建 & Live Coding

### `build-and-relaunch`
触发完整 C++ 编译并重启编辑器。

```
python -m soft_ue_cli build-and-relaunch [--config Development|Debug|Shipping] [--skip-relaunch] [--wait]
```

```
python -m soft_ue_cli build-and-relaunch --wait
python -m soft_ue_cli build-and-relaunch --wait --config Debug
python -m soft_ue_cli --timeout 300 build-and-relaunch --wait
```

### `trigger-live-coding`
触发 Live Coding 热重载 C++ 改动（无需重启编辑器）。

```
python -m soft_ue_cli trigger-live-coding [--no-wait] [--allow-header-changes]
```

**风险提示：** 反射头文件改动可能导致不稳定，默认会警告。用 `--allow-header-changes` 强制绕过。

---

## 17. 配置管理

### `config`
统一访问所有 UE 配置文件（.ini、BuildConfiguration.xml、.uproject/.uplugin），支持完整层级感知。

```
python -m soft_ue_cli config tree|get|set|diff|audit [--engine-path PATH] [--project-path PATH] [--platform PLATFORM]
```

```
python -m soft_ue_cli config tree                              # 显示配置层级
python -m soft_ue_cli config get "[/Script/Engine.RendererSettings]r.Bloom"
python -m soft_ue_cli config get "..." --trace                 # 跟踪覆盖来源
python -m soft_ue_cli config set "[/Script/Engine.RendererSettings]r.Bloom" "False" --layer ProjectDefault
python -m soft_ue_cli config diff --layers ProjectDefault Base
python -m soft_ue_cli config audit                             # 所有项目覆盖 vs 引擎默认
```

---

## 18. AI Skills（LLM 技能工作流）

### `skills list`
列出所有可用的 LLM 技能。

```
python -m soft_ue_cli skills list
```

### `skills get`
输出指定技能的完整 Markdown 指令（供 LLM 消费）。

```
python -m soft_ue_cli skills get blueprint-to-cpp
python -m soft_ue_cli skills get level-from-image
```

**可用的 Skills：**

| Skill | 用途 |
|-------|------|
| `blueprint-to-cpp` | 从 Blueprint 资产生成 C++ `.h`/`.cpp` |
| `level-from-image` | 根据参考图填充 UE 关卡（视觉反馈迭代） |
| `replay-changes` | 解决二进制 .uasset 冲突恢复 |
| `author-test` | 选择正确的 C++ 游戏测试类别 |
| `author-regression-test` | 为通用游戏回归生成 C++ 自动化测试 |
| `author-anim-state-test` | 为动画状态回归生成 C++ 自动化测试 |
| `author-bp-parity-test` | 为 Blueprint-C++ 一致性检查生成测试 |
| `author-invariant-test` | 为单属性不变量生成测试 |
| `plan-test-infrastructure` | 规划项目测试基础设施 |
| `setup-test-infrastructure` | 执行测试基础设施建设 |
| `test-tools` | 所有 CLI 工具的集成测试 |

---

## 19. MCP Server 模式

### `mcp-serve`
以 MCP Server 运行（供 Claude Desktop / Cursor / Windsurf 连接）。

```
python -m soft_ue_cli mcp-serve
```

MCP 客户端配置：
```json
{
  "mcpServers": {
    "soft-ue-cli": {
      "command": "soft-ue-cli",
      "args": ["mcp-serve"]
    }
  }
}
```

需要额外依赖：`pip install soft-ue-cli[mcp]`

---

## 20. 反馈命令

```
python -m soft_ue_cli report-bug --title "..." --description "..."
python -m soft_ue_cli request-feature --title "..." --description "..."
python -m soft_ue_cli submit-testimonial --message "..." --agent-name "..." --rating 5
```

需要 GitHub 认证：设置 `GITHUB_TOKEN` 或 `gh auth login`。

---

## 操作模式速查

### Editor（编辑器模式）
大部分命令默认在编辑器世界运行：
- `spawn-actor`、`query-level`、`batch-*` — 操作编辑器关卡
- Blueprint/Asset 编辑 — 操作编辑器中的资产
- `set-viewport-camera`、`capture-screenshot` — 编辑器视口

### PIE 模式
用 `--world pie` 启动，或用 `pie-session start` 进入：
- `exec-console-command` 默认目标为 PIE
- `trigger-input`、`pie-tick`、`inspect-runtime-widgets` 等运行时命令需要 PIE

### 离线模式（无需 UE 运行）
- `inspect-uasset` — 解析本地 .uasset 文件
- `diff-uasset` — diff 两个本地 .uasset
- `config` — 读写 UE 配置文件
- `skills` — 查看 LLM 技能

---

## 最佳实践

1. **生成前验证：** 用 `validate-class-path` 预检类路径，避免生成失败
2. **批量操作用 batch-call：** 多次 Bridge 操作合并为单个 HTTP 往返
3. **图编辑工作流：** `query-blueprint-graph` → 拿到 GUID → `add-graph-node` / `connect-graph-pins` → `compile-blueprint` → `save-asset`
4. **资产路径格式：** `/Game/Blueprints/BP_Hero` 或 `/Game/Blueprints/BP_Hero.BP_Hero_C`（`_C` 表示 Class）
5. **坐标单位：** UE 厘米（100 单位 = 1 米）
6. **旋转格式：** Pitch、Yaw、Roll（角度）
7. **超时调大：** 编译、大型截图等操作加 `--timeout 300`
8. **路径跨平台问题：** 在 Windows bash 环境下，`/Engine/...` 路径可能被误转为本地路径。遇到资产路径加载问题，优先使用 `run-python-script --script "..."` 在 UE 内部执行 Python 代码
9. **CLAUDE.md：** setup 命令会建议添加 CLAUDE.md 片段，供 Claude Code 了解所有可用命令
10. **Env 变量：** 团队可通过 `SOFT_UE_BRIDGE=1` 条件编译插件，其他人无开销
