import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rtspviewer import config as cfg
from rtspviewer.layouts import LAYOUT_GRIDS, grid_for, position_for


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "rtspviewer" / "config.json"

    def test_missing_file_gives_defaults(self):
        c = cfg.load_config(self.path)
        self.assertEqual(c.layout, cfg.DEFAULT_LAYOUT)
        self.assertEqual(c.cameras, [])

    def test_round_trip(self):
        c = cfg.Config(
            layout=9,
            reconnect_seconds=7,
            cameras=[
                cfg.Camera("Garagem", "rtsp://u:p@192.168.0.10:554/s1"),
                cfg.Camera("Quintal", "rtsp://192.168.0.11/s2", enabled=False),
            ],
        )
        cfg.save_config(c, self.path)
        loaded = cfg.load_config(self.path)
        self.assertEqual(loaded, c)
        self.assertEqual([x.name for x in loaded.active_cameras()], ["Garagem"])

    @unittest.skipIf(sys.platform.startswith("win"), "permissões POSIX")
    def test_file_is_private(self):
        cfg.save_config(cfg.Config(), self.path)
        mode = stat.S_IMODE(os.stat(self.path).st_mode)
        self.assertEqual(mode, 0o600)

    def test_invalid_values_fall_back(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(
            json.dumps({"layout": 7, "reconnect_seconds": "abc", "cameras": [1, {"url": "x"}]})
        )
        c = cfg.load_config(self.path)
        self.assertEqual(c.layout, cfg.DEFAULT_LAYOUT)
        self.assertEqual(c.reconnect_seconds, cfg.DEFAULT_RECONNECT_SECONDS)
        self.assertEqual(len(c.cameras), 1)

    def test_corrupt_file_is_backed_up(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ isso não é json")
        c = cfg.load_config(self.path)
        self.assertEqual(c.cameras, [])
        self.assertTrue(self.path.with_name("config.json.bak").exists())

    def test_rtsp_url_validation(self):
        self.assertTrue(cfg.is_valid_rtsp_url("rtsp://192.168.0.1:554/x"))
        self.assertTrue(cfg.is_valid_rtsp_url("rtsp://u:p@cam.local/stream?a=1"))
        self.assertFalse(cfg.is_valid_rtsp_url("http://192.168.0.1"))
        self.assertFalse(cfg.is_valid_rtsp_url("rtsp://"))
        self.assertFalse(cfg.is_valid_rtsp_url(""))

    def test_config_dir_linux_default(self):
        with mock.patch.object(sys, "platform", "linux"), mock.patch.dict(
            os.environ, {}, clear=False
        ):
            os.environ.pop("XDG_CONFIG_HOME", None)
            self.assertEqual(cfg.config_dir(), Path.home() / ".config" / "rtspviewer")

    def test_config_dir_windows(self):
        with mock.patch.object(sys, "platform", "win32"), mock.patch.dict(
            os.environ, {"APPDATA": r"C:\Users\x\AppData\Roaming"}
        ):
            self.assertEqual(cfg.config_dir().name, "rtspviewer")
            self.assertIn("AppData", str(cfg.config_dir()))


class LayoutTests(unittest.TestCase):
    def test_layouts_cover_every_slot(self):
        self.assertEqual(sorted(LAYOUT_GRIDS), [1, 2, 4, 8, 9, 10, 12])
        for n, (rows, cols) in LAYOUT_GRIDS.items():
            self.assertGreaterEqual(rows * cols, n)
            positions = {position_for(i, n) for i in range(n)}
            self.assertEqual(len(positions), n)

    def test_unknown_layout(self):
        with self.assertRaises(ValueError):
            grid_for(5)


if __name__ == "__main__":
    unittest.main()
