"""Editor de configuração embutido no programa."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .config import (
    DEFAULT_LAYOUT,
    MAX_RECONNECT_SECONDS,
    MAX_ROTATE_SECONDS,
    MIN_RECONNECT_SECONDS,
    VALID_LAYOUTS,
    Camera,
    Config,
    Group,
    is_valid_rtsp_url,
)

COL_ENABLED, COL_NAME, COL_URL = range(3)
URL_PLACEHOLDER = "rtsp://"


class ConfigDialog(QDialog):
    """Edita grupos (lista à esquerda) e as câmeras do grupo selecionado."""

    def __init__(self, config: Config, path: Path, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configuração — rtspviewer")
        self.resize(980, 600)
        self._result: Config | None = None
        self._groups: list[Group] = config.groups  # cópia: pode ser alterada à vontade
        self._current = -1  # índice do grupo cujas linhas estão na tabela

        # ---- coluna da esquerda: grupos
        self._list = QListWidget()
        self._list.currentRowChanged.connect(self._on_group_changed)
        self._list.itemChanged.connect(self._on_group_renamed)

        g_add = QPushButton("+")
        g_remove = QPushButton("−")
        g_up = QPushButton("▲")
        g_down = QPushButton("▼")
        g_add.setToolTip("Adicionar grupo")
        g_remove.setToolTip("Remover grupo")
        g_up.setToolTip("Subir grupo")
        g_down.setToolTip("Descer grupo")
        g_add.clicked.connect(self._add_group)
        g_remove.clicked.connect(self._remove_group)
        g_up.clicked.connect(lambda: self._move_group(-1))
        g_down.clicked.connect(lambda: self._move_group(1))
        group_buttons = QHBoxLayout()
        for btn in (g_add, g_remove, g_up, g_down):
            group_buttons.addWidget(btn)

        left = QWidget()
        left.setFixedWidth(220)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("Grupos (duplo clique para renomear)"))
        left_layout.addWidget(self._list, 1)
        left_layout.addLayout(group_buttons)

        # ---- coluna da direita: câmeras do grupo
        self._table = QTableWidget(0, 3, self)
        self._table.setHorizontalHeaderLabels(["Ativa", "Nome", "URL RTSP"])
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(COL_ENABLED, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(COL_URL, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(COL_NAME, 200)
        self._table.verticalHeader().setDefaultSectionSize(30)

        add_btn = QPushButton("Adicionar")
        remove_btn = QPushButton("Remover")
        up_btn = QPushButton("Subir")
        down_btn = QPushButton("Descer")
        add_btn.clicked.connect(self._add_camera)
        remove_btn.clicked.connect(self._remove_camera)
        up_btn.clicked.connect(lambda: self._move_camera(-1))
        down_btn.clicked.connect(lambda: self._move_camera(1))
        camera_buttons = QHBoxLayout()
        for btn in (add_btn, remove_btn, up_btn, down_btn):
            camera_buttons.addWidget(btn)
        camera_buttons.addStretch(1)

        self._layout_combo = QComboBox()
        for n in VALID_LAYOUTS:
            self._layout_combo.addItem(f"{n} câmera{'s' if n > 1 else ''}", n)
        self._hint = QLabel()
        layout_row = QHBoxLayout()
        layout_row.addWidget(QLabel("Layout deste grupo:"))
        layout_row.addWidget(self._layout_combo)
        layout_row.addWidget(self._hint, 1)

        right = QVBoxLayout()
        right.addWidget(self._table, 1)
        right.addLayout(camera_buttons)
        right.addLayout(layout_row)

        body = QHBoxLayout()
        body.addWidget(left)
        body.addLayout(right, 1)

        # ---- opções gerais
        self._reconnect_spin = QSpinBox()
        self._reconnect_spin.setRange(MIN_RECONNECT_SECONDS, MAX_RECONNECT_SECONDS)
        self._reconnect_spin.setSuffix(" s")
        self._reconnect_spin.setValue(config.reconnect_seconds)

        self._rotate_spin = QSpinBox()
        self._rotate_spin.setRange(0, MAX_ROTATE_SECONDS)
        self._rotate_spin.setSuffix(" s")
        self._rotate_spin.setSpecialValueText("Desligada")
        self._rotate_spin.setValue(config.rotate_seconds)
        self._rotate_spin.setToolTip(
            "Troca sozinho de grupo a cada N segundos (só com 2 ou mais grupos). "
            "Pausa enquanto uma câmera está ampliada."
        )

        form = QFormLayout()
        form.addRow("Reconectar após:", self._reconnect_spin)
        form.addRow("Rotação automática entre grupos:", self._rotate_spin)

        path_label = QLabel(f"Arquivo: {path}")
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_label.setStyleSheet("color: gray;")
        note = QLabel(
            "Dica: use o substream (menor resolução) das câmeras para vários vídeos "
            "ao mesmo tempo. Usuário e senha vão na própria URL: "
            "rtsp://usuario:senha@192.168.1.10:554/caminho"
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")

        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        box.button(QDialogButtonBox.StandardButton.Save).setText("Salvar")
        box.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        box.accepted.connect(self._on_accept)
        box.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addLayout(body, 1)
        root.addLayout(form)
        root.addWidget(note)
        root.addWidget(path_label)
        root.addWidget(box)

        self._table.itemChanged.connect(lambda _item: self._update_hint())
        self._layout_combo.currentIndexChanged.connect(lambda _i: self._update_hint())
        self._load_group_list(0)

    # ------------------------------------------------------------- resultado
    @property
    def result_config(self) -> Config | None:
        return self._result

    # ---------------------------------------------------------------- grupos
    def _load_group_list(self, select: int) -> None:
        self._current = -1
        self._list.blockSignals(True)
        self._list.clear()
        for group in self._groups:
            item = QListWidgetItem(group.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            self._list.addItem(item)
        self._list.blockSignals(False)
        self._list.setCurrentRow(select)  # dispara _on_group_changed

    def _store_current(self) -> None:
        """Guarda na memória o que está na tabela/layout do grupo atual."""
        if 0 <= self._current < len(self._groups):
            group = self._groups[self._current]
            group.cameras = self._read_rows()
            group.layout = int(self._layout_combo.currentData())

    def _on_group_changed(self, row: int) -> None:
        self._store_current()
        self._current = row
        if not 0 <= row < len(self._groups):
            self._fill([])
            return
        group = self._groups[row]
        self._layout_combo.blockSignals(True)
        self._layout_combo.setCurrentIndex(
            max(0, self._layout_combo.findData(group.layout))
        )
        self._layout_combo.blockSignals(False)
        self._fill(group.cameras)

    def _on_group_renamed(self, item: QListWidgetItem) -> None:
        row = self._list.row(item)
        if 0 <= row < len(self._groups):
            self._groups[row].name = item.text().strip()

    def _add_group(self) -> None:
        self._store_current()
        self._groups.append(Group(name=f"Grupo {len(self._groups) + 1}", layout=DEFAULT_LAYOUT))
        last = len(self._groups) - 1
        self._load_group_list(last)
        self._list.editItem(self._list.item(last))

    def _remove_group(self) -> None:
        row = self._list.currentRow()
        if row < 0:
            return
        if len(self._groups) == 1:
            QMessageBox.information(self, "Grupos", "É preciso manter pelo menos um grupo.")
            return
        self._store_current()
        group = self._groups[row]
        if group.cameras:
            answer = QMessageBox.question(
                self,
                "Remover grupo",
                f'Remover o grupo "{group.name}" e suas {len(group.cameras)} câmera(s)?',
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        del self._groups[row]
        self._load_group_list(min(row, len(self._groups) - 1))

    def _move_group(self, delta: int) -> None:
        row = self._list.currentRow()
        target = row + delta
        if row < 0 or not 0 <= target < len(self._groups):
            return
        self._store_current()
        self._groups[row], self._groups[target] = self._groups[target], self._groups[row]
        self._load_group_list(target)

    # ---------------------------------------------------------------- tabela
    def _append_row(self, cam: Camera) -> int:
        row = self._table.rowCount()
        self._table.insertRow(row)

        enabled = QTableWidgetItem()
        enabled.setFlags(
            Qt.ItemFlag.ItemIsUserCheckable
            | Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
        )
        enabled.setCheckState(
            Qt.CheckState.Checked if cam.enabled else Qt.CheckState.Unchecked
        )
        self._table.setItem(row, COL_ENABLED, enabled)
        self._table.setItem(row, COL_NAME, QTableWidgetItem(cam.name))
        self._table.setItem(row, COL_URL, QTableWidgetItem(cam.url))
        return row

    def _read_rows(self) -> list[Camera]:
        cameras: list[Camera] = []
        for row in range(self._table.rowCount()):
            enabled_item = self._table.item(row, COL_ENABLED)
            name_item = self._table.item(row, COL_NAME)
            url_item = self._table.item(row, COL_URL)
            cameras.append(
                Camera(
                    name=(name_item.text() if name_item else "").strip(),
                    url=(url_item.text() if url_item else "").strip(),
                    enabled=bool(
                        enabled_item
                        and enabled_item.checkState() == Qt.CheckState.Checked
                    ),
                )
            )
        return cameras

    def _fill(self, cameras: list[Camera]) -> None:
        self._table.blockSignals(True)
        self._table.setRowCount(0)
        for cam in cameras:
            self._append_row(cam)
        self._table.blockSignals(False)
        self._update_hint()

    def _add_camera(self) -> None:
        if self._current < 0:
            return
        number = self._table.rowCount() + 1
        row = self._append_row(Camera(name=f"Câmera {number}", url=URL_PLACEHOLDER))
        self._table.setCurrentCell(row, COL_URL)
        item = self._table.item(row, COL_URL)
        if item is not None:
            self._table.editItem(item)
        self._update_hint()

    def _remove_camera(self) -> None:
        row = self._table.currentRow()
        if row >= 0:
            self._table.removeRow(row)
            self._update_hint()

    def _move_camera(self, delta: int) -> None:
        row = self._table.currentRow()
        target = row + delta
        if row < 0 or not 0 <= target < self._table.rowCount():
            return
        cameras = self._read_rows()
        cameras[row], cameras[target] = cameras[target], cameras[row]
        self._fill(cameras)
        self._table.setCurrentCell(target, COL_NAME)

    def _update_hint(self) -> None:
        if self._current < 0:
            self._hint.setText("")
            return
        slots = self._layout_combo.currentData()
        active = sum(
            1 for c in self._read_rows() if c.enabled and c.url not in ("", URL_PLACEHOLDER)
        )
        if active > slots:
            self._hint.setText(
                f"{active} ativas, mas o layout mostra só as {slots} primeiras."
            )
        else:
            self._hint.setText(f"{active} ativa(s) para {slots} espaço(s).")

    # ----------------------------------------------------------------- salvar
    def _on_accept(self) -> None:
        self._store_current()

        groups: list[Group] = []
        invalid: list[str] = []

        for g_number, group in enumerate(self._groups, start=1):
            name = group.name.strip() or f"Grupo {g_number}"
            cameras: list[Camera] = []
            for number, cam in enumerate(group.cameras, start=1):
                if not cam.url or cam.url == URL_PLACEHOLDER:
                    if not cam.name or cam.name.startswith("Câmera "):
                        continue  # linha vazia
                if not is_valid_rtsp_url(cam.url):
                    invalid.append(f'"{name}", linha {number}')
                    continue
                if not cam.name:
                    cam.name = f"Câmera {number}"
                cameras.append(cam)
            groups.append(Group(name=name, layout=group.layout, cameras=cameras))

        if invalid:
            QMessageBox.warning(
                self,
                "URL inválida",
                "Corrija a URL (deve começar com rtsp:// e ter um endereço) em:\n"
                + "\n".join(invalid),
            )
            return

        self._result = Config(
            groups=groups or [Group()],
            reconnect_seconds=self._reconnect_spin.value(),
            rotate_seconds=self._rotate_spin.value(),
        )
        self.accept()
