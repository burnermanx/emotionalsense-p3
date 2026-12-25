"""Keyboard and controller maps: the key and the controller button of each PSP action.

launcher.json keeps one string per action ("kb_cross": "Z", "pad_cross": "A"), which RecompLauncher and the game's own
lists write too. In memory the launcher (and --keymap) uses the text "cross=z,circle=x": only what differs from the default, key names as SDL names them for the player's layout
(`SDL_GetKeyName`: "z", "Return", "Left", "Left Shift"), the same rules as psprecomp/src/window.c. Escape, F9, F11 and
F12 are reserved; a key another action holds swaps places; only the triggers may have no key."""
import json
import sys
from typing import Dict, Optional, Tuple

ACTIONS = ("up", "down", "left", "right", "cross", "circle", "square", "triangle", "l", "r",
           "start", "select", "stick_left", "stick_right", "trigger_left", "trigger_right")
DEFAULTS = {"up": "Up", "down": "Down", "left": "Left", "right": "Right", "cross": "z", "circle": "x",
            "square": "a", "triangle": "s", "l": "q", "r": "w", "start": "Return", "select": "Backspace",
            "stick_left": "Left Shift", "stick_right": "Right Shift", "trigger_left": "none", "trigger_right": "none"}
LABELS = {"up": "Up", "down": "Down", "left": "Left", "right": "Right", "cross": "Cross", "circle": "Circle",
          "square": "Square", "triangle": "Triangle", "l": "L", "r": "R", "start": "START", "select": "SELECT",
          "stick_left": "Left turntable", "stick_right": "Right turntable", "trigger_left": "Trigger L (LT)",
          "trigger_right": "Trigger R (RT)"}
# The keyboard lists' rows: Track 1 to 6 as DJMAX RESPECT numbers them, then the rest. Down and SELECT do nothing in a song.
SHOWN = ("left", "up", "right", "square", "triangle", "circle", "cross", "l", "r", "start",
         "stick_left", "stick_right", "trigger_left", "trigger_right")
# the diagram over the keyboard list: (action, caption, x centre, row, half width), Track 1 to 6 left to right
BOXES = (("stick_left", "Side L", 96, 0, 56), ("left", "1", 232, 0, 44), ("up", "2", 326, 0, 44), ("right", "3", 420, 0, 44),
         ("square", "4", 516, 0, 44), ("triangle", "5", 610, 0, 44), ("circle", "6", 704, 0, 44), ("stick_right", "Side R", 836, 0, 56),
         ("l", "Speed -", 232, 1, 66), ("r", "Speed +", 376, 1, 66), ("cross", "Fever", 560, 1, 66), ("start", "Pause", 704, 1, 66))


def box_name(key: str) -> str:
    """A key's name, short enough for a box of the diagram."""
    if key == "none":
        return "-"
    for long, short in (("Left ", "L "), ("Right ", "R "), ("Keypad ", "KP "), ("Return", "Enter"), ("Backspace", "Bksp")):
        if key.startswith(long):
            key = short + key[len(long):]
            break
    return key.upper() if len(key) == 1 else key


RESERVED = ("escape", "f9", "f11", "f12")
PRESSED, OK, RESERVED_KEY, UNKNOWN = "pressed", "ok", "reserved", "unknown"

# names a browser-based launcher (RecompLauncher) writes -> SDL's; the same table as psprecomp/src/window.c
ALIASES = {"shift": "Left Shift", "ctrl": "Left Ctrl", "alt": "Left Alt", "page up": "PageUp", "page down": "PageDown",
           "caps lock": "CapsLock", "period": ".", "minus": "-", "semicolon": ";", "quote": "'", "backquote": "`",
           "bracketleft": "[", "bracketright": "]", "slash": "/", "backslash": "\\"}

# the controller: the first 12 actions, one button each; face buttons by position (A is the bottom one)
PAD_ACTIONS = ACTIONS[:12]
PAD_NAMES = (("A", "Cross"), ("B", "Circle"), ("X", "Square"), ("Y", "Triangle"), ("LB", "L1"), ("RB", "R1"),
             ("LT", "L2"), ("RT", "R2"), ("LS", "L3"), ("RS", "R3"), ("Back", "Select", "Share", "View", "Create"),
             ("Start", "Options", "Menu"), ("D-Pad Up", "DPad Up"), ("D-Pad Down", "DPad Down"),
             ("D-Pad Left", "DPad Left"), ("D-Pad Right", "DPad Right"))
