"""Run: python3 -m unittest discover launcher/tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_i18n  # noqa: E402
import es_main  # noqa: E402


def env_for(**over):
    cfg = dict(es_main.CONFIG_DEFAULTS)
    cfg.update(over)
    es_i18n.set_language("pt-BR")
    return es_main.game_command(Path("/x/game"), Path("/d"), cfg)[1]


class GameOptions(unittest.TestCase):
    def test_defaults(self):
        env = env_for()
        self.assertEqual(env["EMOTIONALSENSE_FEVER"], "respect")      # Respect is the default
        self.assertEqual(env["EMOTIONALSENSE_FULLSCREEN"], "auto")    # the game remembers the last mode
        self.assertNotIn("EMOTIONALSENSE_REFRESH", env)               # no rate chosen: borderless
        self.assertEqual(env["EMOTIONALSENSE_LANG"], "pt-BR")         # the game's own prompts follow the launcher

    def test_fever_original_and_start_mode(self):
        env = env_for(fever="original", start_mode="fullscreen")
        self.assertEqual(env["EMOTIONALSENSE_FEVER"], "original")
        self.assertEqual(env["EMOTIONALSENSE_FULLSCREEN"], "1")
        self.assertEqual(env_for(start_mode="window")["EMOTIONALSENSE_FULLSCREEN"], "0")

    def test_bad_fever_value_falls_back_to_respect(self):
        self.assertEqual(env_for(fever="nonsense")["EMOTIONALSENSE_FEVER"], "respect")

    def test_score_default_and_original(self):
        self.assertEqual(env_for()["EMOTIONALSENSE_SCORE"], "respect")
        self.assertEqual(env_for(score="original")["EMOTIONALSENSE_SCORE"], "original")
        self.assertEqual(env_for(score="nonsense")["EMOTIONALSENSE_SCORE"], "respect")

    def test_keysounds_argument(self):
        def argv(**over):
            return es_main.game_command(Path("/x/game"), Path("/d"), dict(es_main.CONFIG_DEFAULTS, **over))[0]
        for value in ("buttons", "nonsense"):
            self.assertNotIn("--keysounds", argv(keysounds=value))
        a = argv(keysounds="music")
        self.assertEqual(a[a.index("--keysounds") + 1], "music")

    def test_audio_output_and_buffer_arguments(self):
        def argv(**over):
            return es_main.game_command(Path("/x/game"), Path("/d"), dict(es_main.CONFIG_DEFAULTS, **over))[0]
        for over in ({}, {"audio_output": "nonsense", "audio_buf": "nonsense"}):
            self.assertNotIn("--audio-output", argv(**over))
            self.assertNotIn("--audio-buf", argv(**over))
        a = argv(audio_output="mono", audio_buf="low")
        self.assertEqual(a[a.index("--audio-output") + 1], "mono")
        self.assertEqual(a[a.index("--audio-buf") + 1], "low")

    def test_speed_default_and_original(self):
        self.assertEqual(env_for()["EMOTIONALSENSE_SPEED"], "respect")
        self.assertEqual(env_for(speed="original")["EMOTIONALSENSE_SPEED"], "original")
        self.assertEqual(env_for(speed="nonsense")["EMOTIONALSENSE_SPEED"], "respect")

    def test_button_style_and_triggers(self):
        self.assertEqual(env_for()["EMOTIONALSENSE_BUTTONS"], "auto")
        self.assertEqual(env_for(button_style="switch")["EMOTIONALSENSE_BUTTONS"], "switch")
        self.assertEqual(env_for(button_style="nonsense")["EMOTIONALSENSE_BUTTONS"], "auto")
        self.assertEqual(env_for()["EMOTIONALSENSE_TRIGGERS_2T"], "stick")
        self.assertEqual(env_for(triggers_2t="lr")["EMOTIONALSENSE_TRIGGERS_2T"], "lr")
        self.assertEqual(env_for(triggers_2t="nonsense")["EMOTIONALSENSE_TRIGGERS_2T"], "stick")

    def test_chosen_rate_is_passed(self):
        self.assertEqual(env_for(refresh="120")["EMOTIONALSENSE_REFRESH"], "120")
        self.assertEqual(env_for(refresh="auto")["EMOTIONALSENSE_REFRESH"], "auto")


if __name__ == "__main__":
    unittest.main()


class HostWritesConfig(unittest.TestCase):
    def test_reload_keeps_the_key_the_game_wrote(self):
        import json
        import tempfile
        d = Path(tempfile.mkdtemp())
        cfg = es_main.load_config(d)
        es_main.save_config(d, cfg)                                   # the launcher's copy, button_style auto
        (d / "launcher.json").write_text(json.dumps({**cfg, "button_style": "xbox"}, indent=1))   # the game, SELECT dialog
        es_main.reload_config(d, cfg)
        self.assertEqual(cfg["button_style"], "xbox")
        es_main.save_config(d, cfg)                                   # a later save of ours must not undo it
        self.assertEqual(es_main.load_config(d)["button_style"], "xbox")


class OpenDirect(unittest.TestCase):
    """Round 50: opening the app starts a ready game; what happens when it ends."""
    def test_startup(self):
        self.assertEqual(es_main.startup_action(True), "game")
        self.assertEqual(es_main.startup_action(False), "launcher")
        self.assertEqual(es_main.startup_action(True, back_to_launcher=True), "launcher")

    def test_after_game(self):
        self.assertEqual(es_main.after_game(0, True), "quit")                       # a normal exit closes everything
        self.assertEqual(es_main.after_game(0, False), "launcher")                  # started from the launcher: as before
        self.assertEqual(es_main.after_game(es_main.GAME_EXIT_OPEN_LAUNCHER, True), "launcher")
        self.assertEqual(es_main.GAME_EXIT_RESTART, 76)
        self.assertEqual(es_main.after_game(es_main.GAME_EXIT_RESTART, True), "restart")      # the same game opens again
        self.assertEqual(es_main.after_game(es_main.GAME_EXIT_RESTART, False), "restart")
        for code in (1, 139, -11):                                                  # an error or a crash is never hidden
            self.assertEqual(es_main.after_game(code, True), "launcher_error")
