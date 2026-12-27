# 交付结构、格式与对齐契约（DELIVERY）

本文定义 Cinderlight 订单 #16699 的一套"独立中型项目 · 游玩轨迹"材料：交付单元、目录结构、文件字段、画面/操作/结果的对齐契约、缺陷定位方式与复核方法。字段名以实际 `manifest.json` 和本包代码为准；全部 4 条轨迹均由 `scripts/verify_all.py` 按本文校验通过。

## 1. 一套交付包含什么

**1 套 = 1 个可运行工程 + 版本历史 + 设计草案 + 4 条游玩轨迹 + 1 份内部试玩评审 + 校验证据 + 来源/授权文件。** 其中 4 条轨迹 = 3 条 v0.2.0 hard 档完整通关（三张地图各一）+ 1 条 v0.1.0 缺陷复现（与第一条同地图、同 seed、同自动玩家）。

| 编号 | 交付物 | 位置与格式 | 数量 |
|---|---|---|---|
| D1 | 可运行工程 | `src/cinderlight/`（纯 Python 确定性引擎/机器人/渲染/录制）、`scripts/play.py`（Tkinter 人工前端）、`requirements.txt`；无需构建 | 1 个工程 |
| D2 | 版本历史 | 同一 Git 仓库；标签 `v0.1.0`、`v0.2.0`；`docs/CHANGELOG.md` | 2 个规则版本 |
| D3 | 设计草案 | `docs/DESIGN.md`：规则、数值、地图、波次、确定性、机器人、边界 | 1 份 |
| D4 | 游玩轨迹 | `data/trajectories/<run_id>/`：`inputs.jsonl`、`states.jsonl`、`events.jsonl`、`frames.jsonl`、`trajectory.csv`、`manifest.json`、无损 `video.mp4`、`keyframes/*.png` | 4 条（3 完整 + 1 缺陷复现） |
| D5 | 结构与格式说明 | 本文件 `docs/DELIVERY.md` | 1 份 |
| D6 | 内部试玩评审 | `docs/PLAYTEST.md`：2 个缺陷的版本/场景/tick/帧定位 + 观察记录 + 边界 | 1 份 |
| D7 | 来源与授权 | `docs/SOURCES.md`、`LICENSE`、`CONTENT-LICENSE.md`、`THIRD_PARTY_NOTICES.md`、`LICENSES/CC-BY-4.0.txt` | 1 套 |
| D8 | 校验证据 | `evidence/verification.json`、`verify-*.json`、`summary.json`、测试/录制/扫描日志；`scripts/verify_all.py` 等 | 1 套 |

**数量单位**：1 条 = 一个从 `state[0]` 到 `victory`/`defeat` 的完整 run 目录（含视频与全部日志）。本单 1 套 = 4 条。`tick` 是 0.1 s 的模拟步；`帧` = `tick + 1`（含 tick 0 初始帧）。

## 2. 单条轨迹目录规范

```
data/trajectories/<run_id>/
├─ manifest.json       溯源、规则快照、对齐契约、计数、文件哈希
├─ inputs.jsonl        每 tick 一行：实际应用的命令、命令文本、到达墙钟毫秒
├─ states.jsonl        每 tick 一行：完整状态 + 规范哈希 + 产生时刻
├─ events.jsonl        run_start + 全部模拟事件（按 tick 稳定排序）
├─ frames.jsonl        每 tick 一行：帧像素哈希、状态哈希、关键帧路径
├─ trajectory.csv      对齐主表：tick/时间/帧号/关键帧/命令/资源/波次于终局/状态哈希
├─ video.mp4           1024×576、10 fps、libx264rgb 无损 RGB、共 tick+1 帧
└─ keyframes/          每 50 tick（5 s）、tick 0 与终局的关键帧 PNG
```

- 文件命名：`run_id` 即目录名，如 `cl-v020-ashgate-hard-seed101`、`cl-v010-ashgate-bug-seed101`。
- 一个目录只对应一条完整 run（`finished=true`，`end_reason` ∈ `victory`/`defeat`）；不截断、不拼接。四条均以 `victory` 结束（v0.1.0 是缺陷复现，不是失败局）。
- 根目录固定 7 个文件（不含 `keyframes/` 目录）。`keyframes/` 有自己的清单：`frames.jsonl` 中 `keyframe` 字段列出路径与文件哈希。
- 生成命令见 `README.md` 与 `docs/SOURCES.md`；`evidence/record-*.log` 保留 stdout。

### 四条轨迹

