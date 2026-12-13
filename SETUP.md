# 首次准备 · Windows

用 Codex 打开 [YijuReel 仓库](https://github.com/EvaZYY/YijuReel) 下载并解压后的文件夹，确认根目录里有 `web`、`.agents` 和 `requirements.txt`。可以让 Codex “按 SETUP.md 检查环境，装好缺少的依赖和本地语音模型，启用逐词对齐，再启动网页”。手动安装请按下面的顺序操作。

## 1. 检查环境

使用 Python 3.11、Node.js 22 或更新版本、FFmpeg（含 ffprobe）、Edge 或 Chrome。网页还需可在终端运行的 Codex CLI。安装后在项目根目录打开新的 PowerShell 窗口，检查工具是否已加入 PATH。

```powershell
python --version
node --version
ffmpeg -version
ffprobe -version
codex --version
codex login status
```

若未登录，运行 `codex login`，选择使用已有 ChatGPT 账号登录。网页通过 Codex CLI 处理 AI 任务，请使用账号登录方式。无需另购 API Key。

## 2. 安装本地依赖

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

CPU 可以配音，速度取决于硬件。如需 GPU 加速，请在虚拟环境里使用与设备匹配的 [PyTorch 版本](https://pytorch.org/get-started/locally/)。项目使用本地浏览器录制动态画面，无需单独安装前端 npm 依赖。

## 3. 下载模型

**本地配音必需。** 下载 [Qwen3-TTS CustomVoice 0.6B](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice)。首次下载约 2.5 GB，另需为依赖、分镜与生成的视频预留空间。

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice', local_dir='.skill-build/Qwen3-TTS-0.6B', token=False)"
```

**逐词对齐推荐安装。** 下载多语言版 [Whisper Base](https://huggingface.co/openai/whisper-base)，用于将审定稿对齐实际人声。未安装时按停顿估算时间，字幕、卡片高亮以及可单独编辑的句子范围可能较粗。

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('openai/whisper-base', local_dir='.skill-build/whisper-base-asr', allow_patterns=['*.json','model.safetensors'], token=False)"
```

两条下载命令都可匿名执行。已有完整权重时可跳过对应下载，通过 `QWEN_TTS_MODEL_DIR` 或 `YIJUREEL_WHISPER` 指向模型文件夹。建议在首次制作前准备好，以便返工时沿用同一套时间轴。

## 4. 选择启动方式

**网页工作台** 在项目根目录运行下方命令，保持终端开启，打开 [http://127.0.0.1:8791/](http://127.0.0.1:8791/)。停止服务请在该终端按 Ctrl+C。

```powershell
.\.venv\Scripts\python.exe web\studio.py
```

**Codex 对话** 在项目根目录输入“启动一句成片，请使用 $industry-brief 和 .venv\Scripts\python.exe”。只用对话制作时无需先启动网页。

[返回使用指南](README.md) · [查看如何修改片段](README.md#精修片段)

## 常见问题

| 现象 | 检查方法 |
| --- | --- |
| 网址打不开 | 确认服务终端仍在运行，使用终端显示的地址。端口冲突时先执行 `$env:YIJUREEL_PORT="8792"` 再启动，并改用 8792。 |
| 网页能开，生成审阅稿失败 | 在启动网页的终端检查 `codex login status`、网络和账号用量。确认 Codex CLI 可由 Python 调用，安装后重新打开终端。 |
| 查找热点等待较久 | 需要联网查证来源，进度区会显示已用时间。已有主题可以选择「自定义选题」跳过热点查找。 |
| 找不到配音模型 | 检查 `.skill-build/Qwen3-TTS-0.6B/speech_tokenizer/model.safetensors` 是否存在。模型变量要指向包含 `speech_tokenizer` 的上级目录。 |
| 逐词对齐未启用 | 检查 `.skill-build/whisper-base-asr/` 中的 `model.safetensors`、`tokenizer.json` 和配置文件是否齐全。已有作品不会因下载模型而自动重做。 |
| 生成视频时找不到浏览器 | 安装 Edge 或 Chrome，或在启动前把 `YIJUREEL_BROWSER` 设为本机浏览器可执行文件的绝对路径。 |
| 想继续修改以前的成片 | 从「本机最近作品」打开，保留 `.studio/` 中的原始音轨、分镜和时间轴。下载的 MP4 只供播放和发布。 |

默认输出每秒 30 帧。16:9 为 960 × 540，4:3 为 960 × 720，9:16 为 720 × 1280，3:4 为 720 × 960。图文 ZIP 解压后请保留文章和配图的相对目录。
