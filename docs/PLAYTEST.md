# 内部试玩评审（PLAYTEST）

**性质声明**：本评审是交付方对**本包自动玩家对局**的内部技术评审——逐 tick 对照 `inputs/states/events/frames/trajectory.csv`、重渲染每帧、解码无损视频并运行规则审计。它不是第三方真人玩家评价，也不冒充真人试玩；"玩家评价/主观评分"若需要，应在另单以真人前端采集（本包不含真人数据）。本文件覆盖"问题与 Bug 复现 + 版本/场景定位 + 修复复验 + 平衡/覆盖观察"。

环境：Windows 11（10.0.26300 SP0），Python 3.14.0，Pillow 12.1.1，FFmpeg 8.0.1，Git 2.56.1。对象：4 条轨迹（3 条 v0.2.0 hard 完整通关 + 1 条 v0.1.0 缺陷复现）；逐 tick 重放、逐帧重渲染、视频逐帧解码见 `evidence/verification.json`。

**通过口径**：`ALL OK` 指每条轨迹在**其 manifest 内嵌的规则快照**下自洽。v0.1.0 的两个缺陷开关为 true，故"叠加减速"和"无视护甲溅射"是**预期缺陷证据**（审计计数），不判错；v0.2.0 开关为 false，出现任一即 FAIL。

## 1. 评审索引

| run_id | 版本 / tag | 地图 | 难度/seed | 结果 | 关键定位 |
|---|---|---|---|---|---|
| `cl-v010-ashgate-bug-seed101` | 0.1.0 / `v0.1.0` | ashgate | hard / 101 | victory，1518 tick，生命 12，击杀 141 | BUG-001 tick 259；BUG-002 tick 499；49 次叠加减速；131 次无视护甲溅射 |
| `cl-v020-ashgate-hard-seed101` | 0.2.0 / `v0.2.0` | ashgate | hard / 101 | victory，1536 tick，生命 12，击杀 141 | 同 seed 对照；0 叠加 / 0 无视护甲；Boss 狂暴 tick 1449 |
| `cl-v020-causeway-hard-seed202` | 0.2.0 / `v0.2.0` | causeway | hard / 202 | victory，1,834 tick，生命 9，击杀 173 | 3 次漏怪；0 叠加 / 0 无视护甲；Boss 狂暴 tick 1748 |
| `cl-v020-longnight-hard-seed303` | 0.2.0 / `v0.2.0` | longnight | hard / 303 | victory，2,198 tick，生命 9，击杀 206 | 3 次漏怪；0 叠加 / 0 无视护甲；Boss 狂暴 tick 2067 |

复核入口：`python scripts/verify_all.py`；单条 `python scripts/verify_trajectory.py data/trajectories/<run_id>`。每条 `manifest.json` 保存规则快照、版本/commit/tag、`git_dirty=false`、计数与哈希。

## 2. 观察记录

### OBS-001：hard 档有实际压力，但三张地图难度不同

- v0.2.0 三条 hard 实测：`ashgate` 0 次漏怪（结束生命 12），`causeway` 3 次漏怪（结束生命 9），`longnight` 3 次漏怪（结束生命 9）。三张地图的 HP/速度倍率与路径长度分别为 ashgate ×1.00 / 26 格、causeway ×1.12 / 30 格、longnight ×1.25 / 42 格；实测与"后两张更紧"的设计方向一致。
- 以 1–30 seed 的机器扫描为准（`evidence/scan-v020-*-seeds1-30.jsonl`）：三张地图各 30 个 seed 共 **90/90 victory**，说明这套自动玩家策略在 hard 档稳定性较高；不把单局结果外推为"人类难度体感"，也不声称人类通关率。Boss 的漏怪伤害为 10 点，若让 Boss 走到终点，hard 的 12 条命通常直接归零；因此 Boss 波是本包 hard 的主要失败点。三条交付 hard 对局中 Boss 均被击杀，共 3 次非 Boss 漏怪（各 1 点）。
- 这说明"hard"不是仅有标签：波次成长、Boss、空中单位、护甲和资源约束确实进入对局；但本包的自动玩家不做人类式长期规划，不能据此声称对真人玩家的难度校准。

### OBS-002：Boss 狂暴、分裂与护甲逻辑被实际触发

- 四条轨迹均实际触发 Boss 狂暴：v0.1.0 seed 101 在 tick 1438（速度 0.822734）；v0.2.0 的 ashgate / causeway / longnight 分别在 tick 1449 / 1748 / 2067。Boss 的 50% 阈值、减速抗性与狂暴加速均由规则/单元测试覆盖。
- Splitter 死亡 spawning Shard、Brute 护甲、Wisp 空中与 Mortar/Cinder Vent 对空限制，都由 33 个测试与轨迹事件覆盖；v0.2.0 轨迹的具体 kill/split/spawn 计数见 `evidence/summary.json`。
- 玩家/观察者的问题：Frost 的减速对 Boss 只有 50% 效果（规则如此，不是 Bug）；Cinder Vent 对高护甲目标伤害低（`max(1, 伤害−护甲)`），是设计取舍，非缺陷。

