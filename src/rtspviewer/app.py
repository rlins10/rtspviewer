"""Ponto de entrada do rtspviewer."""

from __future__ import annotations

import argparse
import sys

from .config import APP_NAME, config_path, load_config


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)

    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description="Visualizador de câmeras RTSP da rede local.",
    )
    parser.add_argument(
        "--fullscreen",
        action="store_true",
        help="abre direto em tela cheia (útil em TV de parede)",
    )
    args, qt_args = parser.parse_known_args(argv[1:])

    # Importa o Qt só aqui, para que `import rtspviewer.config` funcione sem GUI.
    from PySide6.QtWidgets import QApplication

    from .main_window import MainWindow

    app = QApplication([argv[0], *qt_args])
    app.setApplicationName(APP_NAME)

    first_run = not config_path().exists()
    window = MainWindow(load_config(), first_run=first_run)
    if args.fullscreen:
        window.showFullScreen()
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
