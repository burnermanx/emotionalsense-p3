"""The program's update checker (round 52): version rules, SHA256SUMS, the 24 h rule, skipping, startup, and the file swaps
against a fake release served from a local http.server (never GitHub)."""
import hashlib
import http.server
import io
import json
import os
import sys
import tarfile
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_appupdate as au  # noqa: E402
import es_main  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA_NAME = "EmotionalSense-P3-data"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def make_tar(files: dict) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in files.items():
            ti = tarfile.TarInfo("EmotionalSense-P3/" + name)
            ti.size, ti.mode = len(data), 0o755 if name == "EmotionalSense-P3" else 0o644
            tf.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def make_zip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr("EmotionalSense-P3/" + name, data)
    return buf.getvalue()


class Fake:
    """A fake GitHub release on 127.0.0.1: /latest (the API JSON), /SHA256SUMS and the packages."""

    def __init__(self, version="0.9.0", pkgs=None, prerelease=False, body="## What's new\n\nNew things for players.\n\nAs always, nothing.\n**Which file do I download?** x"):
        self.pkgs = pkgs or {}
        self.hits = []
        fake = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                fake.hits.append(self.path)
                if self.path == "/latest":
                    base = f"http://127.0.0.1:{fake.port}"
                    assets = [{"name": n, "browser_download_url": f"{base}/{n}"} for n in fake.pkgs] + \
                             [{"name": "SHA256SUMS", "browser_download_url": f"{base}/SHA256SUMS"}]
                    out = json.dumps({"tag_name": "v" + version, "prerelease": prerelease, "draft": False, "body": body, "assets": assets}).encode()
                elif self.path == "/SHA256SUMS":
                    out = "".join(f"{sha(d)}  {n}\n" for n, d in fake.pkgs.items()).encode()
                elif self.path[1:] in fake.pkgs:
                    out = fake.pkgs[self.path[1:]]
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/latest"

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class Rules(unittest.TestCase):
    def test_versions(self):
        self.assertTrue(au.is_newer("v0.4.0", "0.3.1"))
        self.assertTrue(au.is_newer("0.10.0", "0.9.9"))
        self.assertFalse(au.is_newer("0.3.1", "0.3.1"))
        self.assertFalse(au.is_newer("0.4.0-rc1", "0.3.1"))      # never a release candidate
        self.assertFalse(au.is_newer("junk", "0.3.1"))

    def test_sums_and_notes(self):
        h = "a" * 64
        self.assertEqual(au.parse_sums(f"{h}  one.zip\n{h} *two.AppImage\nbad\n"), {"one.zip": h, "two.AppImage": h})
        self.assertEqual(au.player_notes("## What's new\n\nline\n\nAs always, nothing\n**Which file**"), "line")

    def test_sha256sums_format_matches_sha256sum(self):
        out = "%s  EmotionalSense-P3-0.4.0-linux-x86_64.tar.gz\n" % ("0" * 64)
        self.assertEqual(list(au.parse_sums(out)), ["EmotionalSense-P3-0.4.0-linux-x86_64.tar.gz"])
        yml = (ROOT / ".github/workflows/release.yml").read_text()
        self.assertIn("sha256sum * > SHA256SUMS && sha256sum -c SHA256SUMS", yml)

    def test_package_choice_by_platform(self):
        with mock.patch.dict(os.environ, {"APPIMAGE": "/x/a.AppImage"}), mock.patch("platform.machine", return_value="aarch64"):
            self.assertEqual(au.package_suffix(), "linux-aarch64.AppImage")
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch("platform.machine", return_value="AMD64"), mock.patch.object(sys, "platform", "win32"):
            os.environ.pop("APPIMAGE", None)
            self.assertEqual(au.package_suffix(), "windows-x86_64.zip")
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch("platform.machine", return_value="x86_64"), \
                mock.patch.object(sys, "platform", "linux"):
            os.environ.pop("APPIMAGE", None)
            self.assertEqual(au.package_suffix(), "linux-x86_64.tar.gz")

    def test_recomplauncher_gets_the_notice_only(self):
        with mock.patch.object(au, "package_suffix", return_value="linux-x86_64.tar.gz"), mock.patch.dict(os.environ, {"RECOMPLAUNCHER_MODE": "bigpicture"}):
            self.assertFalse(au.can_apply())