| run_id | 规则版本 / tag | 地图 | 难度 | seed | 角色 | 结果 |
|---|---|---|---|---|---|---|
| `cl-v020-ashgate-hard-seed101` | 0.2.0 / `v0.2.0` | ashgate | hard | 101 | 完整通关 | victory，1,536 tick，生命 12，击杀 141 |
| `cl-v020-causeway-hard-seed202` | 0.2.0 / `v0.2.0` | causeway | hard | 202 | 完整通关 | victory，1,834 tick，生命 9，击杀 173 |
| `cl-v020-longnight-hard-seed303` | 0.2.0 / `v0.2.0` | longnight | hard | 303 | 完整通关 | victory，2,198 tick，生命 9，击杀 206 |
| `cl-v010-ashgate-bug-seed101` | 0.1.0 / `v0.1.0` | ashgate | hard | 101 | 缺陷复现负样本 | victory，1,518 tick，生命 12，击杀 141；含 BUG-001/002 事件 |

四条合计：7,086 tick、7,090 帧、7,090 视频帧、147 张关键帧；轨迹目录 175 个文件（28 个根文件 + 147 关键帧）、60,369,634 字节（约 57.6 MiB）。全部由自动玩家 `CinderBot/1` 产生。

## 3. 对齐契约：画面 / 操作 / 结果

- `tick_rate_hz = 10`，`frame_every_n_ticks = 1`，`frame_rate_hz = 10`。时间 `time_ms = tick × 100.0`。
- `state[0]` = `initial_state(rules, map_id, difficulty, seed)`；`inputs[0]` 的命令为空；帧 0 从 `state[0]` 渲染。
- 对 `t ≥ 1`：`inputs.jsonl` 第 t 行的 `commands` 就是 `step(state[t-1], {"commands": ...}, rules)` 产生 `state[t]` 时应用的命令；命令由 `state[t-1]` 决定（`CinderBot/1` 确定性地生成）。
- **画面**：`video.mp4` 第 t 帧（也是 `frames.jsonl` 的 tick t 行、`frames.jsonl` 的 `video_frame=t`）解码为 1024×576 RGB 的 SHA-256 = `pixels_sha256`；该 RGB 字节又等于 `render_frame(state[t], inputs[t], meta, rules)` 的字节。视频本身是无损 `libx264rgb`。
- **操作**：`inputs.jsonl` 第 t 行（`commands` / `commands_text`）与 `trajectory.csv` 第 t 行的 `commands_text` 一致；视频画面底栏 `CMD` 行显示同一命令文本。
- **结果**：`states.jsonl` 第 t 行的 `state`（金币、生命、波次、阶段、敌人、塔、得分、击杀、终局原因）与 `trajectory.csv` 同行的字段、以及视频 HUD 的数值同源；状态哈希为 `sha256(canonical_json(state))`。
- 画面内的 HUD 直接读出：版本、run_id、seed、难度、地图、波次、阶段、tick、时间、金币、生命、得分、击杀、当前命令文本。对齐不依赖帧号猜测。
- 关系链：

```
inputs[t] --step--> state[t] --render_frame--> frame RGB(t) --lossless encode--> video frame t
    ^                   |
    |                   +--trajectory.csv / states.jsonl 的数值
    +--由 state[t-1] 经 CinderBot/1 确定性生成（校验器可重建）
```

### 锚点示例（v0.1.0，seed 101）

