# Cinderlight — 单机独立中型项目 · 游玩轨迹交付包（订单 16699）

**选题一句话**：原创单机网格塔防 **Cinderlight** 在 3 张地图 × 12 波、5 类 3 级防御塔、7 类敌人（含 Boss Colossus）、3 档难度下，由确定性自动玩家 `CinderBot/1` 在 10 Hz 下完成 hard 档通关，并逐 tick 记录"命令—状态—事件—画面"；交付含可运行工程、版本历史、设计草案、3 条 v0.2.0 完整通关轨迹、1 条 v0.1.0 缺陷复现轨迹、内部试玩评审、33 个测试与全量校验证据。

本包是**原创、可运行、可重放、可逐帧复核**的单机工程与轨迹材料；不冒充真人玩家、商业发行作品或第三方委托。全部内容为本次从零编写；无第三方游戏资产、无真实生产数据、无账号/凭证/个人隐私。

## 1. 交付清单（逐条对应验收）

| 验收原文 | 交付物 | 实测事实 |
|---|---|---|
| 1. 一套「独立中型项目·游玩轨迹」材料并附结构/格式说明 | 4 条轨迹 `data/trajectories/`；`docs/DELIVERY.md`；本 README | 3 条 v0.2.0 hard 完整通关（ashgate / causeway / longnight）+ 1 条 v0.1.0 缺陷复现；7,086 tick、7,090 帧、7,090 视频帧、147 关键帧；175 个轨迹目录文件、60,369,634 字节（57.6 MiB） |
| 2. 工程能运行 | `src/`、`scripts/`、`tests/`；`scripts/play.py` 人工前端 | `python -m unittest discover -s tests -v`：33 tests OK；`python scripts/play.py --selftest`：OK；`record_run.py` 真实 10 Hz 录制 4 条；`verify_all.py`：ALL OK |
| 2. 轨迹三要素可对齐 | 每条轨迹的 `video.mp4`、`inputs.jsonl`、`states.jsonl`、`events.jsonl`、`frames.jsonl`、`trajectory.csv`、`manifest.json` | 7,086/7,086 tick 重放；7,090/7,090 帧重渲染；7,090/7,090 视频帧解码比对；7,086/7,086 条机器人命令重建；0 错误 |
| 2. 评审可定位到版本场景 | `docs/PLAYTEST.md` | BUG-001：v0.1.0 / seed 101 / tick 259 / enemy 15 / `slow_pct 0.5`；BUG-002：同轨迹 tick 499 / enemy 31（Brute, armor 3）/ `armored=false`；v0.2.0 同 seed 对照见 tab: `cl-v020-ashgate-hard-seed101` |
| 3. 写明可供量 | §4 | 本单 1 套（4 条）；同引擎可按 seed 追加，录制/校验耗时已实测并注明估算边界 |
| 4. 附来源与授权说明 | `docs/SOURCES.md`、`LICENSE`、`CONTENT-LICENSE.md`、`THIRD_PARTY_NOTICES.md` | 代码 MIT；文档/帧/视频/轨迹/评审 CC BY 4.0；运行时仅 Pillow（内置 Aileron 字体）；无第三方素材 |

## 2. 四条轨迹

| run_id | 版本 / tag / commit | 地图 | 难度 / seed | 结果 | 结束生命 / 金币 / 击杀 | tick / 帧 | 关键点 |
|---|---|---|---|---|---|---|---|
| `cl-v020-ashgate-hard-seed101` | 0.2.0 / `v0.2.0` / `0e3d69c` | ashgate | hard / 101 | victory | 12 / 194 / 141 | 1,536 / 1,537 | 与 v0.1.0 同 seed 对照；0 叠加 / 0 无视护甲 |
| `cl-v020-causeway-hard-seed202` | 0.2.0 / `v0.2.0` / `0e3d69c` | causeway | hard / 202 | victory | 9 / 223 / 173 | 1,834 / 1,835 | 3 次漏怪；Boss 狂暴 tick 1748 |
| `cl-v020-longnight-hard-seed303` | 0.2.0 / `v0.2.0` / `0e3d69c` | longnight | hard / 303 | victory | 9 / 224 / 206 | 2,198 / 2,199 | 3 次漏怪；Boss 狂暴 tick 2067 |
| `cl-v010-ashgate-bug-seed101` | 0.1.0 / `v0.1.0` / `a33e3c8` | ashgate | hard / 101 | victory（缺陷复现） | 12 / 194 / 141 | 1,518 / 1,519 | 49 次叠加减速；131 次无视护甲溅射；Boss 狂暴 tick 1438 |