class Check(unittest.TestCase):
    def setUp(self):
        self.suffix = "linux-x86_64.tar.gz"
        self.name = f"EmotionalSense-P3-0.9.0-{self.suffix}"
        self.fake = Fake(pkgs={self.name: make_tar({"EmotionalSense-P3": b"new"})})
        self.addCleanup(self.fake.close)
        env = mock.patch.dict(os.environ, {au.API_ENV: self.fake.url})
        env.start()
        self.addCleanup(env.stop)
        p = mock.patch.object(au, "package_suffix", return_value=self.suffix)
        p.start()
        self.addCleanup(p.stop)

    def test_finds_the_update_and_rule_of_24_hours(self):
        cfg = {}
        info = au.check(cfg, "0.3.1", now=1000.0)
        self.assertEqual((info["version"], info["name"], info["notes"]), ("0.9.0", self.name, "New things for players."))
        self.assertEqual(info["sha256"], sha(self.fake.pkgs[self.name]))
        n = len(self.fake.hits)
        au.check(cfg, "0.3.1", now=1000.0 + 3600)                 # an hour later: the cache, no request
        self.assertEqual(len(self.fake.hits), n)
        au.check(cfg, "0.3.1", now=1000.0 + au.DAY + 1)           # a day later: asks again
        self.assertGreater(len(self.fake.hits), n)

    def test_off_never_asks_and_env_wins(self):
        cfg = {"app_update_check": "off"}
        self.assertIsNone(au.check(cfg, "0.3.1", now=1.0))
        self.assertEqual(self.fake.hits, [])
        with mock.patch.dict(os.environ, {au.CHECK_ENV: "on"}):
            self.assertIsNotNone(au.check(cfg, "0.3.1", now=1.0))
        with mock.patch.dict(os.environ, {au.CHECK_ENV: "off"}):
            self.assertFalse(au.enabled({"app_update_check": "on"}))

    def test_up_to_date_prerelease_and_missing_checksum_offer_nothing(self):
        self.assertIsNone(au.check({}, "0.9.0", now=1.0))
        rc = Fake(version="0.9.0", prerelease=True, pkgs=self.fake.pkgs)
        self.addCleanup(rc.close)
        with mock.patch.dict(os.environ, {au.API_ENV: rc.url}):
            self.assertIsNone(au.check({}, "0.3.1", now=1.0))
        other = Fake(pkgs={"EmotionalSense-P3-0.9.0-windows-x86_64.zip": b"z"})     # nothing for this platform
        self.addCleanup(other.close)
        with mock.patch.dict(os.environ, {au.API_ENV: other.url}):
            self.assertIsNone(au.check({}, "0.3.1", now=1.0))

    def test_network_error_is_silent_and_keeps_the_cache(self):
        cfg = {"app_update_info": {"version": "0.9.0"}}
        logs = []
        with mock.patch.dict(os.environ, {au.API_ENV: "http://127.0.0.1:9/latest"}):
            info = au.check(cfg, "0.3.1", now=au.DAY * 5, log=logs.append)
        self.assertEqual(info, {"version": "0.9.0"})
        self.assertTrue(logs)

    def test_skip_and_startup(self):
        cfg = {}
        au.check(cfg, "0.3.1", now=1.0)
        self.assertTrue(au.opens_launcher(cfg, "0.3.1"))
        self.assertEqual(es_main.startup_action(True, app_update=True), "launcher")
        self.assertEqual(es_main.startup_action(True, app_update=False), "game")
        cfg["app_update_shown"] = "0.9.0"                          # said once: the game opens next time
        self.assertFalse(au.opens_launcher(cfg, "0.3.1"))
        cfg["app_update_shown"], cfg["app_update_skipped"] = "", "0.9.0"
        self.assertFalse(au.opens_launcher(cfg, "0.3.1"))
        self.assertIsNone(au.pending(cfg, "0.3.1"))
        self.assertIsNone(au.pending({"app_update_info": cfg["app_update_info"]}, "0.9.0"))   # already installed

    def test_cli_check_update_prints_and_exits_zero(self):
        d = tempfile.mkdtemp()
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            rc = es_main.main(["--data", d, "--check-update", "--kit", d])
        self.assertEqual(rc, 0)
        self.assertIn("0.9.0", out.getvalue())


