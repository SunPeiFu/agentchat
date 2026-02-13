from __future__ import annotations

import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtCore import QPoint, QRect, Qt, QProcess
from PyQt6.QtGui import QColor, QGuiApplication, QMouseEvent, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

OUTPUT_DIR = Path.home() / "Desktop" / "截屏tools"


def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR


def ts_name(prefix: str, ext: str) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    return ensure_output_dir() / f"{prefix}_{stamp}.{ext}"


class EditableCanvas(QWidget):
    def __init__(self, pixmap: QPixmap, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._pixmap = QPixmap(pixmap)
        self._origin = QPixmap(pixmap)
        self._mode = "brush"
        self._brush_color = QColor("#ff3b30")
        self._brush_width = 3
        self._drawing = False
        self._last_point = QPoint()
        self.setMouseTracking(True)
        self.setFixedSize(self._pixmap.size())

    @property
    def pixmap(self) -> QPixmap:
        return self._pixmap

    @property
    def image_size(self) -> tuple[int, int]:
        return self._pixmap.width(), self._pixmap.height()

    def set_mode(self, mode: str) -> None:
        self._mode = mode

    def set_brush_color(self, color: QColor) -> None:
        self._brush_color = color

    def resize_image(self, width: int, height: int) -> None:
        if width <= 0 or height <= 0:
            return
        self._pixmap = self._pixmap.scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.setFixedSize(self._pixmap.size())
        self.update()

    def reset(self) -> None:
        self._pixmap = QPixmap(self._origin)
        self.setFixedSize(self._pixmap.size())
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._pixmap)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._mode == "text":
            text, ok = QInputDialog.getText(self, "添加文字", "输入文本:")
            if ok and text:
                painter = QPainter(self._pixmap)
                painter.setPen(QPen(self._brush_color, max(1, self._brush_width)))
                painter.drawText(event.position().toPoint(), text)
                painter.end()
                self.update()
            return
        self._drawing = True
        self._last_point = event.position().toPoint()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._drawing or self._mode != "brush":
            return
        current = event.position().toPoint()
        painter = QPainter(self._pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self._brush_color, self._brush_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawLine(self._last_point, current)
        painter.end()
        self._last_point = current
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drawing = False


class ImageEditorDialog(QDialog):
    def __init__(self, pixmap: QPixmap, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("框选截图编辑")
        self.resize(980, 700)

        self.canvas = EditableCanvas(pixmap)
        self.status_label = QLabel("模式: 画笔")

        brush_btn = QPushButton("画笔")
        text_btn = QPushButton("文字")
        color_btn = QPushButton("颜色")
        reset_btn = QPushButton("重置")
        save_btn = QPushButton("保存")

        self.width_spin = QSpinBox()
        self.height_spin = QSpinBox()

        w, h = self.canvas.image_size
        for spin, val in ((self.width_spin, w), (self.height_spin, h)):
            spin.setRange(50, 10000)
            spin.setValue(val)

        resize_btn = QPushButton("调整大小")

        brush_btn.clicked.connect(lambda: self._set_mode("brush"))
        text_btn.clicked.connect(lambda: self._set_mode("text"))
        color_btn.clicked.connect(self._pick_color)
        reset_btn.clicked.connect(self._reset)
        resize_btn.clicked.connect(self._resize_image)
        save_btn.clicked.connect(self._save)

        toolbar = QHBoxLayout()
        toolbar.addWidget(brush_btn)
        toolbar.addWidget(text_btn)
        toolbar.addWidget(color_btn)
        toolbar.addWidget(QLabel("宽"))
        toolbar.addWidget(self.width_spin)
        toolbar.addWidget(QLabel("高"))
        toolbar.addWidget(self.height_spin)
        toolbar.addWidget(resize_btn)
        toolbar.addWidget(reset_btn)
        toolbar.addStretch()
        toolbar.addWidget(save_btn)

        scroll = QScrollArea()
        scroll.setWidget(self.canvas)
        scroll.setWidgetResizable(False)

        root = QVBoxLayout(self)
        root.addLayout(toolbar)
        root.addWidget(scroll)
        root.addWidget(self.status_label)

    def _set_mode(self, mode: str) -> None:
        self.canvas.set_mode(mode)
        self.status_label.setText("模式: 画笔" if mode == "brush" else "模式: 文字")

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            self.canvas.set_brush_color(color)

    def _resize_image(self) -> None:
        self.canvas.resize_image(self.width_spin.value(), self.height_spin.value())

    def _reset(self) -> None:
        self.canvas.reset()
        w, h = self.canvas.image_size
        self.width_spin.setValue(w)
        self.height_spin.setValue(h)

    def _save(self) -> None:
        path = ts_name("region", "png")
        if not self.canvas.pixmap.save(str(path), "PNG"):
            QMessageBox.critical(self, "保存失败", "图片保存失败")
            return
        QMessageBox.information(self, "保存成功", f"文件已保存:\n{path}")


class SelectionOverlay(QWidget):
    def __init__(self, screenshot: QPixmap, on_done: Callable[[Optional[QPixmap]], None]) -> None:
        super().__init__()
        self.on_done = on_done
        self.screenshot = screenshot
        self.start = QPoint()
        self.end = QPoint()
        self.selecting = False

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setWindowState(Qt.WindowState.WindowFullScreen)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.show()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.screenshot)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 90))

        if self.selecting or self.start != self.end:
            rect = QRect(self.start, self.end).normalized()
            painter.drawPixmap(rect, self.screenshot, rect)
            painter.setPen(QPen(QColor("#ffffff"), 2, Qt.PenStyle.DashLine))
            painter.drawRect(rect)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.selecting = True
            self.start = event.position().toPoint()
            self.end = self.start
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self.selecting:
            return
        self.end = event.position().toPoint()
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.selecting:
            self.selecting = False
            self.end = event.position().toPoint()
            rect = QRect(self.start, self.end).normalized()
            crop = self.screenshot.copy(rect) if rect.width() > 4 and rect.height() > 4 else None
            self.close()
            self.on_done(crop)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            self.on_done(None)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("截屏工具")
        self.resize(660, 340)

        self.record_process: Optional[QProcess] = None
        self.last_video: Optional[Path] = None

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("截屏 Tools")
        title.setObjectName("title")
        subtitle = QLabel("支持全屏截图、框选截图编辑、录屏、录屏转 GIF")

        btn_full = QPushButton("1. 全屏截图")
        btn_region = QPushButton("2. 框选截图（可编辑）")
        btn_record = QPushButton("3. 开始录屏")
        btn_stop = QPushButton("停止录屏")
        btn_gif = QPushButton("4. 录屏转 GIF")

        self.status = QLabel(f"默认保存目录: {ensure_output_dir()}")

        btn_full.clicked.connect(self.capture_fullscreen)
        btn_region.clicked.connect(self.capture_region)
        btn_record.clicked.connect(self.start_recording)
        btn_stop.clicked.connect(self.stop_recording)
        btn_gif.clicked.connect(self.convert_last_recording_to_gif)

        row1 = QHBoxLayout()
        row1.addWidget(btn_full)
        row1.addWidget(btn_region)

        row2 = QHBoxLayout()
        row2.addWidget(btn_record)
        row2.addWidget(btn_stop)
        row2.addWidget(btn_gif)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addLayout(row1)
        layout.addLayout(row2)
        layout.addStretch()
        layout.addWidget(self.status)

        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #f5f7fb;
                color: #1f2937;
                font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif;
                font-size: 14px;
            }
            QLabel#title {
                font-size: 28px;
                font-weight: 650;
                color: #111827;
            }
            QPushButton {
                background: #2563eb;
                color: white;
                border: none;
                border-radius: 12px;
                min-height: 42px;
                padding: 8px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #1d4ed8;
            }
            QPushButton:pressed {
                background: #1e40af;
            }
            """
        )

    def _check_ffmpeg(self) -> bool:
        if shutil.which("ffmpeg"):
            return True
        QMessageBox.warning(self, "缺少依赖", "未检测到 ffmpeg，请先安装：\nbrew install ffmpeg")
        return False

    def capture_fullscreen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if not screen:
            QMessageBox.critical(self, "截图失败", "没有检测到屏幕")
            return

        pixmap = screen.grabWindow(0)
        path = ts_name("fullscreen", "png")
        if pixmap.save(str(path), "PNG"):
            self.status.setText(f"全屏截图已保存: {path}")
        else:
            self.status.setText("全屏截图失败")

    def capture_region(self) -> None:
        self.hide()
        QApplication.processEvents()
        screen = QGuiApplication.primaryScreen()
        if not screen:
            QMessageBox.critical(self, "截图失败", "没有检测到屏幕")
            self.show()
            return
        shot = screen.grabWindow(0)

        def done(crop: Optional[QPixmap]) -> None:
            self.show()
            if not crop:
                self.status.setText("框选截图已取消")
                return
            dialog = ImageEditorDialog(crop, self)
            dialog.exec()
            self.status.setText("框选截图编辑完成")

        self.overlay = SelectionOverlay(shot, done)

    def start_recording(self) -> None:
        if self.record_process is not None:
            QMessageBox.information(self, "录屏中", "当前已经在录屏")
            return
        if not self._check_ffmpeg():
            return

        target = ts_name("record", "mp4")
        process = QProcess(self)
        process.setProgram("ffmpeg")
        process.setArguments([
            "-y",
            "-f",
            "avfoundation",
            "-framerate",
            "30",
            "-i",
            "1:none",
            "-pix_fmt",
            "yuv420p",
            str(target),
        ])
        process.start()

        if not process.waitForStarted(3000):
            QMessageBox.critical(self, "录屏失败", "ffmpeg 启动失败。请检查系统录屏权限和 ffmpeg 安装。")
            return

        self.record_process = process
        self.last_video = target
        self.status.setText(f"录屏已开始: {target}")

    def stop_recording(self) -> None:
        if self.record_process is None:
            QMessageBox.information(self, "提示", "当前没有进行中的录屏")
            return

        self.record_process.write(b"q\n")
        self.record_process.waitForFinished(5000)
        self.record_process = None
        self.status.setText(f"录屏已结束: {self.last_video}")

    def convert_last_recording_to_gif(self) -> None:
        if not self._check_ffmpeg():
            return

        source = self.last_video
        if source is None or not source.exists():
            file_name, _ = QFileDialog.getOpenFileName(self, "选择录屏文件", str(ensure_output_dir()), "视频文件 (*.mp4 *.mov)")
            if not file_name:
                return
            source = Path(file_name)

        target = ts_name("record", "gif")
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(source),
            "-vf",
            "fps=12,scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
            str(target),
        ]

        try:
            subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as exc:
            QMessageBox.critical(self, "转换失败", f"GIF 转换失败:\n{exc.stderr.decode(errors='ignore')[:600]}")
            return

        self.status.setText(f"GIF 已生成: {target}")
        QMessageBox.information(self, "转换成功", f"GIF 已保存:\n{target}")


def main() -> None:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
