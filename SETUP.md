# 首次准备

在 Windows 上安装公开发行的 Python 3.11、FFmpeg 和 ffprobe，并把可执行文件加入 PATH。可直接让 Codex 在解压目录完成准备。下载模型需要网络与本机磁盘空间。CPU 可以合成语音，支持的 GPU 可缩短等待时间。使用 GPU 时先按 [PyTorch 官方说明](https://pytorch.org/get-started/locally/)选择匹配的版本。

在项目根目录使用 PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice', local_dir='.skill-build/Qwen3-TTS-0.6B', token=False)"
```

打开 Codex，选这个文件夹，告诉它使用 `.venv\Scripts\python.exe`，然后输入“启动一句成片”。已有完整的模型目录，也可用 QWEN_TTS_MODEL_DIR 指定。配音只读本地权重。可先打开[音色试听页](.agents/skills/industry-brief/assets/voices/index.html)选好声音，再制作第一条视频。

横屏 16:9、4:3 分别输出 960 × 540、960 × 720，竖屏 9:16、3:4 分别输出 720 × 1280、720 × 960，默认每秒 30 帧。图文可离线打开，移动文章时一起移动 cards 文件夹。
