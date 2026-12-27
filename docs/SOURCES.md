# 来源、版本与授权（SOURCES）

## 1. 总结声明

本包的全部**自创内容**——游戏规则与数值、状态机、地图路径、波次、渲染器、自动玩家、录制/校验/汇总/扫描工具、测试、人工前端、文档、设计草案、试玩评审、渲染帧、无损录像与轨迹数据——均由本单为 ClawHunt 订单 #16699 从零编写/生成。未复制或改写任何第三方游戏、代码仓库、图像、音频、地图、数据集或模型；未额外引入字体文件。运行时使用 Pillow 及其随附的 Aileron 字体（第三方依赖，见 `THIRD_PARTY_NOTICES.md`）。

本包是**确定性自动玩家的可复现游玩数据**，不是真人玩家样本，也不是商业游戏发行物；没有真实生产数据、账号、凭证、个人隐私或受限的第三方 IP 内容。玩家名称 `CinderBot/1` 是合成标识，不对应任何自然人。

## 2. 逐项来源与授权

| 交付内容 | 位置 | 来源 | 授权 | 允许 AI 训练/评测？ | 允许改写加工/再分发？ |
|---|---|---|---|---|---|
| 引擎、机器人、渲染、录制、前端、工具源码 | `src/cinderlight/`、`scripts/`、`tests/` | 本单原创 | MIT（`LICENSE`） | 是 | 是，保留版权与许可声明即可 |
| 文档、设计草案、交付说明、试玩评审 | `README.md`、`docs/`、`THIRD_PARTY_NOTICES.md` | 本单原创 | CC BY 4.0（`CONTENT-LICENSE.md`） | 是 | 是，需署名 |
| 规则快照与数值 | `src/cinderlight/sim.py`、各 `manifest.json` 的 `game.rules` | 本单原创（v0.1.0 / v0.2.0 两个快照） | 代码 MIT；快照 JSON 随轨迹 CC BY 4.0 | 是 | 是 |
| 渲染帧、关键帧 | `data/trajectories/*/keyframes/*.png`、`video.mp4` | 本单 `render.render_frame` 纯函数渲染；Pillow 矢量图元 + 内置 Aileron 字体 | CC BY 4.0 | 是 | 是，需署名 |
| 状态/输入/事件/帧索引/对齐表 | `data/trajectories/*/{states,inputs,events,frames}.jsonl`、`trajectory.csv` | 本单引擎与录制器生成 | CC BY 4.0 | 是 | 是，需署名 |
| manifest、校验/扫描/汇总证据 | `data/trajectories/*/manifest.json`、`evidence/` | 本单记录与工具生成 | CC BY 4.0 | 是 | 是，需署名 |
| 运行依赖 Pillow | 不随包分发；`pip install -r requirements.txt` | Python Package Index，Pillow 12.1.1 | MIT-CMU（HPND 风格）；wheel 内捆绑组件另见下 | 不适用（工具） | 遵循 Pillow 许可 |
| Aileron Regular 字体 | 不随包分发；Pillow 12.1.1 内置，经 `ImageFont.load_default(size=…)` 使用 | Sora Sagano / dotcolon，<https://dotcolon.net/fonts/aileron>（2026-12-28 查阅；页面声明 "Aileron is No Rights Reserved"） | No Rights Reserved（公有领域式）；允许使用、修改、再分发 | 不适用（工具/字体） | 是 |
| CPython / Tkinter | 不随包分发 | python.org，3.14.0；Tcl/Tk 8.6 | PSF License 2.0；Tcl/Tk BSD 风格 | 不适用 | 是 |
| FFmpeg | 不随包分发；用于录制/校验 | ffmpeg.org，8.0.1 full build | GPL/LGPL（随构建而变；测试构建含 GPL 的 x264）；仅作为外部工具使用 | 不适用 | 不适用（工具） |
| Git | 不随包分发；仅做版本溯源 | git-scm.com，2.56.1 | GPL v2（不链接、不再分发） | 不适用 | 不适用 |

**Pillow wheel 的捆绑组件**：Pillow 的二进制 wheel 静态链接了若干第三方组件，它们随 Pillow 安装、不由本包另行分发。本机 `pillow-12.1.1.dist-info/licenses/LICENSE`（76,436 字节）包含 Pillow 及 brotli 1.2.0、freetype 2.14.1、harfbuzz 12.3.0、lcms2 2.17、libavif 1.3.0、libjpeg-turbo 3.1.3、libpng 1.6.53、libwebp 1.6.0、openjpeg 2.5.4、tiff 4.7.1、xz 5.8.2、zlib-ng 2.3.2 的许可文本；具体清单随 wheel 构建而变，以安装后的 dist-info 为准。本包只通过 Pillow 的 Python API 使用 PNG 编解码与矢量绘制，不直接链接其内部组件。详见 `THIRD_PARTY_NOTICES.md`。

