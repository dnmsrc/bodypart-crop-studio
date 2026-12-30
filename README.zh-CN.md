# Bodypart Crop Studio

**识别人体外部部位 → 生成指定尺寸的特写候选 → 在本地网页中批量审批 → 导出无损 PNG 数据集。**

[English](README.md) | 简体中文

Bodypart Crop Studio 是一个可由 AI 通过命令行 / JSON API 控制，同时保留人类审批环节的图片/视频数据集裁切工具。它使用 MediaPipe 人体关键点定位外部可见部位（面部特征、颈、躯干、四肢、手足及左右侧细分部位），自动选出质量最高的候选裁切，在浏览器里批量保留 / 删除，最后只导出被保留的候选为无损 PNG，并生成可追溯的 `manifest.jsonl`。

## 功能

- **覆盖外部人体部位**：面部、头部、眼/眉/颊/鼻/嘴/下颌/耳、颈、肩、躯干、双臂与双手、双腿与双脚，并支持左右侧和关节细分目标。内脏等不可见结构留待后续版本。
- **图片与视频**：支持单文件、多个文件和目录；视频按 `--every` 指定帧间隔采样，`--max-scan-frames` 限制每个视频最多扫描帧数。
- **指定输出分辨率**：`--size 512` 或 `--size 768x1024`。如果源画面中目标区域不足目标像素，会标记为 **需放大（upscaled）**，可用 `--native-only` 在导出时跳过。
- **无损导出**：扫描阶段就把选中的原生像素裁切保存为 PNG；导出阶段从该 PNG 生成最终结果，不再从压缩视频重新解码。原生裁切尺寸与目标尺寸一致时，导出像素与源画面裁切逐像素相同；最终输出一律 PNG（无 JPEG 有损压缩）。
- **批量审批界面**：按状态 / 部位筛选、搜索、多选、全选当前、保留 / 删除 / 恢复待审；`K` / `D` / `U` / `A` 快捷键；详情弹窗同时展示裁切结果和原画面中的检测框 / 裁切框。
- **AI 控制**：CLI 支持 `--json`；本地 HTTP JSON API；候选 ID 和状态持久化。
- **无需 GPU**：MediaPipe 在 CPU 上运行；网页服务只用 Python 标准库。
- **零前端构建**：原生 HTML/CSS/JS，无 CDN、无 Node 构建步骤。

> 说明：本工具 v1 只检测**外部可见的身体部位**，不检测内脏、血管等不可见结构。躯干/背部/腹部等框为骨骼关键点近似，不等于皮肤分割掩码。左右手标签来自 MediaPipe 的 handedness 估计，可能受镜像画面影响。

## 安装

要求 Python 3.10–3.12，并且 **Python 虚拟环境路径只包含 ASCII 字符**（MediaPipe 原生库在部分平台无法从含中文等非 ASCII 路径加载内置模型文件）。输入/输出媒体文件路径可以包含中文。

```bash
git clone https://github.com/dnmsrc/bodypart-crop-studio.git
cd bodypart-crop-studio

python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -e ".[dev]"
```

MediaPipe 固定为 `0.10.21`：后续 0.10.3x 版本移除了本工具使用的 `mp.solutions` API；升级到 Tasks API 已列入路线图。

## 快速开始

### 1. 扫描

```bash
bodypart-crop scan \
  -i /path/to/video.mp4 \
  -i /path/to/photos/ \
  --recursive \
  --targets face,eyes,nose,hands,upper_body \
  --size 512x512 \
  --every 15 \
  --max-candidates 24
```

常用参数：

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--targets` | `face` | 目标部位，逗号分隔 |
| `--size` | `512` | 输出尺寸：`512` 或 `768x1024` |
| `--every` | `15` | 每隔多少视频帧扫描一次 |
| `--max-scan-frames` | `240` | 每个视频最多采样多少帧 |
| `--max-candidates` | `24` | 每个输入、每个目标最多保留多少候选 |
| `--margin` | 按部位默认 | 四周扩展边距比例；不填用各部位默认值 |
| `--no-upscale` | 关闭 | 源像素不足目标尺寸的候选直接跳过 |
| `--work-dir` | `.bodypart_crop` | 任务状态目录（也可用环境变量 `BODYPART_CROP_HOME`） |
| `--json` | 关闭 | 输出机器可读 JSON |

每个任务目录包含：

```
<job-dir>/
  job.json            # 扫描进度、配置、计数
  candidates.json     # 候选元数据与审批状态
  crops/              # 原生像素裁切 PNG（无损）
  previews/           # 网页用 JPEG 预览
  contexts/           # 带检测框 / 裁切框的原画面缩略图
