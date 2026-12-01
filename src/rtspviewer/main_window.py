"""Janela principal: grade de câmeras e modo de câmera ampliada."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QGridLayout, QMainWindow, QMessageBox, QWidget

from .camera_tile import CameraTile
from .config import VALID_LAYOUTS, Config, config_path, save_config
from .editor import ConfigDialog
from .layouts import grid_for, position_for


class MainWindow(QMainWindow):
    def __init__(self, config: Config, first_run: bool = False) -> None:
        super().__init__()
        self.setWindowTitle("rtspviewer")
        self.resize(1280, 720)

        self._config = config
        self._tiles: list[CameraTile] = []
        self._focused: CameraTile | None = None

        central = QWidget(self)
        central.setStyleSheet("background-color: #101010;")
        self._grid = QGridLayout(central)
        self._grid.setContentsMargins(2, 2, 2, 2)
        self._grid.setSpacing(2)
        self.setCentralWidget(central)

        self._build_menus()
        self._rebuild()

        if first_run or not self._config.active_cameras():
            QTimer.singleShot(0, self.open_config)

    # ------------------------------------------------------------------ menus
    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu("&Arquivo")
        config_action = QAction("&Configurar câmeras…", self)
        config_action.setShortcut(QKeySequence("Ctrl+,"))
        config_action.triggered.connect(self.open_config)
        file_menu.addAction(config_action)
        file_menu.addSeparator()
        quit_action = QAction("&Sair", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = self.menuBar().addMenu("&Exibir")
        layout_menu = view_menu.addMenu("&Layout")
        self._layout_group = QActionGroup(self)
        self._layout_group.setExclusive(True)
        self._layout_actions: dict[int, QAction] = {}
        for n in VALID_LAYOUTS:
            action = QAction(f"{n} câmera{'s' if n > 1 else ''}", self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, n=n: self.set_layout(n))
            self._layout_group.addAction(action)
            layout_menu.addAction(action)
            self._layout_actions[n] = action

        view_menu.addSeparator()
        back_action = QAction("&Voltar para a grade", self)
        back_action.setShortcut(QKeySequence("Esc"))
        back_action.triggered.connect(self.clear_focus)
        view_menu.addAction(back_action)

        fullscreen_action = QAction("&Tela cheia", self)
        fullscreen_action.setShortcut(QKeySequence("F11"))
        fullscreen_action.triggered.connect(self.toggle_fullscreen)
        view_menu.addAction(fullscreen_action)

    # ------------------------------------------------------------------- grade
    def _rebuild(self) -> None:
        """Recria os tiles conforme o layout e a lista de câmeras."""
        self._focused = None
        while self._grid.count():
            self._grid.takeAt(0)
        for tile in self._tiles:
            tile.shutdown()
            tile.setParent(None)
            tile.deleteLater()
        self._tiles = []

        count = self._config.layout
        cameras = self._config.active_cameras()
        for index in range(count):
            tile = CameraTile(self.centralWidget())
            camera = cameras[index] if index < len(cameras) else None
            tile.set_camera(camera, self._config.reconnect_seconds)
            tile.clicked.connect(self._on_tile_clicked)
            self._tiles.append(tile)

        self._layout_actions[count].setChecked(True)
        self._apply_layout()

    def _apply_layout(self) -> None:
        while self._grid.count():
            self._grid.takeAt(0)
        for i in range(self._grid.rowCount()):
            self._grid.setRowStretch(i, 0)
        for i in range(self._grid.columnCount()):
            self._grid.setColumnStretch(i, 0)

        if self._focused is not None:
            for tile in self._tiles:
                visible = tile is self._focused
                tile.setVisible(visible)
                tile.set_active(visible)
            self._grid.addWidget(self._focused, 0, 0)
            self._grid.setRowStretch(0, 1)
            self._grid.setColumnStretch(0, 1)
            return

        rows, cols = grid_for(self._config.layout)
        for index, tile in enumerate(self._tiles):
            row, col = position_for(index, self._config.layout)
            self._grid.addWidget(tile, row, col)
            tile.setVisible(True)
            tile.set_active(True)
        for r in range(rows):
            self._grid.setRowStretch(r, 1)
        for c in range(cols):
            self._grid.setColumnStretch(c, 1)

    # ---------------------------------------------------------------- ações
    def _on_tile_clicked(self, tile: CameraTile) -> None:
        if self._focused is tile:
            self.clear_focus()
        elif tile.has_camera and self._focused is None:
            self._focused = tile
            self._apply_layout()

    def clear_focus(self) -> None:
        if self._focused is not None:
            self._focused = None
            self._apply_layout()

    def set_layout(self, count: int) -> None:
        if count == self._config.layout:
            return
        self._config.layout = count
        self._persist()
        self._rebuild()

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def open_config(self) -> None:
        dialog = ConfigDialog(self._config.copy(), config_path(), self)
        if dialog.exec() == ConfigDialog.DialogCode.Accepted and dialog.result_config:
            self._config = dialog.result_config
            self._persist()
            self._rebuild()

    def _persist(self) -> None:
        try:
            save_config(self._config)
        except OSError as exc:
            QMessageBox.warning(
                self,
                "Não foi possível salvar",
                f"Erro ao gravar {config_path()}:\n{exc}",
            )

    # ---------------------------------------------------------------- eventos
    def keyPressEvent(self, event) -> None:  # noqa: N802 (API do Qt)
        if event.key() == Qt.Key.Key_Escape:
            self.clear_focus()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802 (API do Qt)
        for tile in self._tiles:
            tile.shutdown()
        super().closeEvent(event)