- 合计：**7,086 tick / 7,090 帧 / 7,090 视频帧 / 147 关键帧**；4 条均为 `git_dirty=false`；运行时长（名义）151.8 / 153.6 / 183.4 / 219.8 s，录制墙钟 151.7 / 153.5 / 183.3 / 219.7 s（10 Hz 实时）。
- 视频：每条为 1024×576、10 fps、`libx264rgb` 无损 RGB MP4；视频帧号 = tick，逐帧哈希与 `frames.jsonl` 一致。视频合计 33,899,920 字节。
- 轨迹目录合计 **175 个文件 = 28 个根文件（4×7） + 147 张关键帧**；60,369,634 字节（约 57.6 MiB，不含源码/文档/证据）。
- 缺陷审计：v0.1.0 为 `stacked_slow_events=49`、`splash_armor_ignoring_hits=131`（预期证据）；v0.2.0 三条均为 0 / 0。
- 每条 `manifest.json` 记录规则快照与 `rules_hash`、Git commit/tag/干净标记、seed、`git_dirty=false`、对齐契约、计数、结果、文件哈希与视频块。

## 3. 工程能运行：复现命令

环境：Python 3.14.0（最低 3.10+，标准库 + Pillow）、Pillow 12.1.1、FFmpeg 8.0.1（录制/视频校验）、Git 2.56.1、Windows 11。人工前端使用随 CPython 的 Tkinter；Tk 8.6。录像/解码需要 ffmpeg，游戏本体与状态校验不需要。

```powershell
# 1) 依赖（唯一 pip 依赖）
python -m pip install -r requirements.txt

# 2) 全部测试：33 个（22 引擎/规则 + 11 端到端/篡改/遗留规则/Tk 自检）
python -m unittest discover -s tests -v

# 3) 全量校验 4 条轨迹：重放 7,086 tick、重渲染 7,090 帧、解码 7,090 视频帧
python scripts/verify_all.py

# 4) 汇总（写 evidence/summary.json + 表）
python scripts/summarize.py

# 5) 单条复核 / 跳过某类检查
python scripts/verify_trajectory.py data/trajectories/cl-v020-causeway-hard-seed202
#   --no-render（不重渲染）、--no-video（不解码 MP4）、--require-clean-git

# 6) 人工游玩（菜单；或 --map/--difficulty/--seed 直接开局）
python scripts/play.py

# 7) 新录一条真实 10 Hz 轨迹（含无损视频）
python scripts/record_run.py --run-id cl-v020-causeway-hard-seed909 --map causeway --difficulty hard --seed 909

# 8) 只扫描（不渲染/不录像；结果 + 两个缺陷审计）
python scripts/scan_seeds.py --map longnight --difficulty hard --seed-start 1 --seed-end 30
```

- 实测：`Ran 33 tests ... OK`（见 `evidence/test-unit.log`）；`verify_all.py` 输出 `ALL OK`（`evidence/verification.json`）；`play.py --selftest` 输出 `SELFTEST OK`（`evidence/ui-selftest.log`）；4 条录制日志在 `evidence/record-*.log`。
- 人工前端：`1–5` 选塔，点击空地建造；点击已有塔后 `U` 升级、`X` 出售；`F` 后点击目标放 Cinderfall；`Space` 提前开波；`P` 暂停；`R` 重开；`M` 回菜单。
- 机器侧仅需 Python + Pillow；`ffmpeg` 不存在时，用 `--no-video`（校验）或 `--no-video` 录制；`--fast` 仅用于开发/测试。
- 详细对齐契约、字段、示例与复核步骤见 `docs/DELIVERY.md`；设计/数值见 `docs/DESIGN.md`；评审见 `docs/PLAYTEST.md`。

## 4. 同类可供量

