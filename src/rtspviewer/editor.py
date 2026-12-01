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
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .config import (
    MAX_RECONNECT_SECONDS,
    MIN_RECONNECT_SECONDS,
    VALID_LAYOUTS,
    Camera,
    Config,
    is_valid_rtsp_url,
)

COL_ENABLED, COL_NAME, COL_URL = range(3)
URL_PLACEHOLDER = "rtsp://"


class ConfigDialog(QDialog):
    def __init__(self, config: Config, path: Path, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configuração — rtspviewer")
        self.resize(860, 540)
        self._result: Config | None = None

        # ---- tabela de câmeras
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
        up_btn.clicked.connect(lambda: self._move(-1))
        down_btn.clicked.connect(lambda: self._move(1))

        buttons_row = QHBoxLayout()
        for btn in (add_btn, remove_btn, up_btn, down_btn):
            buttons_row.addWidget(btn)
        buttons_row.addStretch(1)

        # ---- opções gerais
        self._layout_combo = QComboBox()
        for n in VALID_LAYOUTS:
            self._layout_combo.addItem(f"{n} câmera{'s' if n > 1 else ''}", n)
        index = self._layout_combo.findData(config.layout)
        self._layout_combo.setCurrentIndex(max(0, index))

        self._reconnect_spin = QSpinBox()
        self._reconnect_spin.setRange(MIN_RECONNECT_SECONDS, MAX_RECONNECT_SECONDS)
        self._reconnect_spin.setSuffix(" s")
        self._reconnect_spin.setValue(config.reconnect_seconds)

        form = QFormLayout()
        form.addRow("Layout:", self._layout_combo)
        form.addRow("Reconectar após:", self._reconnect_spin)

        self._hint = QLabel()
        self._hint.setWordWrap(True)
        path_label = QLabel(f"Arquivo: {path}")
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_label.setStyleSheet("color: gray;")
        note = QLabel(
            "Dica: use o substream (menor resolução) da câmera para vários vídeos "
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
        root.addWidget(self._table, 1)
        root.addLayout(buttons_row)
        root.addLayout(form)
        root.addWidget(self._hint)
        root.addWidget(note)
        root.addWidget(path_label)
        root.addWidget(box)

        for cam in config.cameras:
            self._append_row(cam)

        self._table.itemChanged.connect(lambda _item: self._update_hint())
        self._layout_combo.currentIndexChanged.connect(lambda _i: self._update_hint())
        self._update_hint()

    # ------------------------------------------------------------- resultado
    @property
    def result_config(self) -> Config | None:
        return self._result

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
        number = self._table.rowCount() + 1
        row = self._append_row(Camera(name=f"Câmera {number}", url=URL_PLACEHOLDER))
        self._table.setCurrentCell(row, COL_URL)
        item = self._table.item(row, COL_URL)
        if item is not None:
            self._table.editItem(item)

    def _remove_camera(self) -> None:
        row = self._table.currentRow()
        if row >= 0:
            self._table.removeRow(row)
            self._update_hint()

    def _move(self, delta: int) -> None:
        row = self._table.currentRow()
        target = row + delta
        if row < 0 or not 0 <= target < self._table.rowCount():
            return
        cameras = self._read_rows()
        cameras[row], cameras[target] = cameras[target], cameras[row]
        self._fill(cameras)
        self._table.setCurrentCell(target, COL_NAME)

    def _update_hint(self) -> None:
        slots = self._layout_combo.currentData()
        active = sum(1 for c in self._read_rows() if c.enabled and c.url not in ("", URL_PLACEHOLDER))
        if active > slots:
            self._hint.setText(
                f"{active} câmeras ativas, mas o layout mostra só as {slots} primeiras."
            )
        else:
            self._hint.setText(f"{active} câmera(s) ativa(s) para {slots} espaço(s).")

    # ----------------------------------------------------------------- salvar
    def _on_accept(self) -> None:
        cameras: list[Camera] = []
        invalid: list[str] = []

        for number, cam in enumerate(self._read_rows(), start=1):
            if not cam.url or cam.url == URL_PLACEHOLDER:
                if not cam.name or cam.name.startswith("Câmera "):
                    continue  # linha vazia
            if not is_valid_rtsp_url(cam.url):
                invalid.append(f"linha {number}")
                continue
            if not cam.name:
                cam.name = f"Câmera {number}"
            cameras.append(cam)

        if invalid:
            QMessageBox.warning(
                self,
                "URL inválida",
                "Corrija a URL (deve começar com rtsp:// e ter um endereço) em: "
                + ", ".join(invalid),
            )
            return

        self._result = Config(
            layout=int(self._layout_combo.currentData()),
            reconnect_seconds=self._reconnect_spin.value(),
            cameras=cameras,
        )
        self.accept()
