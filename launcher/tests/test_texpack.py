"""AI textures: pinned downloads, safe unpacking, which pack the game gets."""
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_texpack as T  # noqa: E402


class TexPackTest(unittest.TestCase):
    def test_dump_workers_default_and_override(self):
        with mock.patch.dict(os.environ, {"ES_DUMP_JOBS": "2"}):
            self.assertEqual(T.dump_workers(), 2)
        with mock.patch.dict(os.environ, {"ES_DUMP_JOBS": "99"}):
            self.assertEqual(T.dump_workers(), 4)
        with mock.patch.dict(os.environ, {"ES_DUMP_JOBS": "0"}):
            self.assertEqual(T.dump_workers(), 1)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ES_DUMP_JOBS", None)
            self.assertTrue(1 <= T.dump_workers() <= 4)

    def test_every_tool_is_pinned_by_sha256_and_https(self):
        for key, tools in T.TOOLS.items():
            self.assertEqual({t.name for t in tools}, {"waifu2x", "realesrgan"}, key)
            for t in tools:
                self.assertTrue(t.url.startswith("https://github.com/"), t.url)
                self.assertRegex(t.sha256, r"^[0-9a-f]{64}$")

    def test_model_choice_and_tools(self):
        self.assertEqual(T.wanted_model({}), "avideo4")                  # the default pack
        self.assertEqual(T.wanted_model({"texpack_model": "dat2"}), "dat2")
        self.assertEqual(T.wanted_model({"texpack_model": "nonsense"}), "avideo4")
        for key in T.TOOLS:
            self.assertEqual([t.name for t in T.tools_for(key, "avideo4")], ["realesrgan"])
            self.assertEqual([t.name for t in T.tools_for(key, "dat2")], ["waifu2x"])
        for t in T.TOOLS["linux-x86_64"] + T.TOOLS["windows-x86_64"]:
            if t.name == "realesrgan":                                     # official release of the model's author
                self.assertIn("/xinntao/Real-ESRGAN/releases/", t.url)
                self.assertEqual(t.dest, "realesrgan")
        self.assertTrue(T.uses_gpu("avideo4"))
        with mock.patch.object(T, "platform_key", return_value="linux-x86_64"):
            self.assertEqual(T.download_size_mb("avideo4"), 45)        # no ONNX Runtime, no 48 MB model

    def test_pack_model_and_rebuild(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            self.assertFalse(T.needs_rebuild(data, {}))                 # nothing built yet
            (data / "textures").mkdir()
            (data / "textures" / T.COMPLETE_MARKER).write_text('{"textures": 3}')   # a pack from before the model was recorded
            self.assertEqual(T.pack_model(data), "dat2")
            self.assertTrue(T.needs_rebuild(data, {}))                  # default is avideo4: replaced, never mixed
            self.assertFalse(T.needs_rebuild(data, {"texpack_model": "dat2"}))
            (data / "textures" / T.COMPLETE_MARKER).write_text('{"textures": 3, "model": "avideo4"}')
            self.assertFalse(T.needs_rebuild(data, {}))

    def test_job_rebuild_removes_the_old_pack(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            (data / "textures").mkdir()
            (data / "textures" / T.COMPLETE_MARKER).write_text('{"model": "dat2"}')
            (data / "textures" / "a.png").write_bytes(b"x")
            job = T.Job(data, Path("x"), {"texpack_model": "avideo4"})
            with mock.patch.object(T, "ensure_tools", side_effect=T.Cancelled("stop")):
                with self.assertRaises(T.Cancelled):
                    job.run()
            self.assertFalse((data / "textures").exists())

    def test_unsupported_platform_has_no_key(self):
        with mock.patch("platform.machine", return_value="aarch64"):
            self.assertIsNone(T.platform_key())
        with mock.patch("platform.machine", return_value="x86_64"), mock.patch.object(sys, "platform", "linux"):
            self.assertEqual(T.platform_key(), "linux-x86_64")

    def test_unpack_refuses_a_path_outside_the_folder(self):
        with tempfile.TemporaryDirectory() as td:
            z = Path(td) / "evil.zip"
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("../escape.txt", "x")
            with self.assertRaises(T.TexPackError):
                T.unpack(z, Path(td) / "out")
            self.assertFalse((Path(td) / "escape.txt").exists())

    def test_download_refuses_a_wrong_hash(self):
        class R(io.BytesIO):
            headers = {"Content-Length": "3"}
            def __enter__(self): return self
            def __exit__(self, *a): pass
        with tempfile.TemporaryDirectory() as td, mock.patch("urllib.request.urlopen", return_value=R(b"abc")):
            with self.assertRaises(T.TexPackError):
                T.download("https://example.invalid/x.zip", "0" * 64, Path(td) / "x.zip")
            self.assertFalse((Path(td) / "x.zip").exists())

    def test_ssl_context_adds_the_system_bundle(self):
        ctx = mock.Mock()
        with tempfile.TemporaryDirectory() as td, mock.patch("ssl.create_default_context", return_value=ctx), \
                mock.patch.object(T.sys, "platform", "linux"):
            bundle = Path(td) / "ca.crt"
            bundle.write_text("x")
            self.assertIs(T.ssl_context((str(Path(td) / "missing.crt"), str(bundle))), ctx)
        ctx.load_verify_locations.assert_called_once_with(cafile=str(bundle))
        import ssl
        self.assertEqual(T.ssl_context(()).verify_mode, ssl.CERT_REQUIRED)   # never turned off

    def test_ssl_context_falls_back_to_certifi(self):
        ctx = mock.Mock()
        certifi = mock.Mock(where=lambda: "/packed/cacert.pem")
        with mock.patch("ssl.create_default_context", return_value=ctx), mock.patch.object(T.sys, "platform", "linux"), \
                mock.patch.dict("sys.modules", {"certifi": certifi}):
            T.ssl_context(("/nowhere/ca.crt",))
        ctx.load_verify_locations.assert_called_once_with(cafile="/packed/cacert.pem")

    def test_avideo4_uses_lanczos_when_the_tool_gives_nothing(self):
        from PIL import Image
        mk = T.load_builder()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "dump").mkdir(); (d / "out").mkdir(); (d / "tmp").mkdir()
            Image.new("RGBA", (1, 1), (10, 20, 30, 128)).save(d / "dump" / "a.png")
            tool = d / "tool"; tool.write_text(""); tool.chmod(0o755)
            a = mock.Mock(dump=str(d / "dump"), out=str(d / "out"), tmp=str(d / "tmp"), tool=str(tool),
                          ncnn_model="m", progress=None, cancelled=lambda: False)
            with mock.patch.object(mk, "ncnn_items", return_value={}):
                st = mk.avideo4_pack(a, ["a.png"])
            self.assertEqual((st["failed"], st["lanczos"], st["done"]), ([], ["a.png"], 1))
            with Image.open(d / "out" / "a.png") as im:
                self.assertEqual(im.size, (4, 4))

    def test_pack_env(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            self.assertEqual(T.pack_env(data, {"texpack": "on"}), {})               # no pack folder: the game finds none
            (data / "textures").mkdir()
            self.assertIn("textures-disabled", T.pack_env(data, {"texpack": "off"})["EMOTIONALSENSE_TEX_PACK"])
            self.assertNotIn("EMOTIONALSENSE_TEX_QUEUE", T.pack_env(data, {"texpack": "off"}))
            self.assertIn("textures-disabled", T.pack_env(data, {"texpack": "on"})["EMOTIONALSENSE_TEX_PACK"])  # unfinished
            (data / "textures" / T.COMPLETE_MARKER).write_text("{}")
            env = T.pack_env(data, {"texpack": "on"})
            self.assertEqual(env["EMOTIONALSENSE_TEX_PACK"], str(data / "textures"))
            self.assertEqual(env["EMOTIONALSENSE_TEX_QUEUE"], str(data / "texqueue"))
            self.assertEqual(T.pack_env(data, {"texture_pack": "/x"}), {"EMOTIONALSENSE_TEX_PACK": "/x"})

    def test_queue_count(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            self.assertEqual(T.queue_count(data), 0)
            (data / "texqueue").mkdir()
            (data / "texqueue" / ("a" * 16 + ".png")).write_bytes(b"x")
            self.assertEqual(T.queue_count(data), 1)

    def test_onnx_pins(self):
        self.assertRegex(T.MODEL_SHA256, r"^[0-9a-f]{64}$")
        self.assertTrue(T.MODEL_URL.startswith("https://github.com/Phhofm/models/"))
        for variant, wheels in T.ORT.items():
            for (system, tag), (url, sha, mb) in wheels.items():
                self.assertTrue(url.startswith("https://files.pythonhosted.org/"), url)
                self.assertRegex(sha, r"^[0-9a-f]{64}$")
                self.assertIn(tag, url)
        self.assertIn(("linux", "cp313"), T.ORT["cpu"])          # the frozen launcher is Python 3.13
        self.assertIn(("windows", "cp313"), T.ORT["dml"])

    def test_ort_variant(self):
        with mock.patch.object(sys, "platform", "win32"):
            self.assertEqual(T.system_name(), "windows")
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(T, "cuda_present", return_value=False):
            self.assertEqual(T.ort_variant(), "cpu")
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(T, "cuda_present", return_value=True), \
                mock.patch.object(T, "py_tag", return_value="cp313"):
            self.assertEqual(T.ort_variant(), "cuda")

    def test_cuda_hint(self):
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(T, "cuda_present", return_value=False), \
                mock.patch("os.path.exists", return_value=True), mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ES_ORT_PATH", None)
            self.assertTrue(T.cuda_hint())
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(T, "cuda_present", return_value=True), \
                mock.patch("os.path.exists", return_value=True):
            self.assertFalse(T.cuda_hint())
        with mock.patch.object(sys, "platform", "win32"):
            self.assertFalse(T.cuda_hint())

    def test_ensure_ort_unpacks_the_pinned_wheel(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            whl = io.BytesIO()
            with zipfile.ZipFile(whl, "w") as z:
                z.writestr("onnxruntime/__init__.py", "MARK = 1\n")
            blob = whl.getvalue()
            import hashlib
            sha = hashlib.sha256(blob).hexdigest()

            class R(io.BytesIO):
                headers = {"Content-Length": str(len(blob))}
                def __enter__(self): return self
                def __exit__(self, *a): pass
            fake = {"cpu": {(T.system_name(), T.py_tag()): ("https://files.pythonhosted.org/x.whl", sha, 1)}}
            saved = sys.modules.pop("onnxruntime", None)
            try:
                with mock.patch.dict(T.ORT, fake, clear=True), mock.patch.object(T, "cuda_present", return_value=False), \
                        mock.patch.object(T, "ort_variant", return_value="cpu"), \
                        mock.patch("urllib.request.urlopen", return_value=R(blob)):
                    mod = T.ensure_ort(data)
                self.assertEqual(mod.MARK, 1)
            finally:
                sys.modules.pop("onnxruntime", None)
                if saved:
                    sys.modules["onnxruntime"] = saved
                sys.path[:] = [p for p in sys.path if not p.startswith(td)]

    def test_routes_are_listed(self):
        routes = T.read_routes()
        self.assertIn(("boot", 460), routes)
        self.assertTrue(all((T.routes_dir() / (n + ".script")).exists() for n, _ in routes))
        self.assertTrue((T.routes_dir() / "profile.script").exists())


if __name__ == "__main__":
    unittest.main()


class ClassesTest(unittest.TestCase):
    """The texture classes are worked out on the player's machine: no list of the game's keys in the repository."""

    def test_classes_come_from_the_dump_and_are_saved_locally(self):
        import numpy as np
        from PIL import Image
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "texpack"))
        import make_tex_pack as mk
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            dump = d / "dump"
            (dump / "all").mkdir(parents=True)
            (dump / "play").mkdir()
            rng = np.random.default_rng(1)
            Image.fromarray(np.dstack([rng.integers(0, 255, (128, 256, 3), dtype=np.uint8), np.full((128, 256), 255, np.uint8)])).save(dump / "all" / "aaaaaaaaaaaaaaaa.png")
            Image.fromarray(np.full((16, 16, 4), 200, np.uint8)).save(dump / "all" / "bbbbbbbbbbbbbbbb.png")
            (dump / "play" / "index.txt").write_text("bbbbbbbbbbbbbbbb 3 16 16 3\n")
            a = type("A", (), {})()
            a.dump, a.classes = str(dump / "all"), str(d / "tex_classes.txt")
            got = mk.classes_for(a, ["aaaaaaaaaaaaaaaa.png", "bbbbbbbbbbbbbbbb.png"])
            self.assertEqual(got, {"aaaaaaaaaaaaaaaa": "illustration", "bbbbbbbbbbbbbbbb": "track"})
            self.assertEqual(mk.load_classes(a.classes), got)           # saved next to the data, keys only


class CompressedPackTest(unittest.TestCase):
    """Round 41g: a pack file may be a BC7 .estx; the PNG ones that can be converted are counted, the button-rule ones stay."""

    def test_convert_count_skips_estx_and_glyph_keys(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(T, "compress_wanted", return_value=True):
            data = Path(d)
            pk = data / "textures"
            pk.mkdir()
            for k in ("00000000000000a1", "00000000000000a2", "00000000000000a3", "00000000000000a4"):
                (pk / (k + ".png")).write_bytes(b"x")
            (pk / "00000000000000a2.estx").write_bytes(b"x")             # already converted
            (data / "glyph_keys.txt").write_text("00000000000000a3\n")      # repainted by the button rules
            self.assertEqual(T.convert_count(data), 2)                      # a1 and a4 (a3 stays PNG, a2 is done)
            self.assertEqual(T.pack_textures(data), 4)                      # a key with both files counts once
        with tempfile.TemporaryDirectory() as d, mock.patch.object(T, "compress_wanted", return_value=False):
            (Path(d) / "textures").mkdir()
            (Path(d) / "textures" / "00000000000000a1.png").write_bytes(b"x")
            self.assertEqual(T.convert_count(Path(d)), 0)                   # where BC7 is not wanted nothing converts

    def test_compress_pack_reads_the_converter_report(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(T, "compress_wanted", return_value=True):
            (Path(d) / "textures").mkdir()
            ok = mock.Mock(returncode=0, stdout="compressed 7, failed 0\n", stderr="")
            with mock.patch.object(T.subprocess, "run", return_value=ok) as run:
                self.assertEqual(T.compress_pack(Path(d), Path("/x/game")), 7)
            self.assertEqual(run.call_args[0][0][1], "--compress-textures")
            bad = mock.Mock(returncode=1, stdout="compressed 3, failed 2\n", stderr="")
            with mock.patch.object(T.subprocess, "run", return_value=bad):
                with self.assertRaises(T.TexPackError):
                    T.compress_pack(Path(d), Path("/x/game"))


class SharedPackTest(unittest.TestCase):
    """Round 51d: one pack for every edition; the dump runs with the game of the edition the player has."""

    def test_glyph_keys_are_the_union_of_every_edition(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            (data / "editions" / "jp").mkdir(parents=True)
            (data / "editions" / "us200").mkdir()
            (data / "glyph_keys.txt").write_text("00000000000000a1\n")
            (data / "editions" / "jp" / "glyph_keys.txt").write_text("00000000000000b1\n00000000000000a1\n")
            (data / "editions" / "us200" / "glyph_keys.txt").write_text("00000000000000c1\n")
            self.assertEqual(T.glyph_keys(data), {"00000000000000a1", "00000000000000b1", "00000000000000c1"})
            self.assertEqual(T.glyph_keys(data / "nothing"), set())

    def test_pack_paths_are_the_root_for_any_edition(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            (data / "textures").mkdir()
            (data / "textures" / T.COMPLETE_MARKER).write_text("{}")
            env = T.pack_env(data, {"texpack": "on"})                        # the root is what every caller passes
            self.assertEqual(env["EMOTIONALSENSE_TEX_PACK"], str(data / "textures"))
            self.assertEqual(env["EMOTIONALSENSE_TEX_QUEUE"], str(data / "texqueue"))

    def test_scratch_layout_per_edition(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "data"
            for key in ("jp", "kr100"):
                e = T.es_edition.edition_dir(root, key)
                (e / "disc").mkdir(parents=True)
                (e / "module").mkdir()
                (e / "ms" / "PSP" / "SAVEDATA" / "X").mkdir(parents=True)
                (e / "ms" / "PSP" / "SAVEDATA" / "X" / "SD.BIN").write_bytes(b"s")
            (root / "editions" / "jp" / "disc_lba.txt").write_text("x")
            s = T.scratch_data(root, Path(d) / "s1", edition="jp")
            e = s / "editions" / "jp"
            self.assertTrue((e / "disc").is_symlink() and (e / "module").is_symlink())
            self.assertTrue((e / "ms" / "PSP" / "SAVEDATA" / "X" / "SD.BIN").is_file())   # a copy, not a link
            self.assertEqual((e / "disc_lba.txt").read_text(), "x")
            # an update edition: no disc of its own, the base's goes where the host looks; PBOOT/DATA ride in its ms
            u = root / "editions" / "kr102"
            (u / "module").mkdir(parents=True)
            (u / "ms" / "PSP" / "GAME" / "ULKS46236").mkdir(parents=True)
            (u / "ms" / "PSP" / "GAME" / "ULKS46236" / "DATA.TPA").write_bytes(b"d")
            s = T.scratch_data(root, Path(d) / "s2", ms=T.EMPTY, edition="kr102")
            self.assertTrue((s / "disc").is_symlink())                       # kr100's disc: the scratch root itself
            self.assertTrue((s / "editions" / "kr102" / "ms" / "PSP" / "GAME" / "ULKS46236" / "DATA.TPA").is_file())
            self.assertFalse(any((s / "editions" / "kr102" / "ms" / "PSP" / "SAVEDATA").glob("*")))

    def test_route_variant_and_poke_pointer(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(T, "routes_dir", return_value=Path(d)):
            (Path(d) / "menu.script").write_text("")
            (Path(d) / "menu_us200.script").write_text("")
            (Path(d) / "r.poke").write_text("*0xC8B30+0*+0xC*+0x7FC:0x42C80000\n")
            self.assertEqual(T.route_script("menu", "us200").name, "menu_us200.script")
            self.assertEqual(T.route_script("menu", "jp").name, "menu.script")
            self.assertEqual(T.route_poke("r", "kr100"), "*0xC8B30+0*+0xC*+0x7FC:0x42C80000")
            self.assertEqual(T.route_poke("r", "jp"), "*0xCA72C+0*+0xC*+0x7FC:0x42C80000")
            self.assertEqual(T.route_poke("none", "jp"), "")

    def test_app_ptr_matches_the_edition_tables(self):
        import re
        for key, ptr in T.APP_PTR.items():
            h = Path(__file__).resolve().parents[2] / "game" / "editions" / (key + ".h")
            m = re.search(r"#define ES_APP_PTR\s+0x([0-9A-Fa-f]+)u", h.read_text())
            self.assertEqual(int(m.group(1), 16), ptr, key)

    def test_build_textures_cli_reaches_the_prepared_check(self):
        """`--build-textures` on a folder with nothing prepared answers "not ready" (it used to die on a missing import)."""
        import es_main
        with tempfile.TemporaryDirectory() as d, mock.patch.object(es_main, "t", lambda k, **kw: k):
            a = type("A", (), {"edition": "jp"})()
            self.assertEqual(es_main._build_textures(Path(d), Path(d), {}, a), 2)