1. **tick 1 / 首个操作**：`inputs.jsonl`：`{"arrival_ms":0.006,"commands":[{"cmd":"build","tower":"arc","x":9,"y":4},{"cmd":"build","tower":"arc","x":3,"y":3},{"cmd":"build","tower":"arc","x":13,"y":5},{"cmd":"next"}],"commands_text":"B:arc@9,4;B:arc@3,3;B:arc@13,5;N","tick":1,"time_ms":100.0}`。`states.jsonl` tick 1：`phase=wave, wave=1, wave_tick=1, gold=42, lives=12`（200 − 3×55 + 提前开波奖励 7 = 42）。`trajectory.csv` 行 1 与 `frames.jsonl` tick 1 的 `state_hash=398ab7d9…`。
2. **BUG-001 首次叠加**：`events.jsonl` tick 259：`{"tick":259,"type":"slow","enemy":15,"tower":4,"applied":0.25,"before":0.25,"after":0.5,"until":274}`；`states.jsonl` tick 259 中 enemy 15（Runner）`slow_pct=0.5, slow_until=274`。同一时刻 `frames.jsonl` tick 259 给出该帧的 `pixels_sha256` 与 `state_hash`；对应 `keyframes/frame_000250.png`（最近关键帧）可用于人工查看。v0.2.0 同 seed 对照中 `slow_pct` 不会超过单次最强的 0.45。
3. **BUG-002 首次无视护甲**：`events.jsonl` tick 499：`{"tick":499,"type":"splash","tower":6,"target":31,"x":0.612,"y":2.5,"hits":[{"enemy":31,"armor":3,"damage":28,"armored":false}]}`。同一 tick 的 `states.jsonl` 中 enemy 31（Brute）HP 按 28 而不是 `max(1, 28−3)=25` 结算。v0.2.0 同 seed 对照中 `armored` 为 `true`、`damage=25`。tick 499 不是关键帧 tick；`keyframes/frame_000500.png` 与无损视频第 499 帧可查看。
4. **终局**：`events.jsonl` tick 1518 `victory`（lives 12, gold 194, score 216, kills 141）；`states.jsonl` 最后一行即终局状态；`frames.jsonl` 末帧 1518；`video.mp4` 共 1,519 帧；`manifest.result` 与 `manifest.counts` 汇总。

> 注：tick 编号与帧编号一一对应（帧 0 在 0 s，帧 500 在 50.0 s）。关键帧每 50 tick 存一张以便快速人工浏览；全帧像素哈希与无损视频用于逐帧复核，不以关键帧替代全帧。

## 4. 文件字段

### 4.1 `manifest.json`

| 字段 | 含义 |
|---|---|
| `schema` | 固定 `clawhunt.playtrajectory/1` |
| `material_type` | 固定 `singleplayer_playthrough_trajectory` |
| `run_id` / `scenario` | 轨迹目录名 / 场景标签（如 `ashgate:hard:seed101`） |
| `created_utc` / `ended_utc` | 录制起止 UTC |
| `game.id/title/genre/mode` | `cinderlight` / `Cinderlight` / `singleplayer_tower_defense` / `single_player` |
| `game.difficulty` / `game.version` | 本局难度（hard）与规则版本（0.1.0/0.2.0） |
| `game.git_commit` / `git_tag` / `git_branch` / `git_dirty` | 录制时 Git 溯源；4 条均为 `git_dirty=false` |
| `game.renderer` | `renderer-1` |
| `game.rules` / `rules_hash` | 录制时完整规则快照 / 其 canonical JSON SHA-256 |
| `game.seed` / `map_id` / `map_title` | 对局种子 / 地图 id / 标题 |
| `game.tick_rate_hz` / `frame_rate_hz` / `frame_every_n_ticks` | 10 / 10 / 1 |
| `game.canvas` | `{width:1024,height:576}` |
| `game.video` | `file, container, codec, pix_fmt, lossless, fps, frame_count, width, height, duration_ms, bytes, sha256` |
| `player` | `name=CinderBot/1`、`strategy=greedy-cover`、`kind` 说明（确定性自动玩家，不是真人） |
| `recording` | `realtime`、`keyframe_every_n_ticks`、`wall_duration_ms` |
| `result` | `outcome, finished, map_id, map_title, difficulty, wave, waves_total, lives, gold, score, kills, ticks, duration_ms, wall_duration_ms, final_state_hash` |
| `alignment` | 机器可读的对齐契约（与 §3 一致） |
| `counts` | `ticks, states, input_rows, frames, video_frames, keyframes, events, sim_events, record_events, builds, upgrades, sells, strikes, spawns, kills, leaks, splashes, slow_events, boss_enrage_events, wave_clear_events, next_wave_events, rejected_commands, victories, defeats` |
| `files` | 各逻辑文件路径 |
| `file_hashes` | `inputs.jsonl / states.jsonl / events.jsonl / frames.jsonl / trajectory.csv / video.mp4` 的 SHA-256 |

### 4.2 `inputs.jsonl`

每 tick 一行：

```json
{"tick":499,"time_ms":49900.0,"commands":[{"cmd":"build","tower":"frost","x":9,"y":3},{"cmd":"next"}],"commands_text":"B:frost@9,3;N","arrival_ms":49800.477}
```

