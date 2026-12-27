# Cinderlight 设计草案 / Design Notes

## 1. 一句话定位

**Cinderlight** 是本次从零编写的原创单机网格塔防工程：在 16×9 网格的三张地图上，玩家用 5 类可升至 3 级的防御塔、1 个主动技能与 3 档难度，抵御 12 波敌人（终波含精英 Boss Colossus），同时工程提供 10 Hz 确定性引擎、逐 tick 状态/操作/事件记录、逐帧 10 fps 无损录像、可人工游玩的前端与完整重放校验器。它是一套用于 AI 训练/评测的"独立中型项目"工程和游玩轨迹材料，不是商业发行版本。

## 2. 规模（可核对）

| 维度 | 内容 |
|---|---|
| 地图 | 3 张：`ashgate`（Ashgate Pass，路径 26 格）、`causeway`（Drowned Causeway，30 格）、`longnight`（The Long Night，42 格） |
| 波次 | 每张地图 12 波；终波为 Colossus + 混合敌人；三张地图的波次组成和每波数量不同 |
| 防御塔 | 5 类 × 3 级：Arc Coil、Frost Spire、Mortar、Rail Lance、Cinder Vent |
| 敌人 | 7 类：Crawler、Runner、Brute、Wisp（空中）、Splitter、Shard（分裂产物）、Colossus（Boss，50% 血量后狂暴） |
| 难度 | normal / hard / nightmare，分别改变敌人 HP、速度、起始金币与生命 |
| 玩家输入 | 建造、升级、出售、主动技能 Cinderfall、提前开下一波（next） |
| 版本 | `v0.1.0`（两个规则缺陷的基线）与 `v0.2.0`（修复 + 校验/测试/前端） |
| 代码规模 | 核心引擎/机器人/渲染/录制 1,688 行（5 文件）；脚本 1,433 行（6 文件）；测试 706 行（2 文件）；合计 4,051 行（`evidence/inventory.json`） |
| 单局时长 | hard 档自动玩家约 150–220 s；10 Hz tick，约 1,500–2,200 tick；10 fps 逐帧录像 |
| 人工前端 | `scripts/play.py`（Tkinter）：地图/难度/种子菜单、鼠标建造、升级/出售、技能、提前开波、暂停/重开 |

地图路径数据在 `src/cinderlight/sim.py` 的 `MAP_PATHS`；每条路径都在测试中检查连续性、唯一性与边界。

## 3. 核心规则

### 3.1 流程与时间

- 固定时间步 `tick_rate_hz = 10`（每 tick 0.1 s）。`frame_every_n_ticks = 1`，即每个 tick 恰好对应一帧画面、10 fps。
- tick 0 是国内初始状态：`wave=0`、`phase="prep"`、没有敌人和塔。
- `step(state, inputs, rules)` 是唯一的状态转移。`inputs` 为 `{"commands": [...]}`；tick t 的命令按顺序应用于生成 `state[t]`，机器人只看 `state[t-1]` 决定命令。
- 阶段：`prep`（备战倒计时）→ `wave`（出怪/移动/塔攻击/结算）→ 下一波或 `victory` / `defeat`。
- 首轮备战 30 tick（3 s）；每波清空后 30 tick。`next` 命令在 prep 阶段立即开波，并按 `prep_remaining_ticks // 4` 给提前开波奖励。
- 自动玩家每轮备战第一 tick 就发 `next`，因此交付轨迹的备战期基本被跳过；这是规则允许的选择，不是隐藏加速。

### 3.2 经济、奖励与结算

| 项目 | 规则 |
|---|---|
| 起始资源 | normal: 240 金 / 20 命；hard: 200 / 12；nightmare: 160 / 8 |
| 击杀金币 | 按敌人类型（见 3.4） |
| 清波奖励 | `30 + 6 × wave` 金币 |
| 提前开波奖励 | `prep_remaining_ticks // 4` 金币 |
| 出售 | 返还累计投入的 60%，向下取整 |
| 波次成长 | 每波敌人 HP +4.5%、速度 +1.2%（线性叠加），再乘难度/地图倍率 |
| 距离抖动 | HP ±8%、速度 ±4%，由状态内的 SplitMix64 PRNG 按 seed 生成 |
| 塔上限 | 40 |
| 失败 | 生命降到 0；`defeat` |
| 胜利 | 清空第 12 波且生命 > 0；`victory` |

金币/生命/得分/击杀/波次/阶段全部在每 tick 的 `state` 中，可在 `states.jsonl` 与 HUD 中直接对照。

### 3.3 防御塔