```

### 2. 人工审批

```bash
bodypart-crop serve --open --work-dir .bodypart_crop
# -> http://127.0.0.1:8765/
```

- 点击卡片或复选框选择；点击缩略图打开详情（裁剪预览 + 原画面定位框）。
- 多选后点击 **保留所选 / 删除所选 / 恢复待审**，或按 `K` / `D` / `U`。
- `A` 全选/取消当前筛选下的候选，`Esc` 清除选择或关闭弹窗。
- 顶部「需放大」筛出源像素不足的候选。
- 点击「导出 PNG」导出所有状态为 `keep` 的候选。

### 3. 导出

```bash
bodypart-crop decide --job <job-id> --ids c0001,c0002 --set keep --json
bodypart-crop export --job <job-id> --out exports/my-dataset --json
```

导出文件为无损 PNG，文件名包含 job、目标部位、标签、帧号、来源名；重名时追加候选 ID。`manifest.jsonl` 记录来源、帧号/时间、bbox、裁切框、原生尺寸、输出尺寸、是否放大、分数、标记和 SHA-256。

只导出不需要放大的候选：

```bash
bodypart-crop export --job <job-id> --out exports/native-only --native-only
```

## 支持的目标部位

仅限外部可见部位；内脏、血管等不可见结构不在 v1 范围内。

**头部 / 面部**

`face`、`head`、`forehead`、`eyebrows`、`left_eyebrow`、`right_eyebrow`、`eyes`、`left_eye`、`right_eye`、`cheeks`、`left_cheek`、`right_cheek`、`nose`、`mouth`、`chin`、`jaw`、`ears`、`left_ear`、`right_ear`

**颈部 / 躯干**

`neck`、`shoulders`、`chest`、`abdomen`、`back`、`waist`、`hips`、`pelvis`、`buttocks`、`armpits`、`torso`、`upper_body`、`body`

**手臂 / 手**

`arms`、`left_arm`、`right_arm`、`upper_arm`、`left_upper_arm`、`right_upper_arm`、`forearms`、`left_forearm`、`right_forearm`、`elbows`、`left_elbow`、`right_elbow`、`wrists`、`left_wrist`、`right_wrist`、`hands`、`left_hand`、`right_hand`、`palms`、`left_palm`、`right_palm`、`fingers`、`left_fingers`、`right_fingers`、`thumbs`、`left_thumb`、`right_thumb`

**腿 / 脚**

`legs`、`left_leg`、`right_leg`、`thighs`、`left_thigh`、`right_thigh`、`knees`、`left_knee`、`right_knee`、`calves`、`left_calf`、`right_calf`、`shins`、`left_shin`、`right_shin`、`ankles`、`left_ankle`、`right_ankle`、`feet`、`left_foot`、`right_foot`、`toes`、`left_toes`、`right_toes`、`heels`、`left_heel`、`right_heel`、`soles`、`left_sole`、`right_sole`

注意：

- 脸部、眼、眉、颊、鼻、嘴、下巴、下颌来自 Face Mesh；耳朵框由脸侧轮廓近似估计。
- 躯干/四肢来自 Pose 关键点，关键点可见度不足时不会生成候选。
- 躯干、背部、腹部、腰部、髋部、臀部、腋窝框为**骨骼关键点近似**：定位的是骨架，不是精确皮肤分割掩码；后续可接入专用分割后端。
- 左右手来自 MediaPipe handedness 估计，镜像画面可能左右相反。
- 每帧只分析一个主要人脸/人体（手最多两只），以控制 CPU 扫描耗时；多人检测可作为后续可插拔后端扩展。
- **分辨率受源画面限制**：1080p 视频里只有 140px 宽的脸，无法无损变成 512px；工具会标记 `upscaled: true`，建议在审批界面中筛掉或改拍更近/更高清素材。想要真正的 512px 面部细节，需要源画面本身提供足够像素。

### v1 暂不包含

内脏、血管、脑、心、肝、肺、肠道等不可见结构留待后续版本。MediaPipe 关键点不能可靠定位的细小或纯表面结构（例如牙齿、舌头、指甲、睫毛、头皮/头发、精确皮肤分割轮廓）也暂不作为独立目标。后续可按 `docs/architecture.md` 中的 analyzer 接口接入专用医学分割后端。

## AI / 自动化控制

### CLI

```bash
bodypart-crop jobs --json
bodypart-crop candidates --job <job-id> --status pending --target face --json
bodypart-crop candidates --job <job-id> --upscaled no --json

