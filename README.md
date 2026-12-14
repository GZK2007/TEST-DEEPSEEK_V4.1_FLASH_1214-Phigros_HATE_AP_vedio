# ハテ AT Lv.17 — 程序化手元演示（2560×1440 / 30fps / 175s）

## 成片

- 成片：`output/hate_AT_handcam_2560x1440_30fps.mp4`
- 规格：2560×1440，30 fps，5250 帧，175.0 s；H.264 + AAC 48 kHz stereo；保留参考视频完整音轨。
- 画面：固定垂直俯拍桌面；参考视频整帧作为平板屏幕，按 4:3 原始比例（1440×1080 → 1268×951，scale 0.880555…）居中放在 `(646, 27)`，不裁剪、不拉伸。平板边框、桌面、前臂、手掌、十指、接触光效均为代码程序化 2D 绘制，未使用生成式模型或生成式素材。
- 动作按 30 fps 帧号与源视频对齐，全部 1397 个音符（Tap 1016 / Drag 234 / Hold 109 / Flick 38）在各自判定帧命中。

## 交付内容

| 文件 | 说明 |
| --- | --- |
| `output/hate_AT_handcam_2560x1440_30fps.mp4` | 完整成片 |
| `output/note_timeline.json` | 全部 1397 个音符的判定帧/时间、接触区间、左右手与手指、游戏内与最终画面落点、轨迹路径、override 与噪域标记 |
| `output/self_check_report.md` | 规格、逐项校验结果、已知问题 |
| `output/preview_contact_sheet.jpg` | 成片 8 帧预览拼图 |
| `README.md` | 本文档：结构、复现方式 |
| `tools/` | 手部模型、编排、动画构建、校验、时间轴与渲染脚本 |
| `analysis/` | 谱面解码数据、目标点、指法、最终动画、噪域数据、校验 JSON、构建日志 |
| `source/` | 1440×1080 / 30 fps / 175 s 参考视频与音频源 |

## 目录与流程

```
source/[Phigros谱面演示] ハテ  AT.mp4   参考视频
analysis/chart_dump.json                coo.wasm 解码的谱面数据（1397 notes）
analysis/note_targets.json              逐音符判定点与接触路径（1440×1080 游戏坐标）
analysis/choreo_overrides.json           85 个判定点 override
analysis/choreography.json               最终手指分配（choreography_v19）
analysis/hand_animation.npz              最终逐帧手掌、10 指尖、接触状态
analysis/hand_animation_meta.json        最终动画统计
output/note_timeline.json                全片时间轴
```

最终动画的处理顺序：

1. `tools/parse_phc.py` 解码 PHC 并用 `analysis/coo.wasm` 采样音符/判定线轨迹，得到 `analysis/chart_dump.json`。
2. `tools/build_targets.py` 生成 `analysis/note_targets.json`，对噪域/判定线可达点进行目标点处理。
3. `tools/plan_choreography.py` 使用 `tools/hand_model.py` 的手掌 IK/可达域和 `analysis/choreo_fingers.json` 的 807–816 固定指法，生成指法（`analysis/choreography_v19.json`）。
4. `tools/build_hand_animation.py` 生成逐帧手掌/指尖动画：手掌在活跃帧求解并平滑投影，手指在接触区间落在判定目标上，空闲/过渡段做径向插值、抬起、收回与伸展。
5. `tools/make_timeline.py` 写出 `output/note_timeline.json`；`tools/check_animation.py` 独立校验接触帧、指法冲突与落点误差，写 `analysis/verification_checks.json`。
6. `tools/render_video.py` 按帧读取 `analysis/hand_animation.npz`，绘制场景与手部并交给 ffmpeg；`tools/render_all.py` 并行渲染 6 个 chunk、无损拼接并封装原音频。

## 复现

环境：Windows；Python 3.11+（numpy、Pillow；`tools/pylibs` 内有 `opencv-python-headless`）；`tools/ffmpeg.exe`（libx264 + AAC）。脚本均从本目录以相对路径运行。

```powershell
# 1) 重新生成时间轴和独立校验（读取当前 analysis/hand_animation.npz）
python tools\make_timeline.py
python tools\check_animation.py

# 2) 可选：从最终指法重建手部动画（会覆盖最终 npz/meta）
python tools\build_hand_animation.py --choreo analysis\choreography.json

# 3) 完整重新渲染（先按 chunk 并行，再拼接封装）
$env:PYTHONPATH = "$PWD\tools\pylibs"
python tools\render_all.py --workers 6 --crf 17 --preset fast --force
```

快速预览单帧：

```powershell
$env:PYTHONPATH = "$PWD\tools\pylibs"
python tools\render_video.py --frames 0,163,620,3179 --preview-dir analysis\preview
```

说明：

- 渲染脚本内部使用 `tools/ffmpeg.exe` 的绝对路径，输出不带声道的中间 chunk；`render_all.py` 最后将 `analysis/source_audio.wav` 以 AAC 320 kbps 封装进成片。
- 源音频为 PCM 16-bit / 48 kHz / stereo，174.997 s；视频 175.0 s（5250 帧），按 t=frame/30 对齐。
- 逐帧动画数据：`palm` (5250,2,2)、`tips` (5250,10,2)、`heights`、`contact`、`contact_note`；坐标均为 2560×1440 最终画面像素。
- 音游画面使用参考视频整帧；不另行自绘游戏 UI。

## 已知问题

完整清单与数字见 `output/self_check_report.md`。简要而言：

1. 接触命中点在活跃噪域内的帧只有 4 帧，且均落在有音符存在的 Hold 上（符合“该区域没有音符时不得触碰”的例外）；但空闲/过渡指尖没有做完整噪域避障，`analysis/hand_animation_meta.json` 统计到 6753 个非接触指尖采样点落在活跃噪域（2117 帧）。
2. 极密指法/换指处仍有 35 处指尖帧间位移超过 100 px（最大 129.69 px/帧）；密集同点音符（如 f3175–3181、f3363）存在手指视觉重叠。
3. 85 个音符使用显式 override，另有若干为避开噪域/保证可达而沿垂直判定或 Hold 线平移了判定点；因此按官方判定规则动作合法，但不保证手指与源视频中音符图形逐像素重合。
4. 手部为程序化风格化 2D 绘制（非写实 3D），手指由锥形胶囊、指甲、关节褶线与掌部形状构成。