- `commands`：按应用顺序排列的命令对象，允许的 `cmd`：`build`（`tower,x,y`）、`upgrade`（`x,y`）、`sell`（`x,y`）、`strike`（`x,y`）、`next`。
- `commands_text`：紧凑文本，`B:arc@9,4`、`U@x,y`、`S@x,y`、`K@x,y`、`N`，多条以 `;` 分隔；空为 `-`。
- `arrival_ms`：该 tick 命令生成的墙钟时刻（相对录制开始，毫秒）；tick 0 为 `null`。它不进入状态哈希，只作为实时录制证据。
- tick 0 固定 `commands=[]`。

### 4.3 `states.jsonl`

每 tick 一行：`{"tick":t,"hash":"…","wall_ms":…,"state":{…}}`。

- `state` 顶层：`tick, map_id, difficulty, seed, rng_state, phase, wave, wave_tick, prep_remaining_ticks, spawn_index, gold, lives, score, kills, towers[], enemies[], next_tower_id, next_enemy_id, strike_ready_tick, finished, end_reason`。
- `towers[]`：`id,type,x,y,level,cooldown,invested,last_shot_tick,last_target_id`。
- `enemies[]`：`id,type,hp,max_hp,progress,speed,slow_pct,slow_until,enraged`。
- `hash = sha256(canonical_json(state))`；`wall_ms` 为状态产生时刻（相对录制开始，毫秒），不参与哈希；tick 0 为 0.0。
- 终局 `phase` 为 `victory` 或 `defeat`，`finished=true`，`end_reason` 同值。

### 4.4 `events.jsonl`

每行一个事件：`tick`、`type` 及类型相关字段；按 tick 稳定排序。记录事件：`run_start`（tick 0，字段与 manifest 对照）。模拟事件（`sim_event_types`）：

| type | 主要字段 | 说明 |
|---|---|---|
| `wave_start` | `wave, planned` | 新一波开始 |
| `spawn` | `enemy, etype, wave, hp, speed` | 生成敌人（含种子抖动后的 HP/速度） |
| `build` / `upgrade` / `sell` | `tower, ttype, x, y, cost/refund, gold` 等 | 命令成功应用 |
| `next_wave` | `wave, bonus, gold` | 提前开波奖励 |
| `command_rejected` | `cmd, reason` | 非法/资源不足/冷却等；不会改变状态 |
| `slow` | `enemy, tower, applied, before, after, until` | Frost 命中与减速结算（审计用） |
| `splash` | `tower, target, x, y, hits[{enemy, armor, damage, armored}]` | Mortar 溅射（审计用） |
| `strike` | `x, y, hits[{enemy, damage}], ready_at` | Cinderfall |
| `kill` | `enemy, etype, wave, progress, gold, score, source` | 击杀结算 |
| `split` | `parent, etype, children[]` | Splitter 分裂 |
| `leak` | `enemy, etype, wave, damage, lives` | 漏怪扣生命 |
| `boss_enrage` | `enemy, etype, speed` | Boss 血量 ≤50% 后加速 |
| `wave_clear` | `wave, bonus, gold, score, kills` | 清波奖励/进入 prep |
| `victory` / `defeat` | `wave, lives, gold, score, kills` | 终局 |

`run_start` 字段：`run_id, seed, map_id, difficulty, version, rules_hash, tick_rate_hz, frame_rate_hz, player, strategy, started_utc`。

### 4.5 `frames.jsonl`

每 tick 一行：

```json
{"tick":1,"time_ms":100.0,"video_frame":1,"pixels_sha256":"…","state_hash":"…","keyframe":null}
```

- 关键帧行额外有 `"keyframe":"keyframes/frame_000000.png"` 与 `"keyframe_sha256":"…"`（tick 0、每 50 tick、终局）。
- `pixels_sha256` = 解码后的 1024×576 RGB 字节的 SHA-256；`state_hash` 必须等于 `states.jsonl` 同 tick 的哈希。

### 4.6 `trajectory.csv`

表头：`tick,time_ms,video_frame,keyframe,commands_text,gold,lives,wave,phase,score,kills,state_hash`。每 tick 一行（N+1 行）；`time_ms` 为 `tick×1000/10` 的一位小数；`keyframe` 为空或路径；`commands_text` 与 `inputs.jsonl` 一致；资源/波次/阶段/分数/击杀与 `states.jsonl` 一致。

### 4.7 `video.mp4` 与 `keyframes/`

- 视频：MP4 容器，`libx264rgb`，`rgb24`，`-qp 0` 无损，10 fps，1024×576，帧数 = ticks+1（帧号 = tick）。无音轨。
- 关键帧：PNG（RGB，1024×576），`frame_%06d.png`（按 tick 6 位补零）。`frames.jsonl` 与 `manifest.counts.keyframes` 登记数量与哈希。
- 视频 `sha256` 与字节数写入 `manifest.game.video` 与 `manifest.file_hashes`。