- **本单：1 套 = 4 条**（3 条 v0.2.0 hard 完整通关 + 1 条 v0.1.0 缺陷复现），加上 1 个可运行工程、2 个规则版本、设计/评审/测试/证据/来源授权。
- **同引擎种子库存**：对 v0.2.0 hard、三张地图各 1–30 seed 做机器扫描，90/90 为 `victory`（`evidence/scan-v020-*-seeds1-30.{log,jsonl}`）。这部分 seed 仍是同规则/同地图/同 `CinderBot/1`，只改变 HP/速度抖动；不等于 90 个不同的玩法样本，也不代表人类难度。
- **同引擎追加（同规则、同 `CinderBot/1`、同地图/难度，换 seed）**：单条实时录制墙钟实测 151.7–219.7 s（10 Hz + 无损编码）；4 条全量校验实测 131.3 s（重放 + 7,090 帧重渲染 + 7,090 帧视频解码，约 33 s/条）；按"录制 + 校验 + 打包/抽检"保守估约 **10–15 条/小时**（单线程；未做批量连续实测；建议以 20 条为一批试产）。追加只改变 seed 带来的 HP ±8% / 速度 ±4% 抖动，不新增玩法、地图或策略。
- **可扩展方向（需另估）**：新地图/新波次/新塔/新机器人策略、normal/nightmare 档轨迹、更多缺陷复现/修复对照、额外语言文档。它们是新的规则/内容工作量，不在本单现货内。
- **不在本单范围**：真人玩家招募/真人试玩评分/语音解说/成片剪辑；商业引擎或第三方 IP 素材；移动端/主机移植；联网/排行榜/账号/内购；音频/配乐；GPL/其他非本包许可的第三方内容。轨迹是确定性自动玩家，不是人类样本。

## 5. 依赖、修改边界与已知边界

- 交付范围：本包已建成的源码/工具/测试/文档、3 条 v0.2.0 hard 轨迹、1 条 v0.1.0 缺陷复现、评审、校验证据；范围内 1 轮客观缺陷/格式修订（不扩规则、不增地图/塔/轨迹数量）。
- 依赖：Python 3.10+（实测 3.14.0）、Pillow ≥ 10.1（实测 12.1.1，MIT-CMU）、Git（仅溯源）、FFmpeg 8.0.1（仅录制/视频校验）、Tkinter 8.6（人工前端，随 CPython）。无网络、数据库、付费素材、云服务、GPU 依赖。
- 边界：自动玩家不是真人；没有音频/配音/字幕/过场；没有真人难度校准或"最优策略"声称；渲染/视频像素哈希在 Python 3.14.0 + Pillow 12.1.1 + Windows 11 + FFmpeg 8.0.1 下记录，换环境先用 `--no-render --no-video`；没有跨平台/Linux/macOS 渲染哈希复验；未做 >2,200 tick 长稳、故障注入或安全测试；未验证人类通关率。Tk 人工前端通过 `--selftest`（建造 + 6 tick + 图像回调）验证可启动/可推进，未做完整人工通关、多分辨率或多语言实测。完整边界见 `docs/PLAYTEST.md` §6 与 `docs/DESIGN.md` §8。
- 版本历史：`v0.1.0`（含两个规则缺陷的基线）、`v0.2.0`（修复 + 校验/测试/前端/文档）；`docs/CHANGELOG.md`。

## 6. 目录

```
project/
├─ README.md                    本文件
├─ LICENSE / CONTENT-LICENSE.md  MIT（代码）/ CC BY 4.0（内容）
├─ THIRD_PARTY_NOTICES.md        第三方运行时/工具说明
├─ LICENSES/CC-BY-4.0.txt        完整 CC BY 4.0 文本
├─ requirements.txt / requirements-lock.txt
├─ docs/
│  ├─ DESIGN.md                  规则、数值、确定性、机器人、边界
│  ├─ DELIVERY.md                交付结构、字段、对齐契约、示例、校验
│  ├─ SOURCES.md                 来源、版本、授权、合规清单
│  ├─ PLAYTEST.md                内部试玩评审（BUG-001/002、观察、边界）
│  └─ CHANGELOG.md
├─ src/cinderlight/              sim.py, bots.py, render.py, recorder.py
├─ scripts/                      record_run, verify_trajectory, verify_all,
│                                summarize, scan_seeds, play
├─ tests/                        test_engine.py (22), test_pipeline.py (11)
├─ data/trajectories/            4 条轨迹（每条约 12–19 MB，含视频/关键帧）
└─ evidence/                     verification.json, summary.json, logs,
                                 per-run verify-*.json, environment.txt
```

**来源与授权摘要**：代码本单原创、MIT；文档/评审/帧/视频/轨迹/数据本单原创、CC BY 4.0（明确允许 AI 训练/评测、改写加工、再分发与商业使用；署名建议见 `docs/SOURCES.md`）。运行时仅 Pillow 及内置 Aileron 字体；无第三方游戏素材、真实数据、凭证或个人信息。完整清单见 `docs/SOURCES.md`。公开仓库：<https://github.com/laisy25/clawhunt-16699-cinderlight>。
