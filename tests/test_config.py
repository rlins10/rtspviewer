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

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data))

    def test_missing_file_gives_defaults(self):
        c = cfg.load_config(self.path)
        self.assertEqual(len(c.groups), 1)
        self.assertEqual(c.groups[0].name, cfg.DEFAULT_GROUP_NAME)
        self.assertEqual(c.groups[0].layout, cfg.DEFAULT_LAYOUT)
        self.assertEqual(c.rotate_seconds, 0)
        self.assertFalse(c.has_active_cameras())

    def test_round_trip_with_groups(self):
        c = cfg.Config(
            groups=[
                cfg.Group(
                    "Entrada",
                    9,
                    [
                        cfg.Camera("Garagem", "rtsp://u:p@192.168.0.10:554/s1"),
                        cfg.Camera("Quintal", "rtsp://192.168.0.11/s2", enabled=False),
                    ],
                ),
                cfg.Group("Estoque", 2, [cfg.Camera("Doca", "rtsp://192.168.0.12/s1")]),
            ],
            reconnect_seconds=7,
            rotate_seconds=20,
        )
        cfg.save_config(c, self.path)
        loaded = cfg.load_config(self.path)
        self.assertEqual(loaded, c)
        self.assertEqual([x.name for x in loaded.groups[0].active_cameras()], ["Garagem"])
        self.assertTrue(loaded.has_active_cameras())

    def test_copy_is_independent(self):
        c = cfg.Config(groups=[cfg.Group("A", 4, [cfg.Camera("x", "rtsp://h/1")])])
        d = c.copy()
        d.groups[0].cameras.append(cfg.Camera("y", "rtsp://h/2"))
        self.assertEqual(len(c.groups[0].cameras), 1)

    def test_migrates_version_1(self):
        self._write(
            {
                "version": 1,
                "layout": 9,
                "reconnect_seconds": 3,
                "cameras": [{"name": "Garagem", "url": "rtsp://h/1", "enabled": True}],
            }
        )
        c = cfg.load_config(self.path)
        self.assertEqual(len(c.groups), 1)
        self.assertEqual(c.groups[0].name, cfg.DEFAULT_GROUP_NAME)
        self.assertEqual(c.groups[0].layout, 9)
        self.assertEqual(c.groups[0].cameras[0].name, "Garagem")
        self.assertEqual(c.reconnect_seconds, 3)
        self.assertEqual(c.rotate_seconds, 0)

    @unittest.skipIf(sys.platform.startswith("win"), "permissões POSIX")
    def test_file_is_private(self):
        cfg.save_config(cfg.Config(), self.path)
        mode = stat.S_IMODE(os.stat(self.path).st_mode)
        self.assertEqual(mode, 0o600)

    def test_invalid_values_fall_back(self):
        self._write(
            {"layout": 7, "reconnect_seconds": "abc", "cameras": [1, {"url": "x"}]}
        )
        c = cfg.load_config(self.path)
        self.assertEqual(c.groups[0].layout, cfg.DEFAULT_LAYOUT)
        self.assertEqual(c.reconnect_seconds, cfg.DEFAULT_RECONNECT_SECONDS)
        self.assertEqual(len(c.groups[0].cameras), 1)

    def test_boolean_is_not_a_layout(self):
        self._write({"groups": [{"name": "A", "layout": True}]})
        self.assertEqual(cfg.load_config(self.path).groups[0].layout, cfg.DEFAULT_LAYOUT)

    def test_group_defaults_and_cleanup(self):
        self._write({"groups": [{"layout": 12}, "lixo", {"name": "  B  ", "layout": 99}]})
        c = cfg.load_config(self.path)
        self.assertEqual([g.name for g in c.groups], ["Grupo 1", "B"])
        self.assertEqual([g.layout for g in c.groups], [12, cfg.DEFAULT_LAYOUT])

    def test_empty_groups_list_gets_default_group(self):
        self._write({"groups": []})
        self.assertEqual(len(cfg.load_config(self.path).groups), 1)

    def test_values_are_clamped(self):
        self._write({"rotate_seconds": 999999, "reconnect_seconds": 0, "groups": []})
        c = cfg.load_config(self.path)
        self.assertEqual(c.rotate_seconds, cfg.MAX_ROTATE_SECONDS)
        self.assertEqual(c.reconnect_seconds, cfg.MIN_RECONNECT_SECONDS)
        self._write({"rotate_seconds": -5})
        self.assertEqual(cfg.load_config(self.path).rotate_seconds, 0)

    def test_corrupt_file_is_backed_up(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ isso não é json")
        c = cfg.load_config(self.path)
        self.assertFalse(c.has_active_cameras())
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