| 塔 | 建造 / 升级 | 伤害（L1/L2/L3） | 间隔 tick | 射程（格） | 目标 | 特性 |
|---|---|---|---|---|---|---|
| Arc Coil | 55 / 50, 85 | 7 / 12 / 19 | 5 / 4 / 3 | 2.6 / 2.9 / 3.2 | 地面+空中 | 单体、便宜、射速快 |
| Frost Spire | 75 / 65, 105 | 3 / 5 / 8 | 8 / 7 / 6 | 2.2 / 2.4 / 2.6 | 地面+空中 | 减速 25%/35%/45%，持续 15 tick |
| Mortar | 105 / 95, 155 | 28 / 46 / 74 | 16 / 15 / 14 | 4.2 / 4.5 / 4.8 | 仅地面 | 溅射半径 1.1/1.25/1.4 格 |
| Rail Lance | 130 / 120, 195 | 45 / 78 / 130 | 20 / 18 / 16 | 5.0 / 5.4 / 5.8 | 地面+空中 | 无视护甲 |
| Cinder Vent | 85 / 75, 125 | 2 / 3 / 5（每 tick） | 1 / 1 / 1 | 1.9 / 2.1 / 2.3 | 仅地面 | 范围持续伤害 |

- 普通伤害对护甲做 `max(1, 伤害 - 护甲)`；Rail Lance 与 Cinderfall 技能为真伤/无视护甲。
- 选目标：射程内沿路径进度最大的敌人；进度相同取较低 id。
- 减速：v0.2.0 取"当前值与本次施加值中的较大者"（不叠加），重复命中只刷新持续时间；Boss 有 50% 减速抗性。v0.1.0 的 `slow_stacks_additive=true` 是 BUG-001。
- 溅射：对爆炸中心半径内的地面敌人分别结算护甲。v0.2.0 按护甲减免；v0.1.0 的 `splash_ignores_armor=true` 是 BUG-002。
- 主动技能 **Cinderfall**：130 点真伤，半径 1.6 格，冷却 200 tick（20 s），目标为任意格子（不要求有塔）。

### 3.4 敌人

| 敌人 | HP | 速度（格/s） | 护甲 | 漏怪伤害 | 金币 | 分数 | 特性 |
|---|---:|---:|---:|---:|---:|---:|---|
| Crawler | 32 | 1.45 | 0 | 1 | 3 | 1 | 基础 |
| Runner | 22 | 2.35 | 0 | 1 | 3 | 1 | 快速 |
| Brute | 145 | 0.95 | 3 | 2 | 8 | 3 | 重甲 |
| Wisp | 42 | 1.70 | 0 | 1 | 5 | 2 | 空中；Mortar/Cinder Vent 不能打 |
| Splitter | 78 | 1.15 | 1 | 1 | 6 | 2 | 死亡分裂 2 个 Shard |
| Shard | 18 | 2.00 | 0 | 1 | 2 | 1 | 分裂产物 |
| Colossus | 1100 | 0.52 | 4 | 10 | 80 | 20 | Boss；HP ≤ 50% 后移速 ×1.3；减速抗性 50% |

所有数值先乘难度倍率、地图倍率、波次成长和 seed 抖动。空中/地面与护甲字段都在规则快照里。

### 3.5 地图与波次

- 三张地图只由路径、HP/速度倍率和波次组成决定；`ashgate` 为经典 S 弯，`causeway` 为多次回折，`longnight` 为长蛇形。可建造格 = 网格内非路径格（无额外阻挡），机器人按路径采样点的"边际覆盖"选塔位。
- 波次以 `(type, count, interval_ticks, delay_ticks)` 组展开为 `{"tick", "type"}` 列表。终波三图分别为：ashgate: Colossus + 6 Crawler + 4 Wisp；causeway: Colossus + 8 Crawler + 5 Wisp；longnight: Colossus + 10 Crawler + 6 Wisp + 2 Brute。完整数据在 `sim.py` 与每个 manifest 的 `game.rules` 中。

## 4. 确定性、状态与文件

- `state` 仅包含纯 JSON 数据：`tick, map_id, difficulty, seed, rng_state, phase, wave, wave_tick, prep_remaining_ticks, spawn_index, gold, lives, score, kills, towers[], enemies[], next_tower_id, next_enemy_id, strike_ready_tick, finished, end_reason`。
- 墙钟、模块级随机、文件系统、屏幕状态都不进入 `state`。PRNG 是 SplitMix64，状态存于 `rng_state`。
- 状态哈希为 canonical JSON 的 SHA-256（键排序、紧凑分隔符、UTF-8）。
- 轨迹文件：`inputs.jsonl`、`states.jsonl`、`events.jsonl`、`frames.jsonl`、`trajectory.csv`、`manifest.json`、`video.mp4`、`keyframes/`。字段、对齐契约与示例见 `docs/DELIVERY.md`。
- 录像：每 tick 一帧 1024×576 RGB，直接用 `libx264rgb` 无损编码（`-qp 0 -pix_fmt rgb24`）为 10 fps MP4；每 50 tick（5 s）及终局额外保存 PNG 关键帧。帧画面上的 HUD 与底栏 `CMD` 行直接取自该 tick 的 `state` 和 `inputs`。

## 5. 工程结构与模块

