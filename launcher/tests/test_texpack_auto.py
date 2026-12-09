"""Round 56: the background upscaler that runs beside the game (es_texpack.AutoUpscaler)."""
import json
import os
import subprocess
import sys
import threading
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_main  # noqa: E402
import es_texpack as T  # noqa: E402


def make_data(d: Path, n_queue: int = 3, model: str = "avideo4") -> Path:
    (d / "textures").mkdir(parents=True)
    (d / "textures" / T.COMPLETE_MARKER).write_text(json.dumps({"textures": 1, "model": model}))
    (d / "texqueue").mkdir()
    for i in range(n_queue):
        f = d / "texqueue" / f"{i:016x}.png"
        f.write_bytes(b"png")
        os.utime(f, (time.time() - 60,) * 2)
    return d


def fake_build(data, src, tools, model, which="avideo4", out=None, background=False, **kw):
    assert background and out is not None and which == "avideo4"
    out.mkdir(parents=True, exist_ok=True)
    for f in Path(src).glob("*.png"):          # the "upscale": a file of the same name in the staging folder
        (out / f.name).write_bytes(b"4x")
    return 1


class Auto(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = make_data(Path(self.tmp.name))
        self.cfg = {"texpack": "on", "texpack_auto": "on"}
        p = [mock.patch.object(T, "build_pack", fake_build), mock.patch.object(T, "tools_ready", lambda d: True),
             mock.patch.object(T, "ensure_tools_present", lambda d: {}), mock.patch.object(T, "platform_key", lambda: "linux-x86_64")]
        for x in p:
            x.start()
            self.addCleanup(x.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_wanted_only_with_pack_on_built_small_model_and_option(self):
        self.assertTrue(T.auto_wanted(self.data, self.cfg))
        self.assertTrue(T.auto_wanted(self.data, {"texpack": "on"}))                      # the default is on
        self.assertFalse(T.auto_wanted(self.data, {"texpack": "off"}))
        self.assertFalse(T.auto_wanted(self.data, dict(self.cfg, texpack_auto="off")))
        self.assertFalse(T.auto_wanted(self.data, dict(self.cfg, texture_pack="/x")))
        with mock.patch.dict(os.environ, {T.AUTO_ENV: "off"}):
            self.assertFalse(T.auto_wanted(self.data, self.cfg))
        self.assertFalse(T.auto_wanted(Path(self.tmp.name) / "nowhere", self.cfg))
        with tempfile.TemporaryDirectory() as d2:
            self.assertFalse(T.auto_wanted(make_data(Path(d2) / "x", model="dat2"), dict(self.cfg, texpack_model="dat2")))
        self.assertEqual(es_main.CONFIG_DEFAULTS["texpack_auto"], "on")

    def test_start_auto_is_none_when_not_wanted(self):
        self.assertIsNone(T.start_auto(self.data, Path("g"), {"texpack": "off"}))
        self.assertIsNone(T.start_auto(self.data, Path("g"), dict(self.cfg, texpack_auto="off")))

    def test_processes_queue_bumps_added_and_stops_with_the_game(self):
        u = T.AutoUpscaler(self.data, None, self.cfg, period=0.05, batch=2)
        u.start()
        deadline = time.time() + 5
        while list((self.data / "texqueue").glob("*.png")) and time.time() < deadline:
            time.sleep(0.02)
        u.stop(5)
        self.assertFalse(u.is_alive())
        self.assertEqual(sorted(p.name for p in (self.data / "textures").glob("*.png")), [f"{i:016x}.png" for i in range(3)])
        self.assertEqual(list((self.data / "texqueue").glob("*.png")), [])
        self.assertGreaterEqual(int((self.data / "textures" / T.ADDED_MARKER).read_text()), 2)   # two batches: 2 + 1
        self.assertFalse((self.data / T.STAGE_DIR).exists() or (self.data / T.BATCH_DIR).exists())
        self.assertTrue(T.pack_built(self.data))                                                  # the marker survived

    def test_stop_leaves_the_rest_queued_and_never_runs_after_stop(self):
        u = T.AutoUpscaler(self.data, None, self.cfg, period=30)
        u.halt.set()
        u.run()                                                                                    # returns at once
        self.assertEqual(len(list((self.data / "texqueue").glob("*.png"))), 3)
        self.assertFalse((self.data / "textures" / T.ADDED_MARKER).exists())

    def test_young_files_wait_and_files_already_in_the_pack_are_dropped(self):
        q = self.data / "texqueue"
        (q / "ffffffffffffffff.png").write_bytes(b"png")                                           # just written by the game
        (self.data / "textures" / "0000000000000000.estx").write_bytes(b"x")                       # done before
        u = T.AutoUpscaler(self.data, None, self.cfg, min_age=3.0)
        got = [p.name for p in u.pending()]
        self.assertEqual(got, ["0000000000000001.png", "0000000000000002.png"])
        self.assertFalse((q / "0000000000000000.png").exists())

    def test_failures_stop_after_three_and_keep_the_queue(self):
        def boom(*a, **k):
            raise T.TexPackError("no gpu")
        logs = []
        with mock.patch.object(T, "build_pack", boom):
            u = T.AutoUpscaler(self.data, None, self.cfg, period=0.05, log=logs.append)
            u.start()
            u.join(5)
        self.assertFalse(u.is_alive())
        self.assertEqual(len([l for l in logs if "no gpu" in l]), 3)
        self.assertEqual(len(list((self.data / "texqueue").glob("*.png"))), 3)
        self.assertFalse((self.data / T.STAGE_DIR).exists())

    # -- round 64: only outside a match --------------------------------------------------------------------

    def scene(self, text):
        T.write_atomic(self.data / "texqueue" / T.SCENE_FILE, text)

    def status(self):
        try:
            return (self.data / "texqueue" / T.STATUS_FILE).read_text().split()
        except OSError:
            return None

    def wait_for(self, cond, secs=5.0):
        end = time.time() + secs
        while not cond() and time.time() < end:
            time.sleep(0.02)
        return cond()

    def queued(self):
        return len(list((self.data / "texqueue").glob("*.png")))

    def test_no_batch_during_a_match_and_it_starts_at_once_when_the_match_is_over(self):
        self.scene("play\n")
        u = T.AutoUpscaler(self.data, None, self.cfg, period=30, tick=0.05, boot_wait=0)
        u.start()
        time.sleep(0.5)
        self.assertEqual(self.queued(), 3)                                   # nothing taken during the match
        self.assertFalse((self.data / "textures" / T.ADDED_MARKER).exists())
        self.scene("out\n")                                                  # the match is over: no 30 s wait
        self.assertTrue(self.wait_for(lambda: self.queued() == 0, 3))
        self.assertTrue(self.wait_for(lambda: (self.status() or [""])[0] == "done"))
        u.stop(5)
        self.assertEqual(self.status()[:2], ["done", "3"])                   # the toast's last word: 3 textures made

    def test_a_match_in_the_middle_of_a_batch_kills_the_tool_and_leaves_the_queue_intact(self):
        started, procs = threading.Event(), []

        def slow_build(data, src, tools, model, which="avideo4", out=None, background=False, cancelled=lambda: False,
                       on_spawn=None, **kw):
            p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])     # the upscaler tool
            procs.append(p)
            on_spawn(p)
            started.set()
            p.wait()
            if cancelled():
                raise T.Cancelled("cancelled")
            out.mkdir(parents=True, exist_ok=True)
            for f in Path(src).glob("*.png"):
                (out / f.name).write_bytes(b"4x")
            return 1

        self.scene("out\n")
        logs = []
        with mock.patch.object(T, "build_pack", slow_build):
            u = T.AutoUpscaler(self.data, None, self.cfg, period=30, tick=0.05, boot_wait=0, log=logs.append)
            u.start()
            self.assertTrue(started.wait(5))
            self.assertEqual(self.status()[:2], ["run", "3"])
            t0 = time.time()
            self.scene("play\n")                                              # a match begins in the middle of the batch
            self.assertTrue(self.wait_for(lambda: procs[0].poll() is not None, 3))
            self.assertLess(time.time() - t0, 2)
            self.assertTrue(self.wait_for(lambda: (self.status() or [""])[0] == "idle"))
            self.assertEqual(self.queued(), 3)                                   # the queue is intact
            self.assertEqual(list((self.data / "textures").glob("*.png")), [])   # nothing partial in the pack
            self.assertFalse((self.data / T.STAGE_DIR).exists() or (self.data / T.BATCH_DIR).exists())
            time.sleep(0.4)
            self.assertEqual(len(procs), 1)                                      # and no new batch during the match
            started.clear()
            self.scene("out\n")                                                  # resumes at once outside it
            self.assertTrue(started.wait(5))
            self.assertEqual(len(procs), 2)
            procs[1].kill()
            u.halt.set()
            u.stop(5)
        self.assertTrue(any("batch interrupted by a match" in l for l in logs))

    def test_without_a_scene_file_it_runs_as_before_and_a_stale_one_is_cleared_at_spawn(self):
        self.assertFalse(T.game_in_match(self.data))
        self.scene("play\n")
        T.write_atomic(self.data / "texqueue" / T.STATUS_FILE, "run 1 1\n")
        with mock.patch.object(es_main, "_spawn", lambda *a, **k: mock.Mock()), mock.patch.object(T, "start_auto", lambda *a, **k: None):
            es_main.spawn_game(["g"], {}, self.data, cfg=self.cfg)
        self.assertFalse((self.data / "texqueue" / T.SCENE_FILE).exists() or (self.data / "texqueue" / T.STATUS_FILE).exists())
        self.assertFalse(T.game_in_match(self.data))
        (self.data / "texqueue" / T.SCENE_FILE).write_text("garbage")
        self.assertFalse(T.game_in_match(self.data))

    def test_finish_game_stops_it(self):
        p = mock.Mock()
        p.sync_log = None
        p.auto = T.AutoUpscaler(self.data, None, self.cfg, period=0.05)
        p.auto.start()
        es_main.finish_game(p)
        self.assertFalse(p.auto.is_alive())


if __name__ == "__main__":
    unittest.main()
