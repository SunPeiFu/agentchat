# macOS 截屏工具（Intel 可用）

## 功能
- 全屏截图
- 框选截图（支持调整大小、画笔、文字）
- 录屏（依赖 ffmpeg）
- 录屏转 GIF（依赖 ffmpeg）

默认输出目录：`~/Desktop/截屏tools`

## 环境要求
- macOS（Intel 芯片可用）
- Python 3.10+
- PyQt6
- ffmpeg（用于录屏和 GIF 转换）

## 安装依赖
```bash
python3 -m pip install PyQt6
brew install ffmpeg
```

## 启动
```bash
python3 tools/screenshot_tool/app.py
```

## 注意事项
- 首次录屏时，系统会要求授予「屏幕录制」权限。
- 如果你的机器上 avfoundation 设备编号不是 `1:none`，需要在 `tools/screenshot_tool/app.py` 中把录屏参数改成正确编号。