bodypart-crop decide --job <job-id> --ids c0001,c0002 --set delete --json
bodypart-crop decide --job <job-id> --all --filter-status pending --target eyes --set keep --json
bodypart-crop decide --job <job-id> --all --search clip --set pending --json

bodypart-crop export --job <job-id> --out exports/<job-id> --native-only --json
bodypart-crop doctor --json
```

### HTTP API

启动 `bodypart-crop serve --port 8765`（只监听 `127.0.0.1`）：

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/health` | 运行时与 MediaPipe/OpenCV/NumPy 版本 |
| `GET` | `/api/jobs` | 任务列表与计数 |
| `GET` | `/api/jobs/<id>` | 任务状态、进度、计数 |
| `GET` | `/api/jobs/<id>/candidates?status=&target=&upscaled=&q=` | 候选列表（可筛选） |
| `GET` | `/api/jobs/<id>/candidates/<cid>/preview` | JPEG 预览 |
| `GET` | `/api/jobs/<id>/candidates/<cid>/context` | JPEG 原画面+框 |
| `GET` | `/api/jobs/<id>/candidates/<cid>/native` | 原生裁切 PNG |
| `POST` | `/api/scan` | 启动后台扫描 |
| `POST` | `/api/jobs/<id>/decisions` | `{ids:[...], status:"keep"}` 或 `{all:true, filter_status?, target?, search?, status}` |
| `POST` | `/api/jobs/<id>/export` | `{out_dir?, native_only?}` |

示例：

```bash
curl -X POST http://127.0.0.1:8765/api/scan \
  -H 'Content-Type: application/json' \
  -d '{
    "inputs": ["/data/clips"],
    "recursive": true,
    "targets": ["face", "upper_body"],
    "size": "512x512",
    "every": 15,
    "max_candidates": 16,
    "allow_upscale": true
  }'
```

之后轮询 `GET /api/jobs/<id>` 直到 `completed` / `failed`，再用审批界面或 API 批量设置状态并导出。

## 无损的实现方式

1. 视频按源解码像素读取帧。
2. 检测框按部位默认边距扩展，并调整到目标宽高比。
3. 原生像素裁切立即编码为 PNG 存入 `crops/`（不经过 JPEG）。
4. 导出时仅在尺寸不一致时重采样：
   - 原生裁切大于目标：Lanczos 缩小后存 PNG；
   - 原生裁切等于目标：不重采样，逐像素一致；
   - 原生裁切小于目标：Lanczos 放大并标记 `upscaled: true`，可用 `--native-only` 跳过。
5. 最终文件全部为 PNG（`compress_level=6`）；预览 JPEG 只用于网页，不参与导出。

## 开发与测试

```bash
pip install -e ".[dev]"
pytest
node --check src/bodypart_crop/static/app.js
```

单元测试使用确定性的假检测器，不需要模型或网络。CPU 集成检查：

```bash
bodypart-crop scan -i path/to/image.jpg --targets face,eyes --size 512 --work-dir /tmp/crop-test
bodypart-crop serve --work-dir /tmp/crop-test --open
```

更多文档见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [docs/architecture.md](docs/architecture.md)。

## 常见问题

- **`FileNotFoundError: ...mediapipe/modules/...`**：Python 环境装在含非 ASCII 字符的路径下。请在纯 ASCII 路径（例如 `C:\venvs\crop`）重建虚拟环境；媒体文件路径仍可含中文。
- **`module 'mediapipe' has no attribute 'solutions'`**：安装了 MediaPipe 0.10.3x 或 1.x。重新安装：`pip install mediapipe==0.10.21`。
- **无法打开视频**：OpenCV 不支持该编码，先转码为 H.264/MP4。
- **扫描很慢**：增大 `--every`、降低 `--max-scan-frames`，或只扫描需要的 `--targets`；只扫 `face` 比同时启用 pose + hands 快很多。

## License

[MIT](LICENSE) © 2026 dnmsrc