### OBS-003：自动玩家行为可读、可重建

- 每条轨迹的 `inputs.jsonl` 可由 `CinderBot/1` 从上一 tick 的 `state` 逐 tick 重建；四条合计 7,086/7,086 条命令完全重建（`evidence/verification.json` 的 `bot_commands_matched`）。例如 tick 1 均为 3 座 Arc + `next`，之后按波次补 Frost/Mortar/Rail/Vent 并升级；`verify_trajectory.py` 把该重建作为硬校验。
- 该 bot 不卖塔、不搜索未来、不会针对 seed 调整策略；"没有卖塔/没有 Rail 早期建造"是策略覆盖边界，不是缺陷。因此轨迹主要覆盖"贪心覆盖 + 升级 + Cinderfall"策略，不代表最优解或人类多样打法。

### OBS-004：HUD、命令行与数据一致

- 画面 HUD 显示版本、run_id、seed、地图、难度、波次、阶段、tick、时间、金币、生命、得分、击杀；底栏显示该 tick 的 `CMD` 文本；这些字段与 `states.jsonl`/`inputs.jsonl` 同源。
- 关键帧每 50 tick 一张，全帧通过无损视频与逐帧哈希校验；`frames.jsonl` 把每帧与状态哈希绑定。输出格式详见 `docs/DELIVERY.md`。
- 观察：没有音频、配音、镜头过场或本地化；界面为英文。这是本单边界，不是缺陷。

## 3. BUG-001：Frost 减速叠加（严重，已修复）

| 项 | 内容 |
|---|---|
| 首次观察 | v0.1.0 规则、ashgate、hard、seed 101、run `cl-v010-ashgate-bug-seed101`、tick 259 |
| 复现输入/事件 | `events.jsonl` tick 259：`{"tick":259,"type":"slow","enemy":15,"tower":4,"applied":0.25,"before":0.25,"after":0.5,"until":274}` |
| 画面/数据 | `states.jsonl` tick 259：enemy 15（Runner）`slow_pct=0.5, slow_until=274`；`frames.jsonl` tick 259 给出像素/状态哈希；无损视频第 259 帧可看；最近关键帧 `keyframes/frame_000250.png` |
| 期望 | 多座 Frost / 多次命中只取最强单次减速；v0.2.0 的单次最大值为 0.45 |
| 实际 | 叠加至 0.5、0.75、…，状态中最高 0.85；该轨迹共 129 条 `slow` 事件，其中 49 条满足 `after > max(before, applied)` |
| 根因 | 规则快照 `bugs.slow_stacks_additive=true` 时 `after = min(0.85, before + applied)`，而不是 `max(before, applied)` |
| 影响 | 敌人移动被过度拖慢，塔的伤害时间窗变长，击杀/经济/波次节奏偏离 v0.2.0；同一 seed 的 v0.1.0 与 v0.2.0 结果不同（见 §5 对照） |
| 修复 | v0.2.0 将 `slow_stacks_additive=false`，`after = max(before, applied)`，重复命中只刷新持续时间 |
| 回归测试 | `tests/test_engine.py::CombatTests::test_frost_slow_stacks_in_legacy_but_not_current`、`test_slow_expires`、`test_armor_formula_and_flags`；`tests/test_pipeline.py::test_legacy_rules_snapshot_records_and_verifies` |
| 对照 | v0.2.0 同 seed 101 轨迹 `cl-v020-ashgate-hard-seed101`：0 次叠加，状态观察到的最大 `slow_pct` 为 0.25（该局 Frost 均为 L1；规则允许的单次最强为 0.45） |
| 复验命令 | `python scripts/verify_all.py`；`python scripts/scan_seeds.py --map ashgate --difficulty hard --game-version 0.1.0 --seed-start 101 --seed-end 101`（应显示 stacked >0） |

## 4. BUG-002：Mortar 溅射无视护甲（严重，已修复）