## 5. 校验契约与实测

**通过口径**：`ok` / `ALL OK` 表示轨迹与其 **manifest 内嵌的规则快照** 逐 tick、逐事件、逐帧、逐视频帧、逐 CSV 行自洽。v0.1.0 快照的两个缺陷标志为 true，审计计出的"叠加减速"与"无视护甲溅射"是**预期缺陷证据**，不判错；v0.2.0 的标志为 false，出现任一即 FAIL。

单条命令：

```powershell
python scripts/verify_trajectory.py data/trajectories/<run_id>
# 可选：--no-render（跳过逐帧重渲染）、--no-video（跳过 MP4 解码）、
#       --require-clean-git、--report evidence/verify-<id>.json
```

`verify_trajectory.py` 逐项检查：

1. `schema`、`material_type`、`run_id` 与目录名、`game.id`、渲染器、规则哈希、`version`、tick/帧率、canvas、地图/难度存在性。
2. `file_hashes` 与所有主文件（含 video）的实际 SHA-256。
3. `states/inputs/frames` 的 tick 连续 0..N；每个状态哈希；`state[0] == initial_state`；`inputs[0]` 为空。
4. 事件类型只允许 `run_start` 与模拟事件；`run_start` 字段与 manifest 一致；事件按 tick 排序。
5. 从 `state[0]` 按 `inputs[1..N]` 全量重放，逐 tick 状态全等，并重新生成的模拟事件与 `events.jsonl` 逐条全等。
6. 机器人命令流可由 `CinderBot/1` 从上一 tick 状态逐 tick 重建（`strategy=greedy-cover` 时）。
7. `result` 各字段与终局状态一致；`counts` 与事件计数一致；`wall_duration_ms` 对实时录制不显著低于名义时长。
8. 每 tick 用记录的 `state[t]` 与 `inputs[t]` 重渲染；`pixels_sha256` 与 `frames.jsonl` 一致；关键帧的字节哈希与像素哈希一致；关键帧数量与目录一致。
9. 无损视频：文件哈希、字节数、帧数、fps、时长；用 ffmpeg 逐帧解码为 RGB，逐帧与 `frames.jsonl` 的 `pixels_sha256` 比较（`--no-video` 时跳过）。
10. `trajectory.csv` 表头/行数/每列逐行与 JSONL 一致。
11. 缺陷审计：`slow` 事件的 `after > max(before, applied)` 计数；`splash.hits` 中 `armor>0 且 armored=false` 计数；v0.2.0 必须为 0；同时检查 v0.2.0 状态中 `slow_pct` 不超过规则内单次最强减速 0.45。
12. `--require-clean-git`：`git_dirty=false`、40 位 commit、tag 可解析且指向该 commit。

**实测**（`evidence/verification.json`；生成环境 Python 3.14.0 + Pillow 12.1.1 + FFmpeg 8.0.1 + Windows 11）：

| 轨迹 | 版本 | 重放 tick | 重渲染帧 | 视频解码帧 | 叠加减速事件 | 无视护甲溅射 |
|---|---|---:|---:|---:|---:|---:|
| `cl-v010-ashgate-bug-seed101` | 0.1.0 | 1,518/1,518 | 1,519/1,519 | 1,519 | 49（预期证据） | 131（预期证据） |
| `cl-v020-ashgate-hard-seed101` | 0.2.0 | 1,536/1,536 | 1,537/1,537 | 1,537 | 0 | 0 |
| `cl-v020-causeway-hard-seed202` | 0.2.0 | 1,834/1,834 | 1,835/1,835 | 1,835 | 0 | 0 |
| `cl-v020-longnight-hard-seed303` | 0.2.0 | 2,198/2,198 | 2,199/2,199 | 2,199 | 0 | 0 |

合计：`all_ok: true`；7,086/7,086 tick 重放；7,090/7,090 帧重渲染；7,090/7,090 视频帧解码一致；7,086/7,086 条机器人命令重建一致。`slow_events=540`（其中 v0.1.0 129、v0.2.0 三条 411），`stacked_slow_events=49`（全部只在 v0.1.0）；`splash_events=607`、`splash_armor_hits=728`、`splash_armor_ignoring_hits=131`（全部只在 v0.1.0）。v0.2.0 三条的 `max_slow_pct_seen` 均为 0.25（该策略未升级 Frost；规则允许的单次最强为 0.45），`expected_defect_evidence=false`；v0.1.0 的 `max_slow_pct_seen=0.85`、`expected_defect_evidence=true`。