PAD_DEFAULTS = {"up": "D-Pad Up", "down": "D-Pad Down", "left": "D-Pad Left", "right": "D-Pad Right", "cross": "A",
                "circle": "B", "square": "X", "triangle": "Y", "l": "LB", "r": "RB", "start": "Start", "select": "Back"}

# Tk keysym -> SDL key name, for what a character does not say
TK_TO_SDL = {
    "Return": "Return", "KP_Enter": "Keypad Enter", "space": "Space", "BackSpace": "Backspace", "Tab": "Tab",
    "ISO_Left_Tab": "Tab", "Left": "Left", "Right": "Right", "Up": "Up", "Down": "Down", "Delete": "Delete",
    "Insert": "Insert", "Home": "Home", "End": "End", "Prior": "PageUp", "Next": "PageDown",
    "Shift_L": "Left Shift", "Shift_R": "Right Shift", "Control_L": "Left Ctrl", "Control_R": "Right Ctrl",
    "Alt_L": "Left Alt", "Alt_R": "Right Alt", "Caps_Lock": "CapsLock", "Escape": "Escape",
    "KP_Add": "Keypad +", "KP_Subtract": "Keypad -", "KP_Multiply": "Keypad *", "KP_Divide": "Keypad /",
    "KP_Decimal": "Keypad .", "KP_Separator": "Keypad .",
}
TK_TO_SDL.update({"F%d" % i: "F%d" % i for i in range(1, 13)})
TK_TO_SDL.update({"KP_%d" % i: "Keypad %d" % i for i in range(10)})


# The number pad. NumLock off, X11 names the key by what it does; Windows names a digit like the top row's (only the code tells).
TK_TO_SDL.update({"KP_" + n: "Keypad %s" % d for n, d in (("Insert", 0), ("End", 1), ("Down", 2), ("Next", 3), ("Left", 4), ("Begin", 5),
                                                         ("Right", 6), ("Home", 7), ("Up", 8), ("Prior", 9), ("Delete", "."))})
_WIN_PAD = {96 + i: "Keypad %d" % i for i in range(10)}
_WIN_PAD.update({106: "Keypad *", 107: "Keypad +", 109: "Keypad -", 110: "Keypad .", 111: "Keypad /"})


def from_tk(keysym: str, char: str = "", keycode: int = 0, windows: bool = sys.platform == "win32") -> Optional[str]:
    """The SDL name of the key Tk reports (event.keysym, event.char), None when it has none we know."""
    if windows and keycode in _WIN_PAD:
        return _WIN_PAD[keycode]
    if keysym in TK_TO_SDL:
        return TK_TO_SDL[keysym]
    if len(keysym) == 1:                        # letters and digits: the layout's own character
        return keysym.lower()
    if len(char) == 1 and char.isprintable() and not char.isspace():
        return char.lower()
    return None


def canon(name: str) -> str:
    """One spelling per key: a single character is lower case, 'none' is 'none'."""
    name = name.strip()
    if name.lower().startswith("numpad "):
        name = "Keypad " + name[7:]
    name = ALIASES.get(name.lower(), name)
    if len(name) == 1:
        return name.lower()
    return "none" if name.lower() == "none" else name


def parse(spec: str) -> Dict[str, str]:
    """The text to a full map (default plus the pairs that are valid); pairs the game would refuse are dropped."""
    m = dict(DEFAULTS)
    for pair in (spec or "").split(","):
        act, _, key = pair.partition("=")
        if act.strip() in m:
            set_key(m, act.strip(), key)
    return m


def serialize(m: Dict[str, str]) -> str:
    """Only what differs from the default."""
    return ",".join("%s=%s" % (a, m[a]) for a in ACTIONS if m.get(a, DEFAULTS[a]) != DEFAULTS[a])


