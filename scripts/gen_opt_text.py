#!/usr/bin/env python3
"""Regenerates game/opt_text.c and game/opt_text.h: the texts of the in-game options dialog (round 50) as 4-bit
coverage masks at twice the 480x272 resolution, in the five languages. The labels and values come from the launcher's
own locale files (launcher/locales/*.json, keys options.*), so nothing is translated twice; the few strings the
launcher has no key for are in EXTRA below. Same font as exit_text.c (Noto Sans CJK Bold, SIL OFL 1.1).
usage: gen_opt_text.py   (needs Pillow and the Noto CJK fonts; run from the repository root)"""
import ast
import json
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_exit_text as g  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "launcher"))
import es_i18n  # noqa: E402   (the language names)

ROOT = Path(__file__).resolve().parent.parent
ACTIONS = "up down left right cross circle square triangle l r start select stick_left stick_right trigger_left trigger_right".split()
LANGS = ["en", "pt-BR", "es", "ja", "ko"]            # the order of es_exit_lang_codes
LOC = {l: json.loads((ROOT / "launcher/locales" / (l + ".json")).read_text()) for l in LANGS}


def option_tabs():
    """OPTION_TABS of launcher/es_gui.py (the one list the launcher and the game share), read without importing the Tk module."""
    for n in ast.parse((ROOT / "launcher/es_gui.py").read_text()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "OPTION_TABS":
            return ast.literal_eval(n.value)
    sys.exit("OPTION_TABS not found in launcher/es_gui.py")


TABS = option_tabs()
SIZE, TRACK, CANVAS_H = 11.0, 0.25, 15               # font size, tracking and canvas height, in units
MAX_W = {"label": 240, "value": 120, "note": 440, "hint": 120}
SIZES = {"hint": 8.0}                                # font size per kind (default SIZE)    # widest allowed text, in units

EXTRA = {   # strings the locales have no key for: (en, pt-BR, es, ja, ko)
    "title": ("Options", "Opções", "Opciones", "オプション", "옵션"),
    "note": ("This change appears after restarting the game.", "Esta mudança aparece ao reiniciar o jogo.",
             "Este cambio aparece al reiniciar el juego.", "この変更はゲームの再起動後に反映されます。",
             "이 변경은 게임을 다시 시작하면 적용됩니다."),
    "toast_run": ("Upgrading new textures", "Melhorando texturas novas", "Mejorando texturas nuevas",   # the in-game toast (round 64): + " (N)"
                  "新しいテクスチャを高画質化中", "새 텍스처 개선 중"),
    "toast_done": ("New textures ready", "Texturas novas prontas", "Texturas nuevas listas", "新しいテクスチャの準備完了", "새 텍스처 준비 완료"),
    "not_built": ("Not built", "Não montado", "No creado", "未作成", "만들지 않음"),      # texpack row with no pack (round 65)
    "texpack_hint": ("The pack is built in the launcher.", "O pack é montado no launcher.", "El pack se crea en el launcher.",
                     "パックはランチャーで作成します。", "팩은 런처에서 만듭니다."),
    "model_hint": ("The pack is rebuilt in the launcher.", "O pack será refeito no launcher.", "El pack se rehará en el launcher.",
                   "パックはランチャーで再作成されます。", "팩은 런처에서 다시 만들어집니다."),
    "restore_q": ("Restore defaults?", "Restaurar os padrões?", "¿Restaurar los valores?",
                  "初期設定に戻しますか？", "기본값으로 되돌릴까요?"),
    "apply_q": ("Restart to apply the changes?", "Reiniciar para aplicar as mudanças?", "¿Reiniciar para aplicar los cambios?",
                "変更を反映するため再起動しますか？", "변경 사항을 적용하려면 다시 시작할까요?"),   # closing the menu with restart-only changes (round 66)
    "btn_restart": ("RESTART", "REINICIAR", "REINICIAR", "再起動", "다시 시작"),
    "btn_cancel": ("CANCEL", "CANCELAR", "CANCELAR", "キャンセル", "취소"),
    # SELECT on the title, shown once: where the options went
    "hint_pre": ("Press ", "Pressione ", "Pulsa ", "", ""),     # the title's hint: pre + the SELECT symbol + post (round 50)
    "hint_post": (" for options", " para as opções", " para las opciones", "でオプション", " 으로 옵션 열기"),
    "select": ("SELECT",) * 5,                                    # the pill's word
    "bksp": ("Backspace",) * 5,                                   # the same pill with the keyboard's symbols
    "moved_q": ("The options are now in OPTION.", "As opções agora ficam em OPTION.", "Las opciones ahora están en OPTION.",
                "設定はOPTIONに移りました。", "설정은 이제 OPTION에 있습니다."),
    "moved_hint": ("Confirm on OPTION to open them.", "Confirme em OPTION para abri-las.", "Confirma en OPTION para abrirlas.",
                   "OPTIONで決定すると開きます。", "OPTION에서 확인을 누르면 열립니다."),
    "moved_ok": ("OK", "OK", "OK", "OK", "OK"),
    "cal_audio": ("Audio", "Áudio", "Audio", "音声", "오디오"),   # the calibration (round 69, game/calib.c)
    "cal_video": ("Video", "Vídeo", "Vídeo", "映像", "비디오"),
    "cal_test": ("Test", "Teste", "Prueba", "テスト", "테스트"),
    "cal_how_audio": ("Press any button on every click you hear.", "Aperte um botão a cada clique que ouvir.",
                      "Pulsa un botón en cada clic que oigas.", "クリック音に合わせてボタンを押してください。", "클릭 소리에 맞춰 버튼을 누르세요."),
    "cal_how_video": ("No sound: press as each note reaches the line.", "Sem som: aperte quando a nota chegar na linha.",
                      "Sin sonido: pulsa cuando la nota llegue a la línea.", "無音です。ノーツがラインに来たら押してください。", "소리 없이, 노트가 라인에 닿을 때 누르세요."),
    "cal_how_test": ("Play the notes to try the new values.", "Toque as notas para testar os novos valores.",
                     "Toca las notas para probar los nuevos valores.", "新しい値でノーツを演奏してください。", "새 값으로 노트를 연주해 보세요."),
    "cal_go": ("start", "começar", "empezar", "開始", "시작"),                   # each beside the button's picture
    "cal_back": ("back", "voltar", "volver", "戻る", "뒤로"),
    "cal_how_audio_kb": ("Press Space on every click you hear.", "Aperte Espaço a cada clique que ouvir.", "Pulsa Espacio con cada clic que oigas.", "クリック音に合わせてSpaceを押してください。", "클릭 소리에 맞춰 Space를 누르세요."),
    "cal_how_video_kb": ("No sound: press Space as each note reaches the line.", "Sem som: aperte Espaço quando a nota chegar na linha.", "Sin sonido: pulsa Espacio cuando la nota llegue a la línea.", "音なし：ノートがラインに来たらSpace。", "소리 없음: 노트가 선에 닿을 때 Space."),
    "cal_stop": ("finish", "terminar", "terminar", "終了", "끝내기"),
    "cal_drop": ("cancel", "cancelar", "cancelar", "中止", "취소"),
    "cal_title": ("Audio and video calibration", "Calibração de áudio e vídeo", "Calibración de audio y vídeo", "音声と映像の調整", "오디오·비디오 보정"),
    "cal_full": ("Full calibration", "Calibração completa", "Calibración completa", "すべて調整", "전체 보정"),
    "cal_only_audio": ("Audio only", "Só áudio", "Solo audio", "音声のみ", "오디오만"),
    "cal_only_video": ("Video only", "Só vídeo", "Solo vídeo", "映像のみ", "비디오만"),
    "cal_try": ("Test the current values", "Testar os valores atuais", "Probar los valores actuales", "現在の値をテスト", "현재 값 테스트"),
    "cal_zero": ("Reset to zero", "Zerar", "Poner a cero", "ゼロに戻す", "0으로 초기화"),
    "cal_exit": ("Exit", "Sair", "Salir", "終了", "나가기"),
    "cal_again": ("Test again", "Testar de novo", "Probar otra vez", "もう一度テスト", "다시 테스트"),
    "cal_menu": ("Back to the menu", "Voltar ao menu", "Volver al menú", "メニューに戻る", "메뉴로"),
    "cal_discard": ("Discard", "Descartar", "Descartar", "破棄", "버리기"),
    "cal_adjust": ("Left/Right: 5 ms    L/R: 1 ms", "Esquerda/direita: 5 ms    L/R: 1 ms", "Izquierda/derecha: 5 ms    L/R: 1 ms", "左右：5 ms　L/R：1 ms", "좌우: 5 ms    L/R: 1 ms"),
    "cal_result": ("Result", "Resultado", "Resultado", "結果", "결과"),
    "cal_error": ("Test: average error", "Teste: erro médio", "Prueba: error medio", "テスト：平均ずれ", "테스트: 평균 오차"),
    "cal_few": ("Grey: not enough presses, kept as before.", "Cinza: poucos toques, mantido como antes.",
                "Gris: pocas pulsaciones, sin cambios.", "灰色：入力が少ないため変更なし。", "회색: 입력이 부족해 유지됨."),
    "cal_save": ("Save", "Salvar", "Guardar", "保存", "저장"),
    "native": ("Native", "Nativa", "Nativa", "ネイティブ", "네이티브"),
    # the options screen (the game's own OPTION rows, the categories and their help)
    "cat_screen": ("Gameplay screen", "Tela de jogo", "Pantalla de juego", "プレイ画面", "플레이 화면"),
    "cat_exit": ("Exit", "Sair", "Salir", "終了", "나가기"),
    "gear": ("Gear position", "Posição da pista", "Posición de la pista", "ギアの位置", "기어 위치"),
    "gear_left": ("Left", "Esquerda", "Izquierda", "左", "왼쪽"),
    "gear_center": ("Center", "Centro", "Centro", "中央", "가운데"),
    "gear_right": ("Right", "Direita", "Derecha", "右", "오른쪽"),
    "difficulty": ("Difficulty", "Dificuldade", "Dificultad", "難易度", "난이도"),
    "easy": ("Easy", "Fácil", "Fácil", "イージー", "쉬움"),
    "normal": ("Normal", "Normal", "Normal", "ノーマル", "보통"),
    "hard": ("Hard", "Difícil", "Difícil", "ハード", "어려움"),
    "sound_out": ("Sound output", "Saída de som", "Salida de sonido", "出力先", "출력 장치"),
    "earphone": ("Earphones", "Fone", "Auriculares", "イヤホン", "이어폰"),
    "speaker": ("Speaker", "Alto-falante", "Altavoz", "スピーカー", "스피커"),
    "autosave": ("Auto save", "Salvar automaticamente", "Guardado automático", "オートセーブ", "자동 저장"),
    "autosave_warn": ("With auto save off, progress is not saved.", "Sem salvar automaticamente, o progresso não será salvo.",
                      "Sin guardado automático, el progreso no se guarda.", "オートセーブがオフでは進行状況は保存されません。",
                      "자동 저장을 끄면 진행 상황이 저장되지 않습니다."),
    "help_screen": ("How the gameplay screen looks.", "Como a tela de jogo aparece.", "Cómo se ve la pantalla de juego.",
                    "プレイ画面の表示を設定します。", "플레이 화면 표시를 설정합니다."),
    "help_rules": ("Difficulty and game rules.", "Dificuldade e regras do jogo.", "Dificultad y reglas del juego.",
                   "難易度とゲームのルール。", "난이도와 게임 규칙."),
    "help_controls": ("Keyboard, controller and buttons.", "Teclado, controle e botões.", "Teclado, mando y botones.",
                      "キーボードとコントローラーの設定。", "키보드와 컨트롤러 설정."),
    "help_video": ("Picture and window.", "Imagem e janela.", "Imagen y ventana.", "画面とウィンドウの設定。", "화면과 창 설정."),
    "help_textures": ("Sharper textures.", "Texturas mais nítidas.", "Texturas más nítidas.", "テクスチャの高画質化。", "텍스처 화질 설정."),
    "help_audio": ("Sound, delay and calibration.", "Som, atraso e calibração.", "Sonido, retardo y calibración.",
                   "音と遅延の調整。", "소리와 지연 조정."),
    "help_general": ("Language, saving and updates.", "Idioma, salvamento e atualizações.", "Idioma, guardado y actualizaciones.",
                     "言語・セーブ・更新の設定。", "언어, 저장, 업데이트 설정."),
    "help_exit": ("Back to the title.", "Voltar ao título.", "Volver al título.", "タイトルに戻ります。", "타이틀로 돌아갑니다."),
    "help_gear": ("Where the note lanes are.", "Onde as pistas das notas ficam.", "Dónde están los carriles de las notas.",
                  "ノーツのレーンの位置。", "노트 레인의 위치."),
    "help_difficulty": ("Score: Easy 70%, Normal 100%, Hard 130%.", "Pontos: Fácil 70%, Normal 100%, Difícil 130%.",
                        "Puntos: Fácil 70%, Normal 100%, Difícil 130%.", "スコア：イージー70%、ノーマル100%、ハード130%。",
                        "점수: 쉬움 70%, 보통 100%, 어려움 130%."),
    "help_sound": ("Sound tuned for this output.", "Som ajustado para essa saída.", "Sonido ajustado para esa salida.",
                   "出力先に合わせた音になります。", "출력 장치에 맞춘 소리."),
    "help_autosave": ("The game saves after each result.", "O jogo salva depois de cada resultado.", "El juego guarda tras cada resultado.",
                      "結果画面のあとに自動で保存します。", "결과 화면 후 자동으로 저장합니다."),
    "pick": ("select", "escolher", "elegir", "決定", "선택"),
    "back": ("back", "voltar", "volver", "戻る", "뒤로"),
}


def loc(key):
    return tuple(LOC[l][key] for l in LANGS)


def lit(s):
    return (s,) * 5


# kind: 0 a value, 1 a JSON boolean (val "true"/"false"), 2 the language (applied at once to the dialog), 3 the AI pack on/off (needs a built pack), 4 an action (no value),
# 5 a number: the list is (min, max, step), kept in str[]; the default is 0
K_VAL, K_BOOL, K_LANG, K_PACK, K_ACT, K_NUM = range(6)
ONOFF = [("on", loc("options.on")), ("off", loc("options.off"))]
LANG_VALS = [("auto", loc("options.auto"))] + [(c, lit(es_i18n.NAMES[c])) for c in LANGS]
# key (launcher.json), label key, [(value, text source)], live ("1" when applied at once, 2 when only the launcher uses it), android value count (0: all, -1: not on Android), kind
# The first value of each option is the launcher's default (es_main.CONFIG_DEFAULTS; tests/test_options_parity.py checks it)
OPTS = [
    ("button_style", "options.buttons", [("auto", loc("options.buttons.auto")), ("playstation", lit("PlayStation")), ("xbox", lit("Xbox")),
                                         ("steamdeck", lit("Steam Deck")), ("switch", lit("Switch")),
                                         ("keyboard", loc("options.buttons.keyboard"))], 1, 0, 0),
    ("triggers_2t", "options.triggers", [("stick", loc("options.triggers.stick")), ("lr", loc("options.triggers.lr"))], 0, 0, 0),
    ("fever", "options.fever", [("respect", loc("options.fever.respect")), ("original", loc("options.fever.original"))], 0, 0, 0),
    ("score", "options.score", [("respect", loc("options.score.respect")), ("original", loc("options.score.original"))], 0, 0, 0),
    ("speed", "options.speed", [("respect", loc("options.speed.respect")), ("original", loc("options.speed.original"))], 0, 0, 0),
    ("confirm", "options.confirm", [("auto", loc("options.confirm.auto")), ("circle", loc("options.confirm.circle")),
                                    ("cross", loc("options.confirm.cross"))], 0, 0, 0),
    ("start_mode", "options.startmode", [("last", loc("options.startmode.last")), ("window", loc("options.startmode.window")),
                                         ("fullscreen", loc("options.startmode.fullscreen"))], 0, -1, 0),   # -1: not on Android
    ("scale", "options.scale", [("auto", loc("options.auto")), ("native", EXTRA["native"])] + [(str(i), lit("%dx" % i)) for i in range(1, 9)], 0, 6, 0),
    ("present_filter", "options.present", [("sharp", loc("options.present.sharp")), ("nearest", loc("options.present.nearest")),
                                            ("linear", loc("options.present.linear"))], 0, 0, 0),
    ("aa", "options.aa", [("off", loc("options.aa.off")), ("ssaa2", loc("options.aa.ssaa2")), ("ssaa4", loc("options.aa.ssaa4"))], 0, 0, 0),
    ("high_fps", "options.high_fps", [("auto", loc("options.auto")), ("off", loc("options.off")), ("on", loc("options.on"))], 0, 0, 0),
    ("high_fps_effects", "options.high_fps_effects", [("on", loc("options.on")), ("off", loc("options.off"))], 0, 0, 0),
    ("vrr", "options.vrr", [("auto", loc("options.auto")), ("on", loc("options.on")), ("off", loc("options.off"))], 0, -1, 0),
    ("video_upscale", "options.video_upscale", [("on", loc("options.on")), ("off", loc("options.off"))], 1, 0, 0),
    ("bga_smooth", "options.bga", [("0", loc("options.bga.0")), ("blend", loc("options.bga.blend"))], 0, 0, 0),
    ("keysounds", "options.keysounds", [(v, loc("options.keysounds." + v)) for v in ("buttons", "music")], 0, 0, 0),
    ("audio_offset", "options.audio_offset", (-200, 500, 5), 0, 0, K_NUM),
    ("video_offset", "options.video_offset", (-200, 200, 5), 0, 0, K_NUM),
    ("calibrate", "options.calibrate", [], 2, 0, K_ACT),
    ("audio_output", "options.audio_output", [(v, loc("options.audio_output." + v)) for v in ("stereo", "mono")], 0, 0, 0),
    ("audio_buf", "options.audio_buf", [(v, loc("options.audio_buf." + v)) for v in ("auto", "low", "normal", "high")]
     + [(v, lit(v + " ms")) for v in ("16", "24", "32", "40", "60")], 0, -1, 0),   # -1: the Android launcher's "Audio latency" rules there
    ("renderer", "options.renderer", [("auto", loc("options.auto")), ("vulkan", lit("Vulkan")), ("software", lit("Software"))], 0, 0, 0),
    ("refresh", "options.refresh", [(v, loc("options.refresh." + v)) for v in ("native", "auto", "60", "120")], 0, -1, 0),
    ("texpack", "options.texpack", [("off", loc("options.off")), ("on", loc("options.on"))], 0, -1, K_PACK),
    ("texpack_model", "options.texpack_model", [(v, loc("options.texpack_model." + v)) for v in ("avideo4", "dat2")], 2, -1, 0),
    ("texpack_auto", "options.texpack_auto", ONOFF, 0, 0, 0),
    ("tex_upscale", "options.tex_upscale", [(v, loc("options.tex_upscale." + v)) for v in ("off", "lanczos")], 0, 0, 0),
    ("key_trim", "options.key_trim", [("default", loc("options.auto"))] + [(v, lit(v)) for v in ("0", "256", "512", "1024")], 0, -1, 0),
    ("unlock", "options.unlock", [("true", loc("options.on")), ("false", loc("options.off"))], 0, 0, K_BOOL),
    ("unlock_items", "options.items", [("true", loc("options.on")), ("false", loc("options.off"))], 0, 0, K_BOOL),
    ("language", "options.language", LANG_VALS, 1, -1, K_LANG),
    ("app_update_check", "options.app_update", ONOFF, 2, 0, 0),
    ("restore", "options.restore", [], 2, 0, K_ACT),
]

fonts = {}


def font_for(kind):
    if kind not in fonts:
        fonts[kind] = ImageFont.truetype(g.FONT, int(round(SIZES.get(kind, SIZE) * g.S * 4)), index=0)
    return fonts[kind]



def render(text, kind="label"):
    font = font_for(kind)
    asc = font.getmetrics()[0]
    cap = font.getbbox("H")[3] - font.getbbox("H")[1]
    pen, glyphs = 0.0, []
    for ch in text:
        glyphs.append((ch, pen))
        pen += font.getlength(ch) + TRACK * g.S * 4
    W, H = int(pen + 8 * g.S * 4), CANVAS_H * g.S * 4
    im = Image.new("L", (W, H), 0)
    base = H // 2 + cap // 2
    for ch, x in glyphs:
        gl = Image.new("L", (int(font.getlength(ch)) + 16, H), 0)
        ImageDraw.Draw(gl).text((4, base - asc), ch, font=font, fill=255)
        im.paste(gl, (int(x), 0), gl)
    bb = im.getbbox()
    if bb is None:                         # an empty text (the Japanese and Korean hints have no words before the symbol)
        return Image.new("L", (1, H // 4), 0)
    im = im.crop((bb[0], 0, bb[2], H))
    return im.resize((max(1, im.width // 4), H // 4), Image.LANCZOS)


def render_glyph(ch):
    """One printable ASCII character on a fixed-advance canvas (no cropping), for the key names the game draws at run time."""
    font = font_for("label")
    asc = font.getmetrics()[0]
    cap = font.getbbox("H")[3] - font.getbbox("H")[1]
    adv = font.getlength(ch) + TRACK * g.S * 4
    wm = max(1, int(round(adv / 4)))
    H = CANVAS_H * g.S * 4
    im = Image.new("L", (wm * 4, H), 0)
    ImageDraw.Draw(im).text((0, H // 2 + cap // 2 - asc), ch, font=font, fill=255)
    return im.resize((wm, H // 4), Image.LANCZOS)


def fit(texts, kind):   # a text too wide for its column loses its parenthesis (the launcher keeps the full one)
    out = []
    for t in texts:
        im = render(t, kind)
        if im.width / g.S > MAX_W[kind]:
            t = re.sub(r"\s*[（(][^）)]*[）)]", "", t)
            im = render(t, kind)
        if im.width / g.S > MAX_W[kind]:
            sys.exit("too wide (%d units): %r" % (im.width / g.S, t))
        out.append(t)
    return out


strs, index = [], {}      # every distinct 5-tuple of texts


def sid(texts, kind):
    texts = tuple(fit(texts, kind))
    if (texts, kind) not in index:      # the kind sets the font size: the same words at two sizes are two strings
        index[(texts, kind)] = len(strs)
        strs.append((texts, kind))
    return index[(texts, kind)]


def short(t):             # the values lose their parenthesis: "Respect (Auto Velocity, ...)" -> "Respect"
    return tuple(re.sub(r"\s*[（(][^）)]*[）)]", "", x) for x in t)


SCREEN = ("cat_screen", "cat_exit", "gear", "gear_left", "gear_center", "gear_right", "difficulty", "easy", "normal", "hard", "sound_out",
          "earphone", "speaker", "autosave", "autosave_warn", "help_screen", "help_rules", "help_controls", "help_video", "help_textures",
          "help_audio", "help_general", "help_exit", "help_gear", "help_difficulty", "help_sound", "help_autosave", "pick", "back")


def main():
    title, note = sid(EXTRA["title"], "label"), sid(EXTRA["note"], "note")
    scr = {n: sid(EXTRA[n], "note" if n.startswith(("help", "autosave_warn")) else "value" if n.startswith(("gear_", "easy", "normal", "hard", "earphone", "speaker", "pick", "back")) else "label")
           for n in SCREEN}
    toast = [sid(EXTRA["toast_run"], "label"), sid(EXTRA["toast_done"], "label")]
    olaunch = sid(loc("options.open_launcher"), "label")
    orestart = [sid(loc("options.restart"), "label"), sid(loc("options.restart.confirm"), "label"), sid(loc("options.restart.hint"), "note")]
    kb = [sid(loc("options.keyboard"), "label"), sid(loc("options.keyboard.reset"), "label"), sid(loc("options.keyboard.press"), "note"),
          sid(loc("options.keyboard.none"), "value"), sid(loc("options.keyboard.reserved"), "note")]
    pad = [sid(loc("options.controller"), "label"), sid(loc("options.controller.reset"), "label"), sid(loc("options.controller.press"), "note")]
    tabs = [sid(loc("options.tab." + name), "value") for name, _ in TABS]
    tabof = {k: (i, j) for i, (_, ks) in enumerate(TABS) for j, k in enumerate(ks)}
    kbtab, kbpos = tabof["keymap"]
    extra = [sid(EXTRA["not_built"], "value"), sid(EXTRA["texpack_hint"], "note"), sid(EXTRA["model_hint"], "note"), sid(EXTRA["restore_q"], "label"),
             sid(EXTRA["apply_q"], "label"), sid(EXTRA["btn_restart"], "value"), sid(EXTRA["btn_cancel"], "value")]
    moved = [sid(EXTRA["moved_q"], "label"), sid(EXTRA["moved_hint"], "note"), sid(EXTRA["moved_ok"], "value")]
    hints = [sid(EXTRA[n], "hint") for n in ("hint_pre", "hint_post", "select", "bksp")]
    cal = {n: sid(EXTRA["cal_" + n], "note" if n.startswith(("how", "few", "adjust")) else "label")
           for n in ("audio", "video", "test", "how_audio", "how_video", "how_test", "go", "stop", "result", "error", "few", "save",
                     "drop", "how_audio_kb", "how_video_kb", "back", "title", "full", "only_audio", "only_video", "try", "zero", "exit", "again", "menu", "discard", "adjust")}
    acts = [sid(loc("keymap.play." + a), "label") for a in ACTIONS]       # the keyboard: what the key does in a song
    pads = [sid(loc("keymap.action." + a), "label") for a in ACTIONS]     # the controller: the PSP's button
    rows = []
    for key, label, vals, live, andn, kind in OPTS:
        rows.append((key, sid(loc(label), "label"), vals if kind == K_NUM else [(v, sid(short(t), "value")) for v, t in vals], live, andn, kind, *tabof[key]))
    body = ["/* Generated by scripts/gen_opt_text.py, do not edit. 4-bit coverage masks (two pixels a byte, high nibble first)\n"
            " * at 2 pixels per 480x272 unit; Noto Sans CJK Bold, SIL OFL 1.1; the words are the launcher's own (launcher/locales). */\n"
            "#include \"opt_text.h\"\n\n"]
    cells = []
    for i, (texts, kind) in enumerate(strs):
        row = []
        for li, t in enumerate(texts):
            im = render(t, kind)
            px = im.tobytes()
            if len(px) % 2:
                px += b"\0"
            pk = bytes(((px[k] >> 4) << 4) | (px[k + 1] >> 4) for k in range(0, len(px), 2))
            body.append("static const unsigned char s%d_%d[] = {%s};\n" % (i, li, ",".join(str(b) for b in pk)))
            row.append("{ %d, %d, s%d_%d }" % (im.width, im.height, i, li))
        cells.append("    { %s },\n" % ", ".join(row))
    gl = []
    for c in range(32, 127):
        im = render_glyph(chr(c))
        px = im.tobytes()
        if len(px) % 2:
            px += b"\0"
        pk = bytes(((px[k] >> 4) << 4) | (px[k + 1] >> 4) for k in range(0, len(px), 2))
        body.append("static const unsigned char g%d[] = {%s};\n" % (c, ",".join(str(b) for b in pk)))
        gl.append("    { %d, %d, g%d },\n" % (im.width, im.height, c))
    body.append("\n/* printable ASCII 32..126, one fixed-advance mask each (w = the advance), for the key names drawn at run time */\nconst es_opt_mask es_opt_glyphs[95] = {\n" + "".join(gl) + "};\n")
    body.append("\nconst es_opt_mask es_opt_masks[ES_OPT_NSTR][ES_OPT_LANGS] = {\n" + "".join(cells) + "};\n\n")
    out = []
    for key, lab, vals, live, andn, kind, tab, pos in rows:
        num = kind == K_NUM
        out.append('    { "%s", %d, %d, %d, %d, %d, %d, %d, { %s }, { %s } },\n' % (
            key, lab, 0 if num else len(vals), live, andn, tab, pos, kind, "" if num else ", ".join('"%s"' % v for v, _ in vals),
            ", ".join(map(str, vals)) if num else ", ".join(str(s) for _, s in vals)))
    body.append("const int es_opt_kb_act[16] = { %s };   /* string ids of the 16 keyboard actions */\n\n" % ", ".join(map(str, acts)))
    body.append("const int es_opt_pad_act[16] = { %s };  /* the same for the controller map */\n\n" % ", ".join(map(str, pads)))
    body.append("const int es_opt_tab_str[ES_OPT_NTABS] = { %s };   /* the tab names, in OPTION_TABS order */\n\n" % ", ".join(map(str, tabs)))
    body.append("const es_opt_def es_opt_defs[ES_OPT_N] = {\n" + "".join(out) + "};\n")
    (ROOT / "game/opt_text.c").write_text("".join(body))
    (ROOT / "game/opt_text.h").write_text("""/* The texts and the table of the in-game options dialog (generated by scripts/gen_opt_text.py). */
#ifndef ES_OPT_TEXT_H
#define ES_OPT_TEXT_H

#define ES_OPT_LANGS 5
#define ES_OPT_N %d
#define ES_OPT_NSTR %d
#define ES_OPT_MAXV 10
#define ES_OPT_TITLE %d       /* string ids */
#define ES_OPT_NOTE %d
#define ES_OPT_LAUNCHER %d      /* the last row: open the launcher */
#define ES_OPT_RESTART %d       /* the row above it: restart the game; its question and its hint */
#define ES_OPT_RESTART_Q %d
#define ES_OPT_RESTART_HINT %d
#define ES_OPT_KEYBOARD %d      /* the keyboard map: the row, "Restore default", "Press a key", "none", "reserved" */
#define ES_OPT_KB_RESET %d
#define ES_OPT_KB_PRESS %d
#define ES_OPT_KB_NONE %d
#define ES_OPT_KB_RESERVED %d
#define ES_OPT_CONTROLLER %d    /* the controller map: the row, "Restore default", "Press a button" */
#define ES_OPT_PAD_RESET %d
#define ES_OPT_PAD_PRESS %d
#define ES_OPT_TOAST_RUN %d     /* the texture upscaler's toast: "Upgrading new textures" and "New textures ready" (the count is drawn after it) */
#define ES_OPT_TOAST_DONE %d
#define ES_OPT_NOT_BUILT %d     /* "Not built" (the AI pack row with no pack), the two notes under the pack rows, "Restore the default options?" */
#define ES_OPT_TEXPACK_HINT %d
#define ES_OPT_MODEL_HINT %d
#define ES_OPT_RESTORE_Q %d
#define ES_OPT_APPLY_Q %d       /* "Restart to apply the changes?" and its two buttons */
#define ES_OPT_BTN_RESTART %d
#define ES_OPT_BTN_CANCEL %d
#define ES_OPT_MOVED_Q %d       /* the box SELECT on the title shows once: two lines and its button */
#define ES_OPT_MOVED_HINT %d
#define ES_OPT_MOVED_OK %d
#define ES_OPT_HINT_PRE %d       /* the title's hint: "Press ", the SELECT word, " for options" */
#define ES_OPT_HINT_POST %d
#define ES_OPT_HINT_SELECT %d
#define ES_OPT_HINT_BKSP %d
#define ES_OPT_CAL_AUDIO %d     /* the calibration (game/calib.c): stage names, instructions, result screen */
#define ES_OPT_CAL_VIDEO %d
#define ES_OPT_CAL_TEST %d
#define ES_OPT_CAL_HOW_AUDIO %d
#define ES_OPT_CAL_HOW_VIDEO %d
#define ES_OPT_CAL_HOW_TEST %d
#define ES_OPT_CAL_GO %d
#define ES_OPT_CAL_STOP %d
#define ES_OPT_CAL_RESULT %d
#define ES_OPT_CAL_ERROR %d
#define ES_OPT_CAL_FEW %d
#define ES_OPT_CAL_SAVE %d
#define ES_OPT_CAL_DROP %d
#define ES_OPT_CAL_HOW_AUDIO_KB %d  /* the same two with the keyboard's keys */
#define ES_OPT_CAL_HOW_VIDEO_KB %d
#define ES_OPT_CAL_BACK %d
#define ES_OPT_CAL_TITLE %d
#define ES_OPT_CAL_FULL %d
#define ES_OPT_CAL_ONLY_AUDIO %d
#define ES_OPT_CAL_ONLY_VIDEO %d
#define ES_OPT_CAL_TRY %d
#define ES_OPT_CAL_ZERO %d
#define ES_OPT_CAL_EXIT %d
#define ES_OPT_CAL_AGAIN %d
#define ES_OPT_CAL_MENU %d
#define ES_OPT_CAL_DISCARD %d
#define ES_OPT_CAL_ADJUST %d
%s#define ES_OPT_K_VAL 0          /* es_opt_def.kind */
#define ES_OPT_K_BOOL 1         /* a JSON boolean in launcher.json (values "true" and "false") */
#define ES_OPT_K_LANG 2         /* the language: also changes the dialog's own */
#define ES_OPT_K_PACK 3         /* the AI pack on/off: only with a built pack */
#define ES_OPT_K_ACT 4          /* an action row (restore defaults), no value */
#define ES_OPT_K_NUM 5          /* a number: str[] is {min, max, step}, no value list; the default is 0 */
#define ES_OPT_NTABS %d         /* the launcher's OPTION_TABS: names in es_opt_tab_str; each option has its tab and its place in it */
#define ES_OPT_KB_TAB %d        /* the tab and the place of the "Keyboard" row (the launcher's "keymap") */
#define ES_OPT_KB_POS %d

typedef struct { int w, h; const unsigned char *a; } es_opt_mask;     /* w x h pixels, 4 bits each, packed */

typedef struct {
    const char *key;               /* the launcher.json key */
    int label;                     /* string id */
    int nvals;
    int live;                      /* 1: applied at once; 0: after a restart (measured, docs/options-dialog.md); 2: only the launcher uses it (no note) */
    int android_n;                 /* values on Android (0: all of them, -1: the option is not there) */
    int tab, pos;                  /* its tab (index in OPTION_TABS) and its place among that tab's rows */
    int kind;                      /* ES_OPT_K_* */
    const char *val[ES_OPT_MAXV];  /* the launcher.json values */
    int str[ES_OPT_MAXV];          /* their string ids */
} es_opt_def;

extern const es_opt_mask es_opt_masks[ES_OPT_NSTR][ES_OPT_LANGS];
extern const es_opt_mask es_opt_glyphs[95];
extern const es_opt_def es_opt_defs[ES_OPT_N];
extern const int es_opt_kb_act[16];
extern const int es_opt_pad_act[16];
extern const int es_opt_tab_str[ES_OPT_NTABS];

#endif
""" % (len(rows), len(strs), title, note, olaunch, *orestart, *kb, *pad, *toast, *extra, *moved, *hints, *cal.values(),
       "".join("#define ES_OPT_%s %d\n" % (n.upper(), i) for n, i in scr.items()), len(TABS), kbtab, kbpos))
    print("wrote game/opt_text.[ch]: %d strings, %d options" % (len(strs), len(rows)))


main()
