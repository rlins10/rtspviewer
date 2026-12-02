"""Janela principal: grupos, grade de câmeras e modo de câmera ampliada."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QGridLayout, QMainWindow, QMessageBox, QWidget

from .camera_tile import CameraTile
from .config import VALID_LAYOUTS, Config, Group, config_path, save_config
from .editor import ConfigDialog
from .layouts import grid_for, position_for


class MainWindow(QMainWindow):
    def __init__(self, config: Config, first_run: bool = False) -> None:
        super().__init__()
        self.setWindowTitle("rtspviewer")
        self.resize(1280, 720)

        self._config = config
        self._group_index = 0
        self._tiles: list[CameraTile] = []
        self._focused: CameraTile | None = None

        central = QWidget(self)
        central.setStyleSheet("background-color: #101010;")
        self._grid = QGridLayout(central)
        self._grid.setContentsMargins(2, 2, 2, 2)
        self._grid.setSpacing(2)
        self.setCentralWidget(central)

        self._rotation = QTimer(self)
        self._rotation.timeout.connect(self._on_rotate)

        self._build_menus()
        self._refresh_group_menu()
        self._rebuild()
        self._restart_rotation()

        if first_run or not self._config.has_active_cameras():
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

        self._group_menu = self.menuBar().addMenu("&Grupos")
        self._next_action = QAction("Próximo grupo", self)
        self._next_action.setShortcuts([QKeySequence("Right"), QKeySequence("PgDown")])
        self._next_action.triggered.connect(lambda: self.step_group(1))
        self._prev_action = QAction("Grupo anterior", self)
        self._prev_action.setShortcuts([QKeySequence("Left"), QKeySequence("PgUp")])
        self._prev_action.triggered.connect(lambda: self.step_group(-1))

        view_menu = self.menuBar().addMenu("&Exibir")
        layout_menu = view_menu.addMenu("&Layout do grupo")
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

    def _refresh_group_menu(self) -> None:
        """Recria o menu Grupos (nomes e atalhos 1–9) a partir da configuração."""
        self._group_menu.clear()
        self._group_select = QActionGroup(self)
        self._group_select.setExclusive(True)
        self._group_actions: list[QAction] = []
        for index, group in enumerate(self._config.groups):
            label = group.name.replace("&", "&&")
            action = QAction(f"{index + 1}  {label}", self)
            action.setCheckable(True)
            if index < 9:
                action.setShortcut(QKeySequence(str(index + 1)))
            action.triggered.connect(lambda _checked=False, i=index: self.set_group(i))
            self._group_select.addAction(action)
            self._group_menu.addAction(action)
            self._group_actions.append(action)
        self._group_menu.addSeparator()
        self._group_menu.addAction(self._next_action)
        self._group_menu.addAction(self._prev_action)

    # ------------------------------------------------------------------- grade
    def _current_group(self) -> Group:
        return self._config.groups[self._group_index]

    def _rebuild(self) -> None:
        """Recria os tiles do grupo atual. Os outros grupos ficam desconectados."""
        self._focused = None
        while self._grid.count():
            self._grid.takeAt(0)
        for tile in self._tiles:
            tile.shutdown()
            tile.setParent(None)
            tile.deleteLater()
        self._tiles = []

        group = self._current_group()
        cameras = group.active_cameras()
        for index in range(group.layout):
            tile = CameraTile(self.centralWidget())
            camera = cameras[index] if index < len(cameras) else None
            tile.set_camera(camera, self._config.reconnect_seconds)
            tile.clicked.connect(self._on_tile_clicked)
            self._tiles.append(tile)

        self._layout_actions[group.layout].setChecked(True)
        self._group_actions[self._group_index].setChecked(True)
        total = len(self._config.groups)
        if total > 1:
            self.setWindowTitle(
                f"rtspviewer — {group.name} ({self._group_index + 1}/{total})"
            )
        else:
            self.setWindowTitle(f"rtspviewer — {group.name}")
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

        layout = self._current_group().layout
        rows, cols = grid_for(layout)
        for index, tile in enumerate(self._tiles):
            row, col = position_for(index, layout)
            self._grid.addWidget(tile, row, col)
            tile.setVisible(True)
            tile.set_active(True)
        for r in range(rows):
            self._grid.setRowStretch(r, 1)
        for c in range(cols):
            self._grid.setColumnStretch(c, 1)

    # ------------------------------------------------------------------ grupos
    def set_group(self, index: int) -> None:
        if not 0 <= index < len(self._config.groups):
            return
        if index != self._group_index:
            self._group_index = index
            self._rebuild()
        else:
            self._group_actions[index].setChecked(True)
        self._restart_rotation()

    def step_group(self, delta: int) -> None:
        total = len(self._config.groups)
        if total > 1:
            self.set_group((self._group_index + delta) % total)

    def _restart_rotation(self) -> None:
        self._rotation.stop()
        seconds = self._config.rotate_seconds
        if seconds > 0 and len(self._config.groups) > 1:
            self._rotation.start(seconds * 1000)

    def _on_rotate(self) -> None:
        if self._focused is not None:
            return  # câmera ampliada: não troca de grupo
        total = len(self._config.groups)
        for step in range(1, total):
            index = (self._group_index + step) % total
            if self._config.groups[index].active_cameras():  # pula grupos vazios
                self.set_group(index)
                return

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
            self._restart_rotation()

    def set_layout(self, count: int) -> None:
        group = self._current_group()
        if count == group.layout:
            return
        group.layout = count
        self._persist()
        self._rebuild()

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def open_config(self) -> None:
        self._rotation.stop()  # evita trocar de grupo com o editor aberto
        dialog = ConfigDialog(self._config.copy(), config_path(), self)
        if dialog.exec() == ConfigDialog.DialogCode.Accepted and dialog.result_config:
            self._config = dialog.result_config
            self._group_index = min(self._group_index, len(self._config.groups) - 1)
            self._persist()
            self._refresh_group_menu()
            self._rebuild()
        self._restart_rotation()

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
        self._rotation.stop()
        for tile in self._tiles:
            tile.shutdown()
        super().closeEvent(event)