def set_key(m: Dict[str, str], action: str, key: str) -> str:
    """Give `action` the key. A key held by another action swaps with it. Returns OK, RESERVED_KEY or UNKNOWN."""
    key = canon(key)
    if action not in DEFAULTS or not key or "," in key or "=" in key:
        return UNKNOWN
    if key.lower().startswith(("mouse", "wheel")):    # a browser-based launcher offers them; the game has no such key
        return UNKNOWN
    if key.lower() in RESERVED:
        return RESERVED_KEY
    if key == "none" and action not in ("trigger_left", "trigger_right"):
        return UNKNOWN
    if key != "none":
        for other in ACTIONS:
            if other != action and m[other].lower() == key.lower():
                m[other] = m[action]
    m[action] = key
    return OK


def normalize(spec: str) -> str:
    """What the launcher passes to the game: valid pairs only, in the canonical order."""
    return serialize(parse(spec))


def pairs(spec: str) -> Tuple[Tuple[str, str], ...]:
    m = parse(spec)
    return tuple((a, m[a]) for a in ACTIONS)


def pad_button(name: str) -> Optional[str]:
    """The canonical name of a controller button, None when unknown."""
    low = str(name).strip().lower()
    return next((n[0] for n in PAD_NAMES if low in (x.lower() for x in n)), None)


def set_pad(m: Dict[str, str], action: str, name: str) -> bool:
    """Give `action` the button; a button another action holds swaps with it."""
    btn = pad_button(name)
    if action not in PAD_DEFAULTS or btn is None:
        return False
    for other in PAD_ACTIONS:
        if other != action and m[other] == btn:
            m[other] = m[action]
    m[action] = btn
    return True


def pad_parse(spec: str) -> Dict[str, str]:
    m = dict(PAD_DEFAULTS)
    for pair in (spec or "").split(","):
        act, _, name = pair.partition("=")
        set_pad(m, act.strip(), name)
    return m


def pad_serialize(m: Dict[str, str]) -> str:
    return ",".join("%s=%s" % (a, m[a]) for a in PAD_ACTIONS if m[a] != PAD_DEFAULTS[a])


def from_file(data: dict) -> Tuple[str, str]:
    """launcher.json -> (keymap text, padmap text). "kbmap" / "padmap" hold the last resolved maps; a "kb_*" / "pad_*"
    entry counts only when it differs from them, because RecompLauncher writes just the action the player changed (the
    button it takes must swap away from the action that held it). The names are new in 0.6.0, so a map saved before the menus had fixed keys
    is not read: the keyboard starts over."""
    base_k, base_p = parse(str(data.get("kbmap", "") or "")), pad_parse(str(data.get("padmap", "") or ""))
    keys, pad = dict(base_k), dict(base_p)
    for a in ACTIONS:
        v = data.get("kb_" + a)
        if isinstance(v, str) and canon(v or "none").lower() != base_k[a].lower():
            set_key(keys, a, v or "none")
    for a in PAD_ACTIONS:
        v = data.get("pad_" + a)
        if isinstance(v, str) and pad_button(v) != base_p[a]:
            set_pad(pad, a, v)
    return serialize(keys), pad_serialize(pad)


def to_file(keymap: str, padmap: str) -> dict:
    """The entries to write: the resolved maps, and every action (a letter in upper case, as RecompLauncher writes it,
    no key as "")."""
    keys, pad = parse(keymap), pad_parse(padmap)
    out = {"kbmap": serialize(keys), "padmap": pad_serialize(pad)}
    for a in ACTIONS:
        k = keys[a]
        out["kb_" + a] = "" if k == "none" else k.upper() if len(k) == 1 else k
    out.update({"pad_" + a: pad[a] for a in PAD_ACTIONS})
    return out


def sync_file(path) -> None:
    """Resolve what RecompLauncher changed and write it back, so it shows the swaps and the game reads a map without
    two actions on one key. Every other entry is kept."""
    try:
        data = json.loads(path.read_text())
        if not any(k == "kbmap" or k.startswith(("kb_", "pad_")) for k in data):
            return
        new = dict(data, **to_file(*from_file(data)))
        if new != data:
            path.write_text(json.dumps(new, indent=1))
    except (OSError, ValueError, AttributeError, TypeError):
        pass
