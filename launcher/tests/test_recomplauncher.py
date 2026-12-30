"""RecompLauncher support (round 37): recomplauncher.json settings, Big Picture start, prepared.json marker."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_edition  # noqa: E402
import es_main  # noqa: E402
import es_prepare  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
VALUES = {"fever": es_main.FEVER_VALUES, "score": es_main.SCORE_VALUES, "speed": es_main.SPEED_VALUES,
          "confirm": es_main.CONFIRM_VALUES, "refresh": es_main.REFRESH_VALUES,
          "button_style": es_main.BUTTON_STYLE_VALUES, "triggers_2t": es_main.TRIGGERS_2T_VALUES,
          "audio_output": es_main.AUDIO_OUTPUT_VALUES, "keysounds": es_main.KEYSOUNDS_VALUES, "audio_buf": es_main.AUDIO_BUF_VALUES,
          "start_mode": es_main.START_MODE_VALUES, "bga_smooth": es_main.BGA_VALUES, "video_upscale": ("on", "off"),
          "present_filter": es_main.PRESENT_FILTER_VALUES, "aa": es_main.AA_VALUES, "tex_upscale": es_main.TEX_UPSCALE_VALUES, "high_fps": es_main.HIGH_FPS_MODES,
          "high_fps_effects": es_main.HIGH_FPS_VALUES, "texpack": ("off", "on"), "texpack_model": es_main.TEXPACK_MODEL_VALUES, "texpack_auto": es_main.APP_UPDATE_VALUES, "vrr": es_main.VRR_VALUES, "app_update_check": es_main.APP_UPDATE_VALUES,
          "edition": ("auto",) + tuple(es_edition.EDITIONS)}


class Manifest(unittest.TestCase):
    def setUp(self):
        self.m = json.loads((ROOT / "recomplauncher.json").read_text(encoding="utf-8"))
        self.by_id = {s["id"]: s for s in self.m["settings"]}

    def test_offset_sliders_match_the_launcher(self):
        for key, (lo, hi) in es_main.OFFSET_RANGES.items():
            s = self.by_id[key]
            self.assertEqual((s["slider"]["key"], s["slider"]["min"], s["slider"]["max"]), (key, lo, hi))
            self.assertEqual(json.loads(s["defaults"][key]), es_main.CONFIG_DEFAULTS[key])
            self.assertEqual((es_main.offset_value(key, hi), es_main.offset_value(key, hi + 1), es_main.offset_value(key, "x")), (hi, 0, 0))

    def test_button_style_and_triggers_are_settings(self):
        for sid in ("button_style", "triggers_2t", "keysounds", "audio_output", "audio_buf"):
            self.assertIn(sid, self.by_id)

    def test_every_choice_is_a_value_the_launcher_accepts(self):
        for sid, vals in VALUES.items():
            if sid not in self.by_id:
                continue
            got = [json.loads(c["set"][sid]) for c in self.by_id[sid]["choices"]]
            for v in got:
                self.assertIn(v, vals, sid)
            self.assertEqual(json.loads(self.by_id[sid]["defaults"][sid]), es_main.CONFIG_DEFAULTS[sid], sid)

    def test_key_and_controller_lists_match_the_launcher(self):
        import es_keymap as km
        written = km.to_file("", "")
        for sid, prefix, actions, pad in (("keys", "kb_", km.SHOWN, False), ("pad", "pad_", km.PAD_ACTIONS, True)):
            b, d = self.by_id[sid]["bindings"], self.by_id[sid]["defaults"]
            self.assertEqual([a["key"] for a in b["actions"]], [prefix + a for a in actions])
            self.assertEqual([a.get("pad", False) for a in b["actions"]], [pad] * len(actions))
            self.assertEqual(d, {prefix + a: written[prefix + a] for a in actions})
            self.assertEqual(b["max"], 1)

    def test_edition_setting_lists_every_edition_and_there_is_no_update_option(self):
        got = [json.loads(c["set"]["edition"]) for c in self.by_id["edition"]["choices"]]
        self.assertEqual(got, ["auto"] + list(es_edition.EDITIONS))
        self.assertNotIn("update", self.by_id)

    def test_one_dump_per_retail_disc_and_no_psn(self):
        # a PSN dump decrypted by the player has a CRC of its own (and the schema has no entry without one), so it is not listed
        dumps = self.m["inputs"][0]["dumps"]
        self.assertEqual([d["crc32"] for d in dumps], ["d3ed5d32", "8fd5d732", "ff14bcc6"])
        for d in dumps:
            self.assertRegex(d["crc32"], r"^[0-9a-f]{8}$")

    def test_new_settings_cover_all_values(self):
        for sid in ("button_style", "triggers_2t"):
            got = {json.loads(c["set"][sid]) for c in self.by_id[sid]["choices"]}
            self.assertEqual(got, set(VALUES[sid]))


    def test_ai_pack_settings_and_setup_tick(self):
        for sid in ("texpack", "texpack_model", "texpack_auto"):
            got = {json.loads(c["set"][sid]) for c in self.by_id[sid]["choices"]}
            self.assertEqual(got, set(VALUES[sid]), sid)
            self.assertEqual(self.by_id[sid]["group"], "Video")
        self.assertEqual(self.by_id["texpack_model"]["when"], {"texpack": '"on"'})
        self.assertEqual(self.by_id["texpack_auto"]["when"], {"texpack": '"on"'})
        opts = self.m["prepare"]["options"]
        self.assertEqual([o["id"] for o in opts], ["ai_pack"])
        self.assertRegex(opts[0]["id"], r"^[a-z0-9_]+$")
        self.assertTrue(opts[0]["license"]["url"].startswith("https://"))
        # the tick's args must parse together with the prepare args, and the pack must not gate "done"
        import argparse
        with mock.patch.object(argparse.ArgumentParser, "error", side_effect=SystemExit(2)), \
             mock.patch.object(es_main, "_build_textures", return_value=0) as bt, \
             mock.patch.object(es_prepare, "Preparer") as P, mock.patch.dict(os.environ), mock.patch.object(tempfile, "tempdir", None), tempfile.TemporaryDirectory() as td:
            P.return_value.is_prepared.return_value = True
            argv = [a.replace("{input:game}", "x.iso").replace("{data}", td) for a in self.m["prepare"]["args"]]
            rc = es_main.main(argv + opts[0]["args"] + ["--kit", td])
        self.assertEqual(rc, 0)
        bt.assert_called_once()
        self.assertTrue(all("texpack" not in d and "tex" not in d for d in self.m["prepare"]["done"]))


class ProgressScale(unittest.TestCase):
    def test_the_pack_takes_the_second_half_of_the_bar(self):
        import io
        out = io.StringIO()
        es_main.ProgressLines(out, lo=0.0, hi=0.5).emit(1.0, "prep")
        es_main.ProgressLines(out, lo=0.5).emit(0.5, "pack")
        self.assertEqual(out.getvalue().split("\n")[:2], ["progress 0.500 prep", "progress 0.750 pack"])


class BigPicture(unittest.TestCase):
    def fs(self, mode, rl_mode):
        cfg = dict(es_main.CONFIG_DEFAULTS, start_mode=mode)
        env = dict(os.environ)
        env.pop("RECOMPLAUNCHER_MODE", None)
        if rl_mode:
            env["RECOMPLAUNCHER_MODE"] = rl_mode
        with mock.patch.dict("os.environ", env, clear=True):
            return es_main.game_command(Path("/x/g"), Path("/d"), cfg)[1]["EMOTIONALSENSE_FULLSCREEN"]

    def test_last_in_big_picture_is_full_screen(self):
        self.assertEqual(self.fs("last", "bigpicture"), "1")

    def test_last_otherwise_stays_auto(self):
        self.assertEqual(self.fs("last", None), "auto")
        self.assertEqual(self.fs("last", "desktop"), "auto")

    def test_named_option_wins_over_big_picture(self):
        self.assertEqual(self.fs("window", "bigpicture"), "0")
        self.assertEqual(self.fs("fullscreen", "bigpicture"), "1")


class PreparedMarker(unittest.TestCase):
    def test_done_is_the_marker_the_cli_writes_for_every_edition(self):
        m = json.loads((ROOT / "recomplauncher.json").read_text(encoding="utf-8"))
        self.assertEqual(m["prepare"]["done"], ["{data}/" + es_main.PREPARED_MARKER])

    def test_marker_lists_the_prepared_editions_and_goes_when_none_is_left(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td) / "d"
            f = data / es_main.PREPARED_MARKER
            es_main.mark_prepared(data, "us200")
            es_main.mark_prepared(data, "kr100")
            self.assertEqual(json.loads(f.read_text()), {"editions": ["kr100", "us200"]})
            es_main.mark_prepared(data, "us200", done=False)
            self.assertEqual(json.loads(f.read_text()), {"editions": ["kr100"]})
            self.assertFalse((data / "prepared.json").exists())      # KR 1.00's own marker is not touched
            es_main.mark_prepared(data, "kr100", done=False)
            self.assertFalse(f.exists())
            f.parent.mkdir(exist_ok=True)
            f.write_text("not json")
            es_main.mark_prepared(data, "jp")
            self.assertEqual(json.loads(f.read_text()), {"editions": ["jp"]})

    def test_marker_is_removed_before_a_rebuild_and_stays_gone_if_it_is_interrupted(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            (data / "prepared.json").write_text(json.dumps({"launcher": {"version_full": "old"}, "iso": {"sha256": "a"}}))
            p = es_prepare.Preparer(es_prepare.PrepareOptions(iso=Path("x.iso"), data_dir=data, kit_dir=data))
            kit = mock.Mock()
            seen = []
            def boom(*a):
                seen.append((data / "prepared.json").exists())
                raise es_prepare.PipelineError("interrupted")
            with mock.patch.object(es_prepare.es_build, "Kit", return_value=kit), \
                 mock.patch.object(p, "verify", return_value={"sha256": "b"}), \
                 mock.patch.object(p, "extract", side_effect=boom), \
                 mock.patch.object(p, "launcher_stamp", return_value={"version_full": "new"}):
                with self.assertRaises(es_prepare.PipelineError):
                    p.run()
            self.assertEqual(seen, [False])
            self.assertFalse((data / "prepared.json").exists())

    def test_a_rejected_disc_keeps_the_marker(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            (data / "prepared.json").write_text("{}")
            p = es_prepare.Preparer(es_prepare.PrepareOptions(iso=Path("x.iso"), data_dir=data, kit_dir=data))
            with mock.patch.object(es_prepare.es_build, "Kit", return_value=mock.Mock()), \
                 mock.patch.object(p, "verify", side_effect=es_prepare.PipelineError("bad disc")):
                with self.assertRaises(es_prepare.PipelineError):
                    p.run()
            self.assertTrue((data / "prepared.json").exists())


if __name__ == "__main__":
    unittest.main()