| 项 | 内容 |
|---|---|
| 首次观察 | v0.1.0 规则、ashgate、hard、seed 101、run `cl-v010-ashgate-bug-seed101`、tick 499 |
| 复现输入/事件 | `events.jsonl` tick 499：`{"tick":499,"type":"splash","tower":6,"target":31,"x":0.612,"y":2.5,"hits":[{"enemy":31,"armor":3,"damage":28,"armored":false}]}` |
| 画面/数据 | 同 tick `states.jsonl` 中 enemy 31（Brute，armor 3）按 28 伤害结算；对照 v0.2.0 同 seed 应为 25 且 `armored=true` |
| 期望 | 所有非穿甲伤害（含溅射）按 `max(1, 伤害−护甲)` 结算；Rail Lance/Cinderfall 才无视护甲 |
| 实际 | 该轨迹 132 个 `splash` 事件、131 个带护甲的受击，全部 `armored=false`；Brute/Boss 被额外打掉 3–4 点/次 |
| 根因 | 规则快照 `bugs.splash_ignores_armor=true` 时，溅射路径直接使用 raw damage，未走护甲分支 |
| 影响 | Brute/高护甲目标在 Mortar 下比设计更脆，影响击杀与经济；这是规则缺陷，不是"平衡体验" |
| 修复 | v0.2.0 将 `splash_ignores_armor=false`，溅射逐目标走护甲减免并记录 `armored` 标志 |
| 回归测试 | `tests/test_engine.py::CombatTests::test_armor_formula_and_flags`、`test_splash_event_current_vs_legacy`；`tests/test_pipeline.py` 的遗留规则录制—校验 |
| 对照 | v0.2.0 同 seed 101 轨迹：138 个 `splash` 事件、138 个带护甲受击全部 `armored=true`，`splash_armor_ignoring_hits=0` |
| 复验命令 | `python scripts/verify_all.py`；`python scripts/scan_seeds.py --map ashgate --difficulty hard --game-version 0.1.0 --seed-start 101 --seed-end 101`（应显示 splash_armor_ignored >0） |

## 5. 同 seed 对照汇总（v0.1.0 vs v0.2.0）

| 项 | v0.1.0 seed 101（缺陷复现） | v0.2.0 seed 101（修复对照） |
|---|---|---|
| 地图 / 难度 | ashgate / hard | ashgate / hard |
| 结果 / tick | victory / 1,518 | victory / 1,536 |
| 生命 / 金币 / 击杀 | 12 / 194 / 141 | 12 / 194 / 141 |
| `slow` 事件 / 叠加 | 129 / 49 | 131 / 0 |
| 状态最大 `slow_pct` | 0.85 | 0.25（该局仅 L1 Frost；规则单次最强 0.45） |
| `splash` 事件 / 带护甲受击 / 无视护甲 | 132 / 131 / 131 | 138 / 138 / 0 |
| Boss 狂暴 tick | 1438 | 1449 |

结论：两个缺陷的症状、根因、修复、回归测试与同 seed 对照都可在本包内复核；v0.1.0 轨迹作为**缺陷复现负样本**交付，不作为正常 hard 对局样本。使用时应按 `manifest.game.version` 区分。

补充（v0.2.0 三条全量）：`slow` 事件 131 / 230 / 50，叠加均为 0，状态最大 `slow_pct` 均为 0.25（该策略下 Frost 均为 L1）；带护甲溅射 138 / 220 / 239 次，全部 `armored=true`，无视护甲 0。`verify_all.py` 合计 `slow_events=540, stacked_slow_events=49, splash_events=607, splash_armor_hits=728, splash_armor_ignoring_hits=131`；其中 49 和 131 全在 v0.1.0 轨迹。`expected_defect_evidence` 仅 v0.1.0 为 true。

## 6. 评审边界与未验证项

- 不是第三方真人试玩；没有真人主观评分、舒适度、长期留存或"好不好玩"结论。玩家名为合成标识。
- 没有音频/配音/字幕/过场；没有移动端、手柄、触屏或原生移植；没有多语言。
- 只在本机 Windows 11、Python 3.14.0、Pillow 12.1.1、FFmpeg 8.0.1 下录制与校验；未做 Linux/macOS 渲染哈希复验。RGB 像素哈希依赖 Pillow/字体的渲染结果，换环境先用 `--no-render --no-video`。
- 自动玩家的策略覆盖有限（不卖塔、不搜索、不针对 seed 调参，单 tick 最多 4 个建造/升级 + 1 次技能 + `next`）；未声称最优策略或人类难度校准。`sells` 在交付轨迹中为 0（规则与测试覆盖，但轨迹未实际使用）。
- 未做长时间稳定性（> 2,200 tick）、公网/多人、存档/读档、账号系统、排行榜或商业化测试；未验证 0.2.0 之外的后续版本。
- Tk 人工前端只做了 `scripts/play.py --selftest`（建造、`next`、6 个 tick、图像回调）；未做完整人工通关、多分辨率、键盘布局或多语言实测。人工前端的实际手感/可发现性未评审。
- 画面为程序设计化原画风（矢量几何），不是像素美术/3D/音频资产包；"独立中型项目"的规模描述以 §2 的内容/代码量为准，不声称商业发行规模。
- `cl-v010-ashgate-bug-seed101` 是规则缺陷复现，不是失败局；`cl-v020-*` 三条是自动玩家在 hard 档的完整通关，不是人类通关率统计。
