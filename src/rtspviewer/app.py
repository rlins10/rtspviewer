"""Ponto de entrada do rtspviewer."""

from __future__ import annotations

import sys

from .config import APP_NAME, config_path, load_config


def main() -> int:
    # Importa o Qt só aqui, para que `import rtspviewer.config` funcione sem GUI.
    from PySide6.QtWidgets import QApplication

    from .main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    first_run = not config_path().exists()
    window = MainWindow(load_config(), first_run=first_run)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
