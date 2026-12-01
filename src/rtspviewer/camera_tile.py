"""Widget que exibe uma câmera RTSP.

Usa o QtMultimedia do próprio PySide6 (backend FFmpeg do Qt 6), então não há
dependência extra além do PySide6. Os quadros chegam por um QVideoSink e são
desenhados manualmente; assim o clique, o nome da câmera e as mensagens de
status ficam sob controle total do programa.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtMultimedia import QMediaPlayer, QVideoFrame, QVideoSink
from PySide6.QtWidgets import QSizePolicy, QWidget

from .config import Camera

STALL_SECONDS = 12.0  # sem quadros por este tempo => reconecta


class CameraTile(QWidget):
    clicked = Signal(object)  # emite o próprio tile

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setMinimumSize(80, 60)
        self.setMouseTracking(True)

        self._camera: Camera | None = None
        self._reconnect_ms = 5000
        self._active = False
        self._image = QImage()
        self._status = "Slot vazio"
        self._last_frame = 0.0

        self._player = QMediaPlayer(self)  # sem saída de áudio: sem som
        self._sink = QVideoSink(self)
        self._player.setVideoSink(self._sink)
        self._sink.videoFrameChanged.connect(self._on_frame)
        self._player.errorOccurred.connect(self._on_error)
        self._player.mediaStatusChanged.connect(self._on_media_status)

        self._retry = QTimer(self)
        self._retry.setSingleShot(True)
        self._retry.timeout.connect(self._reconnect)

        self._watchdog = QTimer(self)
        self._watchdog.setInterval(2000)
        self._watchdog.timeout.connect(self._check_stalled)
        self._watchdog.start()

    # ------------------------------------------------------------------ API
    @property
    def has_camera(self) -> bool:
        return self._camera is not None

    def set_camera(self, camera: Camera | None, reconnect_seconds: int = 5) -> None:
        self._halt()
        self._camera = camera
        self._reconnect_ms = max(1, reconnect_seconds) * 1000
        self._image = QImage()
        if camera is None:
            self._status = "Slot vazio"
            self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self._status = "Parado"
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()

    def set_active(self, active: bool) -> None:
        """Liga/desliga a reprodução (tiles ocultos não gastam rede nem CPU)."""
        if active == self._active:
            return
        self._active = active
        if active and self._camera is not None:
            self._start()
        else:
            self._halt()
            self._status = "Parado" if self._camera else "Slot vazio"
            self._image = QImage()
        self.update()

    def shutdown(self) -> None:
        self._active = False
        self._watchdog.stop()
        self._halt()

    # ------------------------------------------------------------- playback
    def _start(self) -> None:
        if self._camera is None:
            return
        self._last_frame = time.monotonic()
        self._status = "Conectando…"
        self._player.setSource(QUrl(self._camera.url))
        self._player.play()
        self.update()

    def _halt(self) -> None:
        self._retry.stop()
        self._player.stop()
        self._player.setSource(QUrl())

    def _reconnect(self) -> None:
        if not self._active or self._camera is None:
            return
        self._halt()
        self._start()

    def _schedule_retry(self) -> None:
        if self._active and self._camera is not None and not self._retry.isActive():
            self._retry.start(self._reconnect_ms)

    def _check_stalled(self) -> None:
        if (
            self._active
            and self._camera is not None
            and not self._retry.isActive()
            and time.monotonic() - self._last_frame > STALL_SECONDS
        ):
            self._image = QImage()
            self._status = "Sem sinal"
            self.update()
            self._schedule_retry()

    # --------------------------------------------------------------- signals
    def _on_frame(self, frame: QVideoFrame) -> None:
        if not self._active or not frame.isValid():
            return
        image = frame.toImage()
        if image.isNull():
            return
        self._image = image
        self._last_frame = time.monotonic()
        self.update()

    def _on_error(self, error: QMediaPlayer.Error, message: str) -> None:
        if error == QMediaPlayer.Error.NoError or not self._active:
            return
        self._image = QImage()
        self._status = f"Falha: {message}" if message else "Falha na conexão"
        self.update()
        self._schedule_retry()

    def _on_media_status(self, status: QMediaPlayer.MediaStatus) -> None:
        if not self._active or self._camera is None:
            return
        if status in (
            QMediaPlayer.MediaStatus.EndOfMedia,
            QMediaPlayer.MediaStatus.InvalidMedia,
        ):
            self._image = QImage()
            self._status = "Sem sinal"
            self.update()
            self._schedule_retry()

    # ---------------------------------------------------------------- events
    def mousePressEvent(self, event) -> None:  # noqa: N802 (API do Qt)
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self)
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802 (API do Qt)
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(16, 16, 16))

        if not self._image.isNull():
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            size = self._image.size().scaled(
                self.size(), Qt.AspectRatioMode.KeepAspectRatio
            )
            target = QRect(QPoint(0, 0), size)
            target.moveCenter(self.rect().center())
            painter.drawImage(target, self._image)
        else:
            painter.setPen(QColor(150, 150, 150))
            painter.drawText(
                self.rect().adjusted(8, 8, -8, -8),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._status,
            )

        if self._camera is not None and self._camera.name:
            font = QFont(self.font())
            font.setBold(True)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            bar = QRect(0, 0, min(self.width(), metrics.horizontalAdvance(self._camera.name) + 16),
                        metrics.height() + 6)
            painter.fillRect(bar, QColor(0, 0, 0, 160))
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(bar.adjusted(8, 0, 0, 0),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                             self._camera.name)

        painter.end()