class Swap(unittest.TestCase):
    def tree(self, files):
        base = Path(tempfile.mkdtemp())
        app = base / "EmotionalSense-P3"
        for n, d in files.items():
            (app / n).parent.mkdir(parents=True, exist_ok=True)
            (app / n).write_bytes(d)
        return app

    def dl(self, data: bytes, name: str, version="0.9.0"):
        fake = Fake(version, pkgs={name: data})
        self.addCleanup(fake.close)
        info = {"name": name, "url": f"http://127.0.0.1:{fake.port}/{name}", "sha256": sha(data)}
        return au.download_package(info, Path(tempfile.mkdtemp()), lambda f: None, lambda: False), info

    def test_tar_swap_keeps_the_data_folder(self):
        app = self.tree({"EmotionalSense-P3": b"old", "_internal/lib.so": b"old-lib", f"{DATA_NAME}/SD.BIN": b"SAVE"})
        before = hashlib.md5((app / DATA_NAME / "SD.BIN").read_bytes()).hexdigest()
        pkg, _ = self.dl(make_tar({"EmotionalSense-P3": b"new", "_internal/lib.so": b"new-lib", "kit/x": b"kit",
                                    f"{DATA_NAME}/SD.BIN": b"MUST NOT LAND"}), "EmotionalSense-P3-0.9.0-linux-x86_64.tar.gz")
        au.install_tree(pkg, app)
        self.assertEqual((app / "EmotionalSense-P3").read_bytes(), b"new")
        self.assertEqual((app / "_internal/lib.so").read_bytes(), b"new-lib")
        self.assertEqual((app / "EmotionalSense-P3.old").read_bytes(), b"old")
        self.assertEqual(hashlib.md5((app / DATA_NAME / "SD.BIN").read_bytes()).hexdigest(), before)
        self.assertEqual(au.cleanup_old(app), 2)                    # the next start deletes the *.old files
        self.assertFalse((app / "EmotionalSense-P3.old").exists())
        self.assertTrue((app / "_internal/lib.so").exists())
        self.assertFalse((app / au.MARKER).exists())

    def test_zip_swap_and_a_failure_in_the_middle_undoes_everything(self):
        app = self.tree({"EmotionalSense-P3.exe": b"old", "_internal/a.dll": b"old-a", "_internal/b.dll": b"old-b", f"{DATA_NAME}/SD.BIN": b"SAVE"})
        pkg, _ = self.dl(make_zip({"EmotionalSense-P3.exe": b"new", "_internal/a.dll": b"new-a", "_internal/b.dll": b"new-b", "extra.txt": b"x"}),
                         "EmotionalSense-P3-0.9.0-windows-x86_64.zip")
        calls = []
        real = au._move

        def flaky(src, dst):
            calls.append(dst)
            if len(calls) == 3:
                raise OSError("disk full")
            return real(src, dst)
        with mock.patch.object(au, "_move", flaky):
            with self.assertRaises(au.UpdateError):
                au.install_tree(pkg, app)
        self.assertEqual((app / "EmotionalSense-P3.exe").read_bytes(), b"old")
        self.assertEqual((app / "_internal/a.dll").read_bytes(), b"old-a")
        self.assertEqual((app / "_internal/b.dll").read_bytes(), b"old-b")
        self.assertFalse((app / "extra.txt").exists())
        self.assertEqual(sorted(p.name for p in app.rglob("*.old")), [])
        self.assertEqual((app / DATA_NAME / "SD.BIN").read_bytes(), b"SAVE")
        self.assertFalse(app.with_name(app.name + ".update").exists())

    def test_appimage_is_written_beside_and_the_old_goes_at_the_next_start(self):
        d = Path(tempfile.mkdtemp())
        cur = d / "EmotionalSense-P3-0.3.1-linux-x86_64.AppImage"
        cur.write_bytes(b"old")
        name = "EmotionalSense-P3-0.9.0-linux-x86_64.AppImage"
        pkg, _ = self.dl(b"new-appimage", name)
        new = au.install_appimage(pkg, cur)
        self.assertEqual((new.name, new.read_bytes()), (name, b"new-appimage"))
        self.assertTrue(os.access(new, os.X_OK))
        self.assertTrue(cur.exists())                               # still there until the new one opens
        self.assertEqual(au.cleanup_old(d, own=new.name), 1)
        self.assertFalse(cur.exists())
        self.assertTrue(new.exists())

    def test_apply_end_to_end_with_progress_and_cancel(self):
        app = self.tree({"EmotionalSense-P3": b"old", f"{DATA_NAME}/SD.BIN": b"SAVE"})
        name = "EmotionalSense-P3-0.9.0-linux-x86_64.tar.gz"
        data = make_tar({"EmotionalSense-P3": b"new"})
        fake = Fake(pkgs={name: data})
        self.addCleanup(fake.close)
        info = {"name": name, "url": f"http://127.0.0.1:{fake.port}/{name}", "sha256": sha(data)}
        import es_texpack
        with self.assertRaises(es_texpack.Cancelled):
            au.apply(info, app, None, cancelled=lambda: True)
        self.assertEqual((app / "EmotionalSense-P3").read_bytes(), b"old")
        self.assertFalse(app.with_name(app.name + ".download").exists())
        seen = []
        cmd = au.apply(info, app, None, progress=seen.append)
        self.assertEqual(cmd[0], str(app / Path(sys.executable).name))
        self.assertEqual((app / "EmotionalSense-P3").read_bytes(), b"new")
        self.assertEqual(seen[-1], 1.0)
        self.assertFalse(app.with_name(app.name + ".download").exists())
        self.assertEqual((app / DATA_NAME / "SD.BIN").read_bytes(), b"SAVE")

    def test_a_wrong_sha256_changes_nothing(self):
        app = self.tree({"EmotionalSense-P3": b"old"})
        fake = Fake(pkgs={"p.tar.gz": make_tar({"EmotionalSense-P3": b"new"})})
        self.addCleanup(fake.close)
        dest = Path(tempfile.mkdtemp())
        with self.assertRaises(au.UpdateError):
            au.download_package({"name": "p.tar.gz", "url": f"http://127.0.0.1:{fake.port}/p.tar.gz", "sha256": "0" * 64}, dest, lambda f: None, lambda: False)
        self.assertEqual(list(dest.iterdir()), [])
        self.assertEqual((app / "EmotionalSense-P3").read_bytes(), b"old")

    def test_unsafe_archive_member_refused(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("EmotionalSense-P3/ok", b"1")
            z.writestr("../evil", b"2")
        pkg = Path(tempfile.mkdtemp()) / "p.zip"
        pkg.write_bytes(buf.getvalue())
        app = self.tree({"EmotionalSense-P3": b"old"})
        with self.assertRaises(au.UpdateError):
            au.install_tree(pkg, app)
        self.assertEqual((app / "EmotionalSense-P3").read_bytes(), b"old")


class Wiring(unittest.TestCase):
    def test_option_default_and_values(self):
        self.assertEqual(es_main.CONFIG_DEFAULTS["app_update_check"], "on")
        self.assertEqual(es_main.APP_UPDATE_VALUES, ("on", "off"))

    def test_guard_accepts_the_checksum_file(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import release_guard as g
        self.assertIsNone(g.name_problem(Path("release/SHA256SUMS")))


if __name__ == "__main__":
    unittest.main()


class Screen(unittest.TestCase):
    def ui(self):
        import es_gui
        import es_i18n
        es_i18n.set_language("en")
        d = Path(tempfile.mkdtemp())
        ui = es_gui.Ui(d, Path("/nonexistent-es-kit"))
        ui.cfg["app_update_info"] = {"version": "9.9.9", "notes": "Better things.", "url": "http://x/y", "sha256": "0" * 64}
        return ui

    def test_play_row_opens_the_screen_and_skip_is_saved(self):
        class Host:
            started = 0

            def start_app_update(self):
                self.started += 1
        ui = self.ui()
        h = Host()
        with mock.patch.object(au, "can_apply", return_value=True):
            ui.screen = "play"
            self.assertEqual([r for r, _ in ui.play_items()][:2], ["play", "au_open"])
            ui.sel["play"] = 1
            ui.key("ok", h)
            self.assertEqual(ui.screen, "appupdate")
            self.assertEqual([r for r, _ in ui.au_rows()], ["au_update", "au_later", "au_skip"])
            ui.key("ok", h)
            self.assertEqual(h.started, 1)
            ui.sel["appupdate"] = 2
            ui.key("ok", h)
        self.assertEqual(ui.screen, "play")
        self.assertEqual(json.loads((ui.data / "launcher.json").read_text())["app_update_skipped"], "9.9.9")
        self.assertNotIn("au_open", [r for r, _ in ui.play_items()])

    def test_later_hides_it_and_recomplauncher_has_no_update_button(self):
        ui = self.ui()
        with mock.patch.object(au, "can_apply", return_value=False):
            self.assertEqual([r for r, _ in ui.au_rows()], ["au_later", "au_skip"])
        ui.screen = "appupdate"
        ui.key("back", None)
        self.assertEqual(ui.screen, "play")
        self.assertNotIn("au_open", [r for r, _ in ui.play_items()])

    def test_every_language_has_the_texts(self):
        import es_i18n
        for lang in es_i18n.LANGS:
            es_i18n.set_language(lang)
            for k in ("appupdate.update", "appupdate.open", "appupdate.banner", "options.app_update", "options.hint_app_update", "prepare.step.appupdate"):
                self.assertNotEqual(es_i18n.t(k, version="1", current="0"), k, (lang, k))