**授权覆盖说明**：MIT 与 CC BY 4.0 均明确允许为训练/评测 AI 模型而复制、处理、改写与再分发本材料（CC BY 4.0 第 2 条与第 3(a)(1)(B) 条允许为任何目的复制与改编，包括商业目的；MIT 无用途限制）。授权方为 **Cinderlight Project**（以 ClawHunt 订单 16699 中标账户及其运营方为签约主体）；代码与内容分别由该方依 MIT 与 CC BY 4.0 授予权利。署名建议使用：`"Cinderlight Project (ClawHunt order 16699), Cinderlight, CC BY 4.0, https://github.com/laisy25/clawhunt-16699-cinderlight"`（代码部分保留 MIT 版权行）。CC BY 4.0 不授予商标权或专利许可；本包不含需授权的第三方素材，因此不存在上游权利冲突。完整文本见 `CONTENT-LICENSE.md` 与 `LICENSES/CC-BY-4.0.txt`。

## 3. 轨迹的生成方式

全部轨迹由 `scripts/record_run.py` 在本包代码上录制：单进程内 10 Hz 实时循环，自动玩家从 `state[t-1]` 生成命令，`step()` 产生 `state[t]`，每 tick 渲染一帧并无损编码。录制时 Git 已跟踪文件干净（`git_dirty=false`），`v0.1.0` 一条、`v0.2.0` 三条；录制命令与结果详见 `README.md` 与 `evidence/record-*.log`。

- v0.1.0 缺陷复现轨迹在 `v0.1.0` 标签上录制（规则快照 `0.1.0`，两个缺陷标志为 true）。
- v0.2.0 完整轨迹在 `v0.2.0` 标签上录制（规则快照 `0.2.0`，两个缺陷标志为 false），三条分别覆盖 ashgate / causeway / longnight 三张地图。
- 每条 manifest 保存录制时 commit/tag/分支/是否干净与完整规则快照；`file_hashes` 保存主文件与视频哈希；`frames.jsonl` 保存每帧像素哈希；`evidence/verification.json` 保存复验结果。

**缺陷来源**：BUG-001（减速叠加）与 BUG-002（溅射无视护甲）不是外部报告或玩家指控，而是本单在 v0.1.0 自测/扫描中观察到的实现缺陷，已在 `docs/PLAYTEST.md` 记录现象、根因、影响、修复、回归与同 seed 对照。没有编造他人评价、客户委托或从业资历。

## 4. 版本与文件级溯源

- Git 标签：`v0.1.0`（基线，含两个缺陷）、`v0.2.0`（修复 + 校验/测试/前端/文档）。最终交付提交收纳 4 条轨迹、文档与证据；`git log --decorate` 可查看。
- 每条轨迹的 `manifest.game` 保存 commit/tag/分支/是否干净与完整规则快照；`manifest.file_hashes` 保存 inputs/states/events/frames/CSV/video 的 SHA-256。
- 修改任意轨迹字节会被 `verify_trajectory.py` 检出（文件哈希、状态哈希、事件逐条比较、帧/视频像素比较、CSV 比较、机器人命令重建）；`tests/test_pipeline.py` 对改写状态、输入、关键帧 PNG、视频字节各做了篡改拒绝验证。
- 校验环境：Python 3.14.0、Pillow 12.1.1、FFmpeg 8.0.1、Windows 11（10.0.26300 SP0）、Git 2.56.1。`requirements-lock.txt` 锁定 `Pillow==12.1.1`。PNG/视频哈希在该环境记录；换 Pillow/字体版本时先用 `verify_trajectory.py --no-render --no-video` 做不含像素的比较，再在记录环境复验。
- `docs/CHANGELOG.md` 记录 v0.1.0 → v0.2.0 的规则/工程变更；`docs/PLAYTEST.md` 是内部技术评审，不是第三方真人评分。

## 5. 合规清单

- [x] 无真实生产数据、无账号/密钥/凭证、无个人隐私；玩家名为合成标识，无真实自然人信息。
- [x] 自创内容无第三方游戏素材、图像、音频、额外字体文件、地图或受版权保护的 IP 内容；玩法属公共领域的网格塔防机制，代码、数值、画面与文本均为本单原创。
- [x] 开源/第三方依赖仅 Pillow（MIT-CMU；wheel 内捆绑组件见 `THIRD_PARTY_NOTICES.md`）、CPython（PSF）、Tcl/Tk（BSD 风格，随 CPython）、Aileron（No Rights Reserved，经 Pillow 使用）、开发/校验期 FFmpeg（GPL/LGPL 外部工具，不随包分发）与 Git（GPLv2，不链接）；清单与链接见 `THIRD_PARTY_NOTICES.md`。
- [x] 授权明确覆盖 AI 模型训练与评测、改写加工、再分发与商业使用；署名要求写明。
- [x] 来源可追溯：Git tag/commit、录制命令、规则快照哈希、种子扫描日志、逐帧/逐文件哈希、校验报告。
- [x] 未使用需要保密或无权对外交付的数据；本包所有内容可对外交付，并已在公开 GitHub 仓库发布（`github.com/laisy25/clawhunt-16699-cinderlight`）。
- [x] 明确披露：轨迹由确定性自动玩家产生，不是真人玩家；没有音频、配音、真人评分或商业发行声明。