- 全量校验耗时（本机空载，`verify_all.py` 含 7,090 帧重渲染与 7,090 帧视频解码）：**131.3 s**（约 33 s/条）。
- 33 个自动测试（22 个引擎/规则用例 + 11 个端到端/篡改/遗留规则/前端自检用例）见 `evidence/test-unit.log`。
- 批量校验：`python scripts/verify_all.py` 逐条打印，写 `evidence/verification.json` 与 `evidence/verify-<run_id>.json`，末行 `ALL OK`。
- 现有 `evidence/summary.json` 由 `scripts/summarize.py` 从 manifest + verification 生成。
- 记录/校验环境：Windows 11、Python 3.14.0、Pillow 12.1.1、FFmpeg 8.0.1、Git 2.56.1（`evidence/environment.txt`）。

## 6. 复现与扩展

环境锁定：Python 3.14.0、Pillow 12.1.1、FFmpeg 8.0.1、Git 2.56.1、Windows 11（`evidence/environment.txt`）。`requirements-lock.txt` 锁定 `Pillow==12.1.1`。换 Pillow/字体版本时先用 `--no-render --no-video` 做状态/输入/事件/CSV/文件哈希校验，再在记录环境复验像素。

```powershell
python -m pip install -r requirements.txt

# 全部自动测试（33 个；含 E2E 录制—校验与篡改拒绝、Tk 前端自检）
python -m unittest discover -s tests -v

# 全量验证 4 条轨迹（重放 + 重渲染 + 视频解码）
python scripts/verify_all.py

# 汇总
python scripts/summarize.py

# 单条复核
python scripts/verify_trajectory.py data/trajectories/cl-v020-ashgate-hard-seed101

# 人工游玩（Tkinter；默认显示地图/难度/种子菜单）
python scripts/play.py
python scripts/play.py --map ashgate --difficulty hard --seed 101

# 新录一条（真实 10 Hz + 无损视频；示例）
python scripts/record_run.py --run-id cl-v020-causeway-hard-seed909 --map causeway --difficulty hard --seed 909

# 只扫描（不渲染/不录像）：种子结果与缺陷审计
python scripts/scan_seeds.py --map longnight --difficulty hard --seed-start 1 --seed-end 30
```

- 重放历史规则：`--game-version 0.1.0`（`rules_for` 同时提供 0.1.0 历史快照）；旧轨迹也可以直接按 manifest 内嵌的规则快照重放，不需要 checkout 旧版本。
- 改规则/数值必须提升 `version` 并重新录制；旧轨迹依赖自带快照与旧渲染环境。
- 机器人：`scripts/scan_seeds.py` 可直接跑新 seed；`--fast` 用于开发，不用于交付录制。
- 人工前端：1–5 选塔，点击空地建造；点击已有塔选中后 `U` 升级、`X` 出售；`F` 后点击目标放 Cinderfall；`Space` 提前开波；`P` 暂停；`R` 重开；`M` 回菜单。人工前端与录制共用 `step`/`render_frame`，不另写游戏逻辑。
- 录像需要 ffmpeg；没有 ffmpeg 时游戏、人工前端、状态重放和 `--no-video` 校验仍可用。

## 7. 数量与文件核对

由 `scripts/summarize.py` 与 `evidence/summary.json` 给出逐条：tick、帧、关键帧、视频字节、文件哈希、事件计数、审计计数。四条轨迹的目录内文件 = 每条 7 个根文件 + 关键帧 PNG；全部视频帧 = 各条 `ticks+1` 之和。实测合计见 §5 与 `README.md`：

- 7,086 tick；7,090 帧；7,090 视频帧；147 关键帧；175 个轨迹目录内文件（28 根文件 + 147 关键帧）。
- 视频合计 33,899,920 字节（32.3 MiB）；轨迹目录合计 60,369,634 字节（约 57.6 MiB），不含源码/文档/测试。
- 四条 `manifest.json` 均 `git_dirty=false`，`git_tag` 分别为 `v0.1.0`（1 条）与 `v0.2.0`（3 条），`git_commit` 为对应 40 位提交。`evidence/verification.json` 的 `totals` 与逐条报告可复核。
- 单条轨迹的 `manifest.counts`、`result`、`game.video` 保存该条自己的数量；`evidence/summary.json` 汇总四条。
