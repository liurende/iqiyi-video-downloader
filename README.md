# iQiyi 视频下载器

从爱奇艺 (iQiyi) 平台下载视频并提取音频，支持进度条显示、免重编码流复制、MP4 转 MP3 等功能。

## 功能

- **视频下载**：通过爱奇艺内部 API 获取 HLS (m3u8) 流地址，直接下载最高画质
- **流复制**：使用 `-c copy` 复制原始音视频流，不重新编码，保证画质无损且速度极快（可达 35x 实时速度）
- **进度显示**：实时显示下载进度条、速度、文件大小、预计剩余时间
- **音频提取**：从下载的 MP4 中提取音频并转为 MP3 格式

## 依赖

| 工具 | 用途 | 安装方式 |
|------|------|----------|
| [FFmpeg](https://ffmpeg.org/) | 视频下载、流复制、音频提取 | `winget install Gyan.FFmpeg.Essentials` |
| [Python 3.9+](https://www.python.org/) | 运行下载脚本 | `winget install Python.Python.3` |

> **注意**：本项目无需安装任何第三方 Python 包，仅使用标准库（`urllib`、`hashlib`、`json` 等）。

## 快速开始

### 1. 下载视频

```bash
python fetch_and_download.py
```

脚本执行三个步骤：
1. **获取流地址** — 调用爱奇艺缓存 API，获取带签名的 m3u8 播放列表地址
2. **下载视频** — 通过 ffmpeg 流复制下载，实时显示进度条
3. **完成确认** — 打印文件大小和下载耗时

输出示例：

```
=================================================================
  iQiyi 视频下载器
=================================================================

[1/3] 获取视频流地址...
  [OK] 画质: vd=4 | 分辨率: 960x720 | 码率: fsc=170
  [OK] 时长: 8h56m48s (9.0 小时)

[2/3] 开始下载 (ffmpeg 流复制, 不重新编码)...

  [########################################] 100.0% | 8h56m48s/8h56m48s | 3.00GB | speed=29.3x | ETA: 0m00s

[3/3] [OK] 下载完成!
  文件: C:\Users\LENOVO\Desktop\视频下载\iqiyi_video.mp4
  大小: 3074.6 MB
  耗时: 18m29s
```

### 2. 提取音频为 MP3

```bash
ffmpeg -i iqiyi_video.mp4 -vn -c:a libmp3lame -q:a 2 iqiyi_video.mp3
```

参数说明：
- `-vn` — 丢弃视频流
- `-c:a libmp3lame` — 使用 MP3 编码器
- `-q:a 2` — VBR 质量等级（0=最高，2=高质量 ~190kbps，5=中等）

## 配置

编辑 `fetch_and_download.py` 顶部的配置变量：

```python
TVID = '7922685809'     # 爱奇艺视频 ID (tvid)
VID = '7922685809'      # 视频 ID (vid，通常与 tvid 相同)
OUTPUT = r'...\iqiyi_video.mp4'   # 输出文件路径
FFMPEG = r'...\ffmpeg.exe'        # ffmpeg 可执行文件路径
```

## 如何获取 TVID/VID

### 方法一：从 URL 提取

打开爱奇艺视频页面，URL 中包含 `tvid` 参数：

```
https://www.iqiyi.com/w_19ru1ecgf1.html  → 需进一步通过 API 查询 tvid
https://www.iqiyi.com/v_19ru1ecgf1.html  → v_ 后的部分可映射到 tvid
```

### 方法二：使用辅助脚本

项目中提供了两个基于 Selenium 的辅助脚本：

- **`extract_iqiyi.py`** — 用 Selenium 打开爱奇艺页面，从 `window.playbackPageStageStatus` 中读取 `tvid` 和 `vid`
- **`capture_stream.py`** — 监控网络请求，捕获视频相关 API 调用和 m3u8 地址

```bash
# 需要安装 Selenium 和 Edge WebDriver
pip install selenium
python extract_iqiyi.py
```

## 项目结构

```
├── fetch_and_download.py   # 【主脚本】下载视频，带进度条
├── extract_iqiyi.py         # Selenium 辅助：从页面提取 tvid/vid
├── capture_stream.py        # Selenium 辅助：监控网络请求捕获流地址
├── download_video.py         # 早期尝试：逐个下载 TS 分片拼接（已弃用）
├── iqiyi_video.mp4          # 下载完成的视频文件
├── iqiyi_video.mp3          # 提取的音频文件
└── README.md                # 本文件
```

## 技术原理

### 爱奇艺 HLS 流获取流程

```
用户浏览器                         爱奇艺 CDN
    │                                  │
    ├──► GET cache.m.iqiyi.com/tmts/   │
    │    参数: tvid, vid, t, sc, src    │
    │                                  │
    │  ◄── JSON 响应，包含 vidl 数组     │
    │      每个元素有 m3utx (m3u8地址)    │
    │      vd=画质等级, fsc=码率         │
    │                                  │
    ├──► GET m3u8 播放列表              │
    │                                  │
    │  ◄── TS 分片 URL 列表             │
    │                                  │
    ├──► ffmpeg 批量下载 TS 分片         │
    │     -c copy 流复制 → MP4          │
    │                                  │
    └──── 完成 ✓                        │
```

### 签名算法

```python
t = int(time.time() * 1000)           # 当前毫秒时间戳
sc = md5(str(t) + KEY + VID)          # 签名 = md5(时间戳 + 密钥 + 视频ID)
```

`KEY` 和 `SRC` 值硬编码在脚本中，来自爱奇艺移动端 App 的逆向分析。

### 画质等级 (vd)

| vd | 分辨率 | 说明 |
|----|--------|------|
| 1 | 360p | 低清 |
| 2 | 480p | 标清 |
| 4 | 720p | 高清 |
| 17 | 720p | 高清 (H.265) |
| 5 | 1080p | 超清 (VIP) |

脚本默认选择最高画质的非 H.265 格式（兼容性最好）。

## 已知问题

### moov atom 缺失

**现象**：下载的 MP4 文件无法播放，ffprobe 报 `moov atom not found`

**原因**：`-movflags +faststart` 参数会将 MP4 的索引块 (moov) 移到文件头部。这个过程是"二次处理"——先下载全部数据，再重写文件。如果二次处理被中断，moov atom 就会丢失。

**解决**：当前脚本已去掉 `+faststart`，moov 正常写在文件末尾。如需 faststart，可在下载完成后手动执行：

```bash
ffmpeg -i input.mp4 -c copy -movflags +faststart output.mp4
```

## License

MIT