| 文件 | 责任 |
|---|---|
| `src/cinderlight/sim.py` | 规则快照（`_make_rules`, `RULESETS`, `LEGACY_RULES`）、地图/路径几何、`initial_state`、唯一 `step`、命令应用、命中/减速/分裂/狂暴/胜负，`state_hash`、`commands_text` |
| `src/cinderlight/bots.py` | 确定性自动玩家 `CinderBot/1`（`greedy-cover`）：边际覆盖选位、按波次需求建造、最便宜升级、Cinderfall、提前开波 |
| `src/cinderlight/render.py` | 纯函数 `render_frame(state, inputs, meta, rules)`；Pillow 矢量图形 + 内置 Aileron 字体；HUD/侧栏/底栏 |
| `src/cinderlight/recorder.py` | 轨迹写入器：逐 tick 行、事件、帧哈希、无损视频管道、关键帧、manifest 与文件哈希 |
| `scripts/record_run.py` | 命令行录制：10 Hz 实时（默认）或 `--fast`；`--test-max-waves` 仅用于测试 |
| `scripts/verify_trajectory.py` | 单条轨迹校验：文件/状态/事件/帧/视频/CSV/结果/审计/git |
| `scripts/verify_all.py` | 批量校验并写 `evidence/verification.json` 与逐条报告 |
| `scripts/summarize.py` | 由 manifest 与校验报告生成 `evidence/summary.json` 和表格 |
| `scripts/scan_seeds.py` | 不渲染的种子扫描：结果与两个缺陷审计计数 |
| `scripts/play.py` | Tkinter 人工前端；复用同一 `step`/`render_frame` |
| `tests/test_engine.py` | 规则、命令、伤害/减速/分裂/狂暴、波次、胜负、确定性 |
| `tests/test_pipeline.py` | 真实录制—校验闭环、机器人命令重建、篡改拒绝、遗留规则录制 |

## 6. 自动玩家（CinderBot/1）

- 不是搜索或强化学习：没有前瞻模拟，也不调用渲染器；只基于当前 `state` 和规则做出确定性决定。
- 建造：按波次需求（`arc: 3 + wave//3`、`frost: 1 + wave//5`、`mortar: wave//3`、`rail: wave//6`、`vent: wave//5`）先补足数量；在可建造格中按"对尚未覆盖路径采样点的边际覆盖"选塔位（采样步长 0.25 格），同分按固定顺序打破平局。
- 升级：满足当前波次构成后，按"最便宜升级"逐座升级（最多 3 级）。
- Cinderfall：Boss 出现时优先砸 Boss；否则在冷却就绪且单格半径内至少 6 个敌人时选最密集格。城镇/备战阶段无敌人时不放。
- 提前开波：`prep` 阶段总在命令列表最后附加 `next`。
- 单 tick 最多发出 4 个建造/升级动作，外加 1 次技能和 1 次 `next`。
- 该策略不是人类玩家：它不会做长期规划、不会卖塔、不会为不同 seed 调整长期策略；交付对局只证明这套规则在该策略下可复现并可通关，不证明"人类难度体感"或"最优解"。

## 7. 版本与缺陷模型

- `v0.1.0` 规则快照：`bugs.slow_stacks_additive=true`、`bugs.splash_ignores_armor=true`。这是本次自测发现的实现缺陷基线，不是外部报告或真实玩家反馈。
- `v0.2.0` 规则快照：两个标志置 false；同一引擎按标志执行非叠加减速和护甲减免。Boss 狂暴、分裂、护甲、射程等其他规则不变。
- 每个 manifest 嵌入其录制时的完整规则快照与 `rules_hash`；`verify_trajectory.py` 用快照自身重放并审计，不依赖当前默认规则。v0.1.0 轨迹中的"叠加减速"和"无视护甲溅射"事件在审计中计为预期缺陷证据，不计为校验失败；v0.2.0 轨迹出现同类事件即失败。
- 没有伪造版本历史、玩家评分、第三方委托或商业资历；`v0.1.0`、`v0.2.0` 是本单实际提交的 Git 标签。

## 8. 验证与边界

已验证：33 个自动测试；4 条轨迹的全量重放、逐帧重渲染、视频逐帧解码与 CSV 对齐；真实 10 Hz 实时录制（`wall_duration_ms` 与名义时长一致）；人工前端可启动并通过 Tk 自检。详见 `evidence/` 与 `README.md`。

边界：

- 数据来自确定性自动玩家，不是真人玩家，也不是真人试玩评分；没有录音/配乐/配音；没有真人多局统计。
- 没有联网、排行榜、账号、内购、存档或云服务；没有移动端/原生移植；没有多语言。
- 帧像素与视频解码哈希在 Python 3.14.0 + Pillow 12.1.1 + FFmpeg 8.0.1 + Windows 11 下记录；换渲染环境时先用 `--no-render --no-video` 检查状态/输入/事件/CSV/文件哈希。
- 没有对"是否为最优策略"、人类主观难度、极端长局/故障注入或跨平台做声称；这些不在本单范围。
- 运行时只依赖 Python 标准库 + Pillow（游戏/录制）；人工前端另需 Tkinter（随 CPython）；录像/视频校验另需 ffmpeg。无第三方游戏资产。
