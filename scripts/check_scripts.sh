#!/bin/sh
# Every repository route must still reach gameplay. Run with the null renderer:
# the software renderer is 52-72 ms/frame on the music select and would make
# this test slow and noisy.
set -eu
# The game prints nothing by default; every check below reads its log.
export EMOTIONALSENSE_LOG=1
# The options menu asks "Restart to apply the changes?" only where something restarts the game (the shell): nothing does here, except in check_shell_restart.
export ES_SHELL_RESTART=0
export EMOTIONALSENSE_CARD_MS=0   # the song title card is not held in the scripted routes
root=$(cd "$(dirname "$0")/.." && pwd)
# ES_CHECK_EDITION=kr100 (default) | kr102 | us100 | us101 | us200 | jp: which edition's routes run. The updates (kr102, us101; round 51)
# are prepared by the launcher (es_main.py --update), so their game is <folder>/game/EmotionalSense-P3-game, their ms/ holds the
# PBOOT.PBP and DATA.TPA, and their disc is the base edition's (ES_DISC_EDITION in the table): the scratch copy links that one too. kr100 is the data folder itself (work/data or
# ES_CHECK_DATA); another edition lives in <ES_CHECK_DATA>/editions/<key> (the layout es_dev.py --edition writes) and its host is
# built for it (game/editions/<key>.h): EMOTIONALSENSE_GAME defaults to the build es_dev.py leaves in that folder. Every KR
# address a route uses (the .data/.bss ones in pokes and polls, the scene machine pointer) is moved to the edition's with the
# table: tbl reads a name from it, da shifts a KR .data/.bss address (one shift for all of them in each edition).
ed=${ES_CHECK_EDITION:-kr100}
table="$root/game/editions/$ed.h"
[ -f "$table" ] || { echo "no edition table $table" >&2; exit 1; }
tbl() { sed -n "s/^#define $1[[:space:]][[:space:]]*\(0x[0-9A-Fa-f]*\)u\{0,1\}\([^0-9A-Fa-f].*\)\{0,1\}$/\1/p" "$table" | head -1; }
DS=$(( $(tbl ES_PLAY_MODE_BYTE) - 0x130E5C ))     # 0 in kr100
da() { printf '0x%X' $(( $1 + DS )); }
dp() { printf '0x%08X' $(( $1 + DS )); }           # the same, as the poll lines print it
data=${ES_CHECK_DATA:-"$root/work/data"}   # read-only source: linked/copied below, never run against
if [ "$ed" = kr100 ]; then src=$data; sub=""; else src="$data/editions/$ed"; sub="/editions/$ed"; fi
base=$(sed -n 's/^#define ES_DISC_EDITION "\([a-z0-9]*\)".*/\1/p' "$table" | head -1)   # an update: the edition whose disc it uses
if [ -n "$base" ]; then dev=$src/game; else dev=$src/build/game; fi
game=${EMOTIONALSENSE_GAME:-$( [ "$ed" = kr100 ] && echo "$root/build/game/EmotionalSense-P3-game" || echo "$dev/EmotionalSense-P3-game" )}
edir() { echo "$1$sub"; }    # the folder the game uses inside a data directory made by mkdata

# The game rewrites SD.BIN while it runs, so the routes must never see the real
# save: the read-only parts are linked, ms/ is copied to a scratch directory.
tmp=$(mktemp -d)
wrap=$(mktemp -d)
trap 'rm -rf "$tmp" "$wrap"' EXIT INT TERM
mkdata() {   # <dir>: disc and module linked, ms copied (and the disc's LBAs), the way the game reads an edition folder
    case $(mkdir -p "$1" && cd "$1" && pwd -P) in */work/data) echo "refusing to run on work/data" >&2; return 1 ;; esac
    e=$(edir "$1"); mkdir -p "$e"
    ln -s "$src/disc" "$e/disc"; ln -s "$src/module" "$e/module"; cp -a "$src/ms" "$e/ms"
    if [ -f "$src/disc_lba.txt" ]; then cp "$src/disc_lba.txt" "$e/disc_lba.txt"; fi
    if [ -n "$base" ]; then   # an update: the base edition's disc (and its LBAs) next to it, where the host looks (psp_io_set_disc_root)
        if [ "$base" = kr100 ]; then bs=$data; bd=$1; else bs=$data/editions/$base; bd=$1/editions/$base; fi
        mkdir -p "$bd"; ln -s "$bs/disc" "$bd/disc"
        if [ -f "$bs/disc_lba.txt" ]; then cp "$bs/disc_lba.txt" "$bd/disc_lba.txt"; fi
    fi
}
gamebin=$game
if [ "$ed" != kr100 ]; then   # every call gets --edition; --data stays the root that holds editions/<key>
    printf '#!/bin/sh\nLD_LIBRARY_PATH="%s:${LD_LIBRARY_PATH:-}" exec "%s" --edition %s "$@"\n' "$(dirname "$game")" "$game" "$ed" > "$wrap/game"; chmod +x "$wrap/game"; game="$wrap/game"
fi
mkdata "$tmp"
echo "edition $ed: game $game, data $src"
# Guard: the directory the game runs on must be the scratch copy, never work/data.
case $(cd "$tmp" && pwd -P) in */work/data) echo "refusing to run on work/data" >&2; exit 1 ;; esac

# check <script> <frames> [scene] [confirm]: the route must reach <scene>
# (default 3, gameplay); with confirm=cross the game runs in cross-confirm mode.
check() {
    script=$1
    frames=$2
    scene=${3:-3}
    confirm=${4:-circle}
    log=$(mktemp)
    EMOTIONALSENSE_CONFIRM=$confirm \
    EMOTIONALSENSE_SCRIPT="@$script" EMOTIONALSENSE_POLL=scene \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames "$frames" --renderer null \
        >/dev/null 2>"$log" || true
    want=$(printf '0x0805E874 = 0x%08X' "$scene")
    if ! grep -q "$want" "$log"; then
        echo "FAIL: $(basename "$script") ($confirm) did not reach scene $scene" >&2
        grep "poll\[" "$log" | tail -5 >&2 || true
        rm -f "$log"
        return 1
    fi
    rm -f "$log"
    echo "OK: $(basename "$script") ($confirm) reaches scene $scene"
}

check "$root/scripts/gameplay_fast.script" 1400
check "$root/scripts/screens_fast.script" 1900
# The unlock fix must leave the song list usable: 4T and 4.2T both enter a
# song that the original save had locked.
check "$root/scripts/freestyle_4t.script" 2300
check "$root/scripts/freestyle_select.script" 2300
# 4.2T from PLAY MODE SELECT, not from the style key in the list.
check "$root/scripts/mode_42t.script" 2400
check "$root/scripts/mode_62t.script" 2400

# The same routes in cross-confirm mode, with circle and cross swapped in the
# menu presses (0x2000 <-> 0x4000). They prove the menu swap lands on the same
# screens; a circle-confirm script under --confirm cross must NOT get there
# (checked by hand). LOUNGE is scene 9.
check "$root/scripts/gameplay_fast_cross.script" 1400 3 cross
check "$root/scripts/screens_fast_cross.script" 1900 3 cross
check "$root/scripts/freestyle_4t_cross.script" 2300 3 cross
check "$root/scripts/freestyle_select_cross.script" 2300 3 cross
check "$root/scripts/mode_42t_cross.script" 2400 3 cross
check "$root/scripts/mode_62t_cross.script" 2400 3 cross
check "$root/scripts/lounge_cross.script" 1900 9 cross
check "$root/scripts/lounge.script" 1900 9

# --- Fever mode (FV). The route holds the life, widens the MAX window so the gauge
# fills, never presses CROSS (the Fever button) and forces the game's own auto-fever
# flag (F+0x148) to 0, so only the host's Respect mode can start the Fever. The poll
# is the Fever-running byte (F+0x13B) through the scene machine, no heap address.
J="*$(tbl ES_APP_PTR)+0*+0xC*"
fever_pokes="${J}+0x7FC:0x42C80000,${J}+0x560*+0x10:0x7f:1,${J}+0x564*+0x148:0:1"
check_fever() {   # mode expectation(1 = Fever must start, 0 = must not)
    log=$(mktemp)
    EMOTIONALSENSE_FEVER=$1 EMOTIONALSENSE_POKE="$fever_pokes" EMOTIONALSENSE_POLL="${J}+0x564*+0x13B:b" \
    EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/fever_lanes.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames 5700 --renderer null >/dev/null 2>"$log" || true
    if grep -q '= 0x00000001' "$log"; then got=1; else got=0; fi
    rm -f "$log"
    if [ "$got" != "$2" ]; then echo "FAIL: fever mode $1 (Fever started: $got, expected $2)" >&2; return 1; fi
    echo "OK: fever $1 ($([ "$2" = 1 ] && echo starts by itself || echo waits for the button))"
}
check_fever respect 1
check_fever original 0

# --- Exit from the title (EX): No keeps the title, Yes exits with code 0.
check_exit() {
    log=$(mktemp)
    rc=0
    EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/exit_title.script" EMOTIONALSENSE_POLL=scene \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames 4000 --renderer null >/dev/null 2>"$log" || rc=$?
    ok=1
    [ "$rc" = 0 ] || ok=0
    [ "$(grep -c 'exit: confirmation opened' "$log")" = 2 ] || ok=0
    grep -q 'exit: dialog closed, staying' "$log" || ok=0
    grep -q 'exit: yes, closing the game' "$log" || ok=0
    # still the title when it left: the scene word never moved past 1
    if grep 'poll\[' "$log" | grep -q '0x0805E874 = 0x0000000[2-9]'; then ok=0; fi
    if [ "$ok" != 1 ]; then echo "FAIL: exit from the title (rc=$rc)" >&2; grep -E 'exit:|poll\[' "$log" | tail -8 >&2; rm -f "$log"; return 1; fi
    rm -f "$log"
    echo "OK: exit_title.script: No stays on the title, Yes exits with code 0"
}
check_exit

# --- The options screen: START on the title's OPTION item opens it (SELECT only takes the carousel there). The routes drive its three
# columns (category, row, value): up/down move, right or confirm go in, cancel goes back; cancel on the categories closes.
opt_keys() {   # the edition's confirm ($k) and cancel ($kc) buttons
    if grep -q "^#define ES_NATIVE_CONFIRM_CROSS 1" "$table"; then k=4000; kc=2000; cm=cross; else k=2000; kc=4000; cm=circle; fi
}
opt_start() {   # <name>: a route that reaches the title, moves to OPTION and opens the screen; st appends presses to it
    opt_keys; scr="$wrap/$1.script"; t=750
    printf '400:2000:5\n600:0020:5\n640:0020:5\n680:0020:5\n720:0008:5\n' > "$scr"
}
st() { for key; do printf '%s:%s:5\n' "$t" "$key" >> "$scr"; t=$((t+15)); done; }   # 10 up, 20 right, 40 down, 80 left

# Xbox symbols (live), a restart-only scale, the speed rule and the song gear (the game's own byte: SD.BIN changes in that byte only).
check_options() {
    log=$(mktemp)
    rm -f "$tmp/launcher.json"
    opt_start options
    st 0020 0020 0040 "$k" "$kc"                                          # Game screen: the next gear
    st 0040 0040 0020 0040 0020 0040 0040 "$k" "$kc"                      # Controls: button symbols auto -> xbox
    st 0040 0020 0020 0040 "$k" "$kc"                                     # Video: scale auto -> native
    st 0010 0010 0020 0040 0020 0040 "$k" "$kc" "$kc"                     # Rules: speed -> original; close
    sd=$(ls "$(edir "$tmp")"/ms/PSP/SAVEDATA/*/SD.BIN 2>/dev/null | head -1)
    [ -z "$sd" ] || cp "$sd" "$wrap/sd.before"
    rc=0
    EMOTIONALSENSE_BUTTONS=auto EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames $((t+60)) --renderer null >"$log" 2>&1 || rc=$?
    ok=1
    [ "$rc" = 0 ] || ok=0
    [ "$(grep -c 'options: screen opened' "$log")" = 1 ] || ok=0
    grep -q 'options: screen opened at vblank 7' "$log" || ok=0           # by START at 720, not by SELECT at 560
    [ "$(grep -c 'options: screen closed' "$log")" = 1 ] || ok=0
    grep -q 'options: button_style = xbox (live, saved)' "$log" || ok=0
    grep -q '"button_style": "xbox"' "$tmp/launcher.json" || ok=0
    grep -q 'options: scale = native' "$log" || ok=0
    grep -q 'options: speed = original' "$log" || ok=0
    grep -q '"scale": "native"' "$tmp/launcher.json" || ok=0
    grep -q '"speed": "original"' "$tmp/launcher.json" || ok=0
    if [ -n "$sd" ]; then
        grep -q 'options: SD.BIN updated (1 byte(s))' "$log" || ok=0
        [ "$(cmp -l "$wrap/sd.before" "$sd" | awk '{ print $1 }')" = 2 ] || ok=0   # cmp counts from 1: the gear is offset 1
        cp "$wrap/sd.before" "$sd"
    fi
    grep -q 'exit: confirmation opened' "$log" && ok=0
    grep -q 'title: left' "$log" && ok=0
    want=$(sed -n 's/^project(emotionalsense VERSION \([0-9.]*\).*/\1/p' "$root/CMakeLists.txt" | sed 's/\.0$//')
    grep -q "^version on the title: $want\$" "$log" || ok=0
    if [ "$ok" != 1 ]; then echo "FAIL: options screen (rc=$rc, version '$want')" >&2; grep -E 'options:|title:|version on|exit:' "$log" | tail -12 >&2; rm -f "$log"; return 1; fi
    rm -f "$log" "$tmp/launcher.json"
    echo "OK: options screen: START on OPTION opens (SELECT does not), options written to launcher.json, the gear to SD.BIN, the title stays"
}
check_options

# The game's own OPTION runs under the screen (round 120; an edition whose table has ES_TITLE_SUB_OPTION). Three visits:
# "Restore defaults?" answered No, unchanged close; the next gear (SD.BIN changes in that byte only, so the game's "Save changes
# and quit?" was answered No); "Calibrate", which opens only once the game is back on the title.
check_option_over() {
    grep -q '^#define ES_TITLE_SUB_OPTION' "$table" || { echo "SKIP: the edition has no ES_TITLE_SUB_OPTION"; return 0; }
    opt_start over
    st 0040 0040 0040 0040 0040 0040 0020 0010 "$k" "$k" "$kc" "$kc"; t=$((t+90))
    st 0008; t=$((t+45)); st 0020 0020 0040 "$k" "$kc" "$kc"; t=$((t+120))
    st 0008; t=$((t+45)); st 0040 0040 0040 0040 0040 0020 0010 "$k"; t=$((t+120)); st "$kc"
    log=$(mktemp); rc=0
    sd=$(ls "$(edir "$tmp")"/ms/PSP/SAVEDATA/*/SD.BIN 2>/dev/null | head -1)
    [ -z "$sd" ] || cp "$sd" "$wrap/sd.before"
    EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames $((t+90)) --renderer null >"$log" 2>&1 || rc=$?
    ok=1; [ "$rc" = 0 ] || ok=0
    for w in 'asked for' covered leaving gone; do [ "$(grep -c "options: game's OPTION $w at" "$log")" = 3 ] || ok=0; done
    grep -q 'exit: dialog closed, staying' "$log" || ok=0
    grep -q 'calib: opened on scene 1' "$log" || ok=0
    grep -q 'calib: closed' "$log" || ok=0
    [ "$(grep -c 'title: shown' "$log")" = 4 ] || ok=0
    if [ -n "$sd" ]; then
        [ "$(cmp -l "$wrap/sd.before" "$sd" | awk '{ print $1 }')" = 2 ] || ok=0
        cp "$wrap/sd.before" "$sd"
    fi
    if [ "$ok" != 1 ]; then echo "FAIL: the game's OPTION under the options screen (rc=$rc)" >&2; grep -E 'options:|title:|calib:|exit:' "$log" | tail -30 >&2; rm -f "$log"; return 1; fi
    rm -f "$log" "$tmp/launcher.json"
    echo "OK: options screen over the game's OPTION: three visits, back on the title each time, only the gear changed in SD.BIN"
}
check_option_over

# ... and on a new profile (made with unlock off) with unlock on: the game holds in RAM unlocks that are not on disk, and only
# its "SAVE & EXIT" would write them (1509 bytes, measured). Gear, difficulty, sound and auto save change exactly 4 bytes.
check_option_over_new() {
    grep -q '^#define ES_TITLE_SUB_OPTION' "$table" || return 0
    mkdata "$tmp/newprof" && rm -rf "$(edir "$tmp/newprof")/ms" && mkdir -p "$(edir "$tmp/newprof")/ms"
    opt_start newprof
    EMOTIONALSENSE_UNLOCK=0 EMOTIONALSENSE_UNLOCK_ITEMS=0 EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_CLOCK=virtual \
        EMOTIONALSENSE_UNCAP=1 EMOTIONALSENSE_SCRIPT="@$(rt_profile)" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp/newprof" --frames 2700 --renderer null >/dev/null 2>&1 || true
    sd=$(ls "$(edir "$tmp/newprof")"/ms/PSP/SAVEDATA/*/SD.BIN 2>/dev/null | head -1)
    [ -n "$sd" ] || { echo "FAIL: the profile route did not create a save" >&2; return 1; }
    cp "$sd" "$wrap/sd.new"
    st 0020 0020 0040 "$k" "$kc" 0040 0020 0020 0040 "$k" "$kc" 0040 0040 0040 0040 0020 0020 0040 "$k" "$kc" 0040 0020 0020 0040 "$k" "$kc" "$kc"
    log=$(mktemp)
    EMOTIONALSENSE_UNLOCK=1 EMOTIONALSENSE_UNLOCK_ITEMS=1 EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$tmp/newprof" --frames $((t+90)) --renderer null >"$log" 2>&1 || true
    changed=$(cmp -l "$wrap/sd.new" "$sd" | awk '{ printf "%s ", $1 }')
    if [ "$changed" != "2 3 5 7 " ] || ! grep -q "options: game's OPTION gone" "$log"; then
        echo "FAIL: new profile, unlock on: SD.BIN bytes changed: $(cmp -l "$wrap/sd.new" "$sd" | wc -l) (wanted 2 3 5 7)" >&2; rm -f "$log"; return 1
    fi
    rm -rf "$log" "$tmp/newprof" "$tmp/launcher.json"
    echo "OK: options screen over the game's OPTION, new profile with unlock on: only the 4 chosen bytes in SD.BIN"
}
rt_profile() {   # the profile route, with the edition's confirm button
    if [ "$cm" = cross ]; then sed 's/:2000:/:X:/; s/:4000:/:2000:/; s/:X:/:4000:/' "$root/scripts/dump/profile.script" > "$wrap/profile.script"; echo "$wrap/profile.script"
    else echo "$root/scripts/dump/profile.script"; fi
}
check_option_over_new

# SELECT on the title: the carousel turns to OPTION and the note shows once per data folder (the second run only turns).
check_select() {
    log=$(mktemp); scr="$wrap/select.script"
    rm -f "$tmp/options_note_seen"
    opt_keys
    printf '400:2000:5\n600:0001:6\n800:%s:5\n' "$k" > "$scr"
    ok=1
    for run in 1 2; do
        rc=0
        EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
            "$game" --data "$tmp" --frames 900 --renderer null >"$log" 2>&1 || rc=$?
        [ "$rc" = 0 ] && [ -f "$tmp/options_note_seen" ] || ok=0
        grep -q 'title: left' "$log" && ok=0
        if [ "$run" = 1 ]; then   # the confirm at 800 closes the note
            grep -q 'options: note closed' "$log" || ok=0
            grep -q 'options: screen opened' "$log" && ok=0
        else                      # no note: the same confirm, now on OPTION, opens the screen
            grep -q 'exit: confirmation opened' "$log" && ok=0
            grep -q 'options: screen opened' "$log" || ok=0
        fi
        [ "$ok" = 1 ] || break
    done
    rm -f "$tmp/options_note_seen"
    if [ "$ok" != 1 ]; then echo "FAIL: SELECT on the title (run $run, rc=$rc)" >&2; grep -E 'options:|title:|exit:' "$log" | tail -12 >&2; rm -f "$log"; return 1; fi
    rm -f "$log"
    echo "OK: SELECT on the title takes the carousel to OPTION, with the note only the first time"
}
check_select

# --- Parity of the launcher's options and the dialog's (round 65): one route changes every option the dialog gained (refresh, the AI pack's four rows,
# key trim, both unlocks, language, update check), then "Restore defaults" (the yes/no box, YES). launcher.json must hold the values, es_main.load_config
# must read them back, and the restore must leave the launcher's own restore result (the same keys). A pack marker (an empty file) lets the pack row turn on.
check_options_parity() {
    rm -rf "$tmp/textures"; mkdir -p "$tmp/textures"; : > "$tmp/textures/.es-complete"
    for pass in change restore; do
        rm -f "$tmp/launcher.json"
        opt_start parity
        st 0040 0040 0040 0020 0040 0040 0040 0040 0020 0040 "$k" "$kc"                    # Video: refresh native -> auto
        st 0040 0040 0020 0040 0020 0040 "$k" 0040 0020 0040 "$k" "$kc"                    # Audio: output -> mono, buffer -> low
        st 0010 0020 0020 0040 "$k"                                                        # Textures: the pack row (the marker makes it on)
        st 0040 0020 0040 "$k" 0040 0020 0040 "$k" 0040 0020 0040 "$k" "$kc"               # model -> dat2, auto upscale -> off, upscale -> lanczos
        st 0010 0010 0020 0010 0020 0040 "$k" "$kc"                                        # Controls: key trim default -> 0
        st 0010 0020 0010 0010 0020 0040 "$k" 0040 0020 0040 "$k" "$kc"                    # Rules: unlock and unlock_items -> false
        st 0040 0040 0040 0040 0040 0020 0040 0020 0040 0040 0040 0040 "$k"                # General: language -> ja (menu texts change)
        st 0040 0020 0040 "$k"                                                             # update check -> off
        if [ "$pass" = restore ]; then st 0040 "$k" 0080 "$k"; fi                          # the restore row, the box, YES (LEFT), confirm
        st "$kc" "$kc"                                                                     # back to the categories, close
        log=$(mktemp); rc=0
        EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
            "$game" --data "$tmp" --frames $((t+60)) --renderer null >"$log" 2>&1 || rc=$?
        ok=1; [ "$rc" = 0 ] || ok=0
        for kv in "refresh = auto" "audio_output = mono" "audio_buf = low" "texpack = on" "texpack_model = dat2" "texpack_auto = off" "tex_upscale = lanczos" "key_trim = 0" \
                  "unlock = false" "unlock_items = false" "language = ja" "app_update_check = off"; do
            grep -q "options: $kv (" "$log" || { ok=0; echo "missing: $kv" >&2; }
        done
        if [ "$pass" = restore ]; then grep -q 'options: defaults restored' "$log" || ok=0; fi
        [ "$ok" = 1 ] && { ES_LAUNCHER_DIR="$root/launcher" python3 - "$tmp" "$pass" <<'PY' || ok=0
import os, sys
sys.path.insert(0, os.environ["ES_LAUNCHER_DIR"])
import es_main
from pathlib import Path
c = es_main.load_config(Path(sys.argv[1]))
keys = ("audio_output", "audio_buf", "refresh", "texpack", "texpack_model", "texpack_auto", "tex_upscale", "key_trim", "unlock", "unlock_items", "app_update_check", "keymap")
got = {k: c[k] for k in keys}
if sys.argv[2] == "change":
    want = {"audio_output": "mono", "audio_buf": "low", "refresh": "auto", "texpack": "on", "texpack_model": "dat2", "texpack_auto": "off", "tex_upscale": "lanczos", "key_trim": "0",
            "unlock": False, "unlock_items": False, "app_update_check": "off", "keymap": ""}
    want = {k: v for k, v in want.items() if k != "keymap"}
    got = {k: v for k, v in got.items() if k != "keymap"}
else:       # what the launcher's restore leaves for these keys: the defaults (es_gui.py "restore": CONFIG_DEFAULTS, minus language and the update notices)
    want = {k: es_main.CONFIG_DEFAULTS[k] for k in keys}
assert got == want, (got, want)
assert c["language"] == "ja", c["language"]
assert isinstance(c["unlock"], bool) and isinstance(c["unlock_items"], bool)
PY
        }
        if [ "$ok" != 1 ]; then echo "FAIL: options parity route, $pass (rc=$rc)" >&2; grep -E 'options:' "$log" | tail -30 >&2; cat "$tmp/launcher.json" >&2; rm -f "$log"; return 1; fi
        rm -f "$log"
    done
    rm -rf "$tmp/launcher.json" "$tmp/textures"
    echo "OK: options dialog: every option of the launcher's tabs changed in the game and read back by load_config; Restore defaults gives the launcher's defaults"
}
check_options_parity

# --- The keyboard map in the options dialog (round 53): on the Controls tab (three R) UP on the first row wraps to key trim (round 65), UP again to "Keyboard", confirm opens the list, confirm on "Up"
# waits for a key; EMOTIONALSENSE_TEST_CAPTURE_KEY presses K then (the window hands it over, nothing reaches the game); the map is applied and
# written to launcher.json (one "key_<action>" each). Then confirm on "Restore default" (DOWN 16 times is too many frames: UP once wraps to it) writes it empty.
check_keymap() {
    log=$(mktemp)
    rm -f "$tmp/launcher.json"
    opt_start keymap
    st 0040 0040 0020 0040 0040 0040 "$k"      # Controls, the Keyboard row: the list
    printf '%s:%s:50\n%s:0010:5\n%s:%s:5\n' $((t+60)) "$k" $((t+180)) $((t+220)) "$k" >> "$scr"
    rc=0
    EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_TEST_CAPTURE_KEY=k EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames $((t+400)) --renderer null >"$log" 2>&1 || rc=$?
    ok=1
    [ "$rc" = 0 ] || ok=0
    grep -q "options: keyboard list opened" "$log" || ok=0
    grep -q "options: keymap = 'left=k' (saved)" "$log" || ok=0
    grep -q "options: keymap = '' (saved)" "$log" || ok=0
    grep -q '"kb_up": "Up"' "$tmp/launcher.json" || ok=0
    # confirm stayed down 50 frames after the capture ended (round 53b): one capture only, the held key does not reopen it
    [ "$(grep -c 'options: keymap = .left=k. (saved)' "$log")" = 1 ] || ok=0
    if [ "$ok" != 1 ]; then echo "FAIL: keyboard map in the options dialog (rc=$rc)" >&2; grep -E 'options:|title:' "$log" | tail -8 >&2; rm -f "$log"; return 1; fi
    rm -f "$log" "$tmp/launcher.json"
    echo "OK: options dialog: the Keyboard list captured K for Left, saved keymap, Restore default cleared it"
}
check_keymap

# --- "Open the launcher" (round 50): the last row of the options dialog, shown when a launcher started the game
# (EMOTIONALSENSE_LAUNCHER_BACK=1), leaves with the exit code 75 (launcher/es_main.py GAME_EXIT_OPEN_LAUNCHER).
check_launcher_back() {
    opt_start back
    st 0010 0010 0020 0010 "$k"                 # General, the last row
    rc=0
    EMOTIONALSENSE_LAUNCHER_BACK=1 EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames $((t+120)) --renderer null >/dev/null 2>&1 || rc=$?
    rm -f "$tmp/launcher.json"
    [ "$rc" = 75 ] || { echo "FAIL: options dialog, Open the launcher (exit code $rc, expected 75)" >&2; return 1; }
    echo "OK: options dialog: Open the launcher leaves with exit code 75"
}
check_launcher_back

# --- "Restart the game" (round 59): the row above "Open the launcher"; OK opens the yes/no box (No by default), LEFT picks Yes, OK
# leaves with the exit code 76 (GAME_EXIT_RESTART). Without the launcher variable the row is not there (no 76).
check_restart() {
    opt_start restart
    st 0010 0010 0020 0010 0010 "$k" 0080 "$k"   # General, the row above the last one; the box: YES
    rc=0
    ES_SHELL_RESTART=0 EMOTIONALSENSE_LAUNCHER_BACK=1 EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames $((t+120)) --renderer null >/dev/null 2>&1 || rc=$?
    [ "$rc" = 76 ] || { echo "FAIL: options dialog, Restart the game (exit code $rc, expected 76)" >&2; return 1; }
    rc=0
    EMOTIONALSENSE_CONFIRM=$cm EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames $((t+120)) --renderer null >/dev/null 2>&1 || rc=$?
    rm -f "$tmp/launcher.json"
    [ "$rc" != 76 ] && [ "$rc" != 75 ] || { echo "FAIL: options dialog shows Restart the game without a launcher (exit code $rc)" >&2; return 1; }
    echo "OK: options dialog: Restart the game leaves with exit code 76, and is absent without the launcher"
}
check_restart

# --- "Restart the game" inside the shell (round 66): the game ends with 76, the shell loads it again in the same process (same pid), and the
# options changed in the menu before the restart are the ones the new run starts with, though the command line still says the old one
# (launcher.json wins on a restart). --restarts 2: three runs, the last one ends by itself. Three ways to the restart:
#   row:  the menu's "Restart the game" row, YES;
#   b:    closing the menu with CANCEL (B) after restart-only changes asks "Restart to apply the changes?": RESTART (--restarts 1);
#   undo: the same box, CANCEL (the default): no restart, launcher.json gets the old values back.
# Elsewhere in this file nothing restarts (ES_SHELL_RESTART=0 above), so the box never asks.
check_shell_restart() {   # row | b | undo
    mode=${1:-row}
    [ -f "$(dirname "$gamebin")/libEmotionalSense-P3-game.so" ] || { echo "SKIP: the game is not built for the shell"; return 0; }
    opt_start shell_restart
    st 0040 0040 0040 0020 0020 0040 0040 "$k" 0040 0020 0040 "$k"      # Video: scale two steps, the present filter one
    case $mode in
        row)  st "$kc" 0040 0040 0040 0020 0010 0010 "$k" 0080 "$k"; n=2; rf="--restarts 2" ;;
        b)    st "$kc" "$kc" 0080 "$k"; n=1; rf="--restarts 1" ;;
        undo) st "$kc" "$kc" "$k"; n=0; rf="" ;;
    esac
    rm -f "$tmp/launcher.json"
    log=$(mktemp); rc=0
    ES_SHELL_RESTART=1 EMOTIONALSENSE_LAUNCHER_BACK=1 EMOTIONALSENSE_CONFIRM=$cm \
    EMOTIONALSENSE_SCRIPT="@$scr" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames $((t+200)) --renderer null --present-filter sharp --stats ${rf-} >"$log" 2>&1 || rc=$?
    json=$(cat "$tmp/launcher.json" 2>/dev/null || true); rm -f "$tmp/launcher.json"
    ok=1; [ "$rc" = 0 ] || ok=0
    [ "$(grep -c '^run .* rc=76 ' "$log")" = "$n" ] || ok=0
    [ "$(grep -c '^run .* rc=0 ' "$log")" = 1 ] || ok=0
    [ "$(grep '^run ' "$log" | sed 's/^run *[0-9]* pid \([0-9]*\) .*/\1/' | sort -u | wc -l)" = 1 ] || ok=0
    grep -q ' mapped 0 ' "$log" || ok=0
    if [ "$mode" = undo ]; then
        grep -q '^options: restart-only changes undone' "$log" || ok=0
        if grep -q '^#define ES_TITLE_SUB_OPTION' "$table"; then grep -q "^options: game's OPTION gone" "$log" || ok=0; fi
        case $json in *'"scale": "auto"'*'"present_filter": "sharp"'*) ;; *) ok=0 ;; esac
        [ "$(grep -c '^present: filter sharp, aa [a-z0-9]*$' "$log")" = 1 ] || ok=0
    else
        [ "$(grep -c '^present: filter sharp, aa [a-z0-9]*$' "$log")" = 1 ] || ok=0
        [ "$(grep -c '^present: filter nearest, aa [a-z0-9]*$' "$log")" = 1 ] || ok=0   # each run's route moves it one step on from what the last one saved
        [ "$mode" = row ] && { [ "$(grep -c '^present: filter linear, aa [a-z0-9]*$' "$log")" = 1 ] || ok=0; }
    fi
    if [ "$ok" != 1 ]; then echo "FAIL: shell restart ($mode, rc=$rc)" >&2; grep -E '^run |^present:|^options:|^shell' "$log" >&2; rm -f "$log"; return 1; fi
    rm -f "$log"
    case $mode in
        row) echo "OK: shell restart: the menu's Restart reloads the game in the same process, with the options changed in the menu" ;;
        b) echo "OK: shell restart: closing the screen with restart-only changes asks, RESTART reloads the game in the same process with them" ;;
        undo) echo "OK: shell restart: CANCEL in the box undoes the restart-only changes (launcher.json has the old values), no restart" ;;
    esac
}
check_shell_restart row
check_shell_restart b
check_shell_restart undo

# --- RecompLauncher pad hint (RL1): `auto` starts from RECOMPLAUNCHER_PAD before a controller is seen; a named
# style wins over it; no hint = the PlayStation default. The first "buttons: style" line of a short run tells.
check_pad_hint() {   # hint option expected-style(1 playstation, 2 xbox)
    log=$(mktemp)
    RECOMPLAUNCHER_PAD=$1 EMOTIONALSENSE_BUTTONS=$2 EMOTIONALSENSE_CONFIRM=circle SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp" --frames 20 --renderer null >/dev/null 2>"$log" || true
    got=$(grep -m1 '^buttons: style [0-9]*,' "$log" | sed 's/buttons: style \([0-9]*\),.*/\1/')
    rm -f "$log"
    [ "$got" = "$3" ] || { echo "FAIL: RECOMPLAUNCHER_PAD='$1' buttons=$2 gave style '$got', expected $3" >&2; return 1; }
    echo "OK: RECOMPLAUNCHER_PAD='$1' with buttons=$2 starts as style $3"
}
check_pad_hint xbox auto 2
check_pad_hint playstation auto 1
check_pad_hint "" auto 1
check_pad_hint xbox playstation 1
check_pad_hint bogus auto 1

# --- Respect scoring (SC), display only. Both routes play a whole song (about two
# minutes each on the null renderer) with the life held, then stay on the result
# screen. The host logs "score: result ... respect=N (weights W / C notes ...)".
#   score_max, respect:   every judgment MAX -> exactly 1000000 on the result screen, and
#                         es_scores.json holds it
#   score_max, original:  the game's own score is shown (no "shows Respect" line) and
#                         the Respect record is still written
#   score_low, respect:   N == round(1000000 * W / (100 * C)) in exact integers
check_score() {   # name route mode expectation(max|formula|original) pokes
    log=$(mktemp); sdata=$(mktemp -d)
    mkdata "$sdata" || return 1
    EMOTIONALSENSE_SCORE=$3 EMOTIONALSENSE_POKE="$5" \
    EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/$2.script" EMOTIONALSENSE_POLL=scene \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$sdata" --frames 8300 --renderer null >/dev/null 2>"$log" || true
    ok=1
    line=$(grep 'score: result style=' "$log" | tail -1)
    [ -n "$line" ] || ok=0
    n=$(printf '%s' "$line" | sed -n 's/.*respect=\([0-9]*\) .*/\1/p')
    w=$(printf '%s' "$line" | sed -n 's/.*weights \([0-9]*\) \/ .*/\1/p')
    c=$(printf '%s' "$line" | sed -n 's/.*\/ \([0-9]*\) notes.*/\1/p')
    shown=$(grep -c 'score: result shows Respect' "$log" || true)
    [ -f "$(edir "$sdata")/es_scores.json" ] && grep -q ": $n" "$(edir "$sdata")/es_scores.json" || ok=0
    case $4 in
        max)      [ "$n" = 1000000 ] && [ "$shown" = 1 ] || ok=0 ;;
        formula)  [ -n "$w" ] && [ "$c" -gt 0 ] && [ "$n" = $(( (w * 10000 + c / 2) / c )) ] && [ "$shown" = 1 ] || ok=0 ;;
        original) [ "$shown" = 0 ] || ok=0 ;;
    esac
    if [ "$ok" != 1 ]; then echo "FAIL: score $1 ($line)" >&2; rm -rf "$log" "$sdata"; return 1; fi
    rm -rf "$log" "$sdata"
    echo "OK: score $1: Respect $n from $w / $c"
}
life="${J}+0x7FC:0x42C80000"
check_score "max respect" score_max respect max "$life,${J}+0x560*+0x10:0x7f:1"
check_score "max original" score_max original original "$life,${J}+0x560*+0x10:0x7f:1"
check_score "low formula" score_low respect formula "$life"

# --- Respect speed (SP, round 35). A fresh copy of the save per run (the list remembers the last song).
fresh_data() {   # prints a new data dir (disc/module linked, ms copied), the caller removes it
    d=$(mktemp -d)
    mkdata "$d" || return 1
    echo "$d"
}
# Buttons: 18 L, 20 R, 40 R and 3 R from the start speed S (read from the log: the save in use may hold any speed): L stops at 1.0,
# R at 7.0, and the refused presses are not steps. Wanted: min(18, S-1.0) down steps, then min(63, 7.0-low) up steps.
check_speed_keys() {
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_SPEED=respect EMOTIONALSENSE_POKE="${J}+0x7FC:0x42C80000" \
    EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/speed_keys.script" EMOTIONALSENSE_POLL=scene \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$sdata" --frames 3400 --renderer null >/dev/null 2>"$log" || true
    s=$(sed -n 's/.*song start, \([0-9]*\)\.\([0-9]\) .*/\1\2/p' "$log" | head -1); ok=1; [ -n "$s" ] || { s=25; ok=0; }
    nd=$(( s - 10 )); [ "$nd" -gt 18 ] && nd=18
    low=$(( s - nd )); nu=$(( 70 - low )); [ "$nu" -gt 63 ] && nu=63
    [ "$(grep -c 'speed: down ->' "$log")" = "$nd" ] || ok=0
    [ "$(grep -c 'speed: up ->' "$log")" = "$nu" ] || ok=0
    [ "$nd" -lt 1 ] || grep 'speed: down ->' "$log" | tail -1 | grep -q "down -> $(( (low) / 10 )).$(( low % 10 )) " || ok=0
    t20=$(( low + 20 )); [ "$nu" -lt 20 ] || grep 'speed: up ->' "$log" | sed -n 20p | grep -q "up -> $(( t20 / 10 )).$(( t20 % 10 )) " || ok=0
    top=$(( low + nu )); grep 'speed: up ->' "$log" | tail -1 | grep -q "up -> $(( top / 10 )).$(( top % 10 )) " || ok=0
    if grep -q 'down -> 0\.\|up -> 7\.[1-9]' "$log"; then ok=0; fi
    if [ "$ok" != 1 ]; then echo "FAIL: speed buttons (start $s: wanted $nd down, $nu up)" >&2; grep 'speed:' "$log" | head -5 >&2; rm -rf "$log" "$sdata"; return 1; fi
    rm -rf "$log" "$sdata"
    echo "OK: speed buttons from $(( s / 10 )).$(( s % 10 )): $nd L steps (floor 1.0), $nu R steps (ceiling 7.0), the rest refused"
}
check_speed_keys

# --- V4b / V4c (round 36b). The start value is read from the log ("speed: respect, start S"), not assumed: the save in use may hold any speed.
# The last start value before the first step: the list may reload a style's saved speed after the start line.
tenths_of() { sed -n -e '/speed: \(effector\|up\|down\|list\) /q' -e 's/.*start,\{0,1\} \([0-9]*\)\.\([0-9]\).*/\1\2/p' \
    -e "s/.*the list set the game's index [0-9]*, speed \([0-9]*\)\.\([0-9]\) .*/\1\2/p" "$1" | tail -1; }
fmt_t() { echo "$(( $1 / 10 )).$(( $1 % 10 ))"; }
# The EFFECTOR menu (the list's triangle): its SPEED slot steps by 0.1 in Respect (2 up, 2 down), the game's 0.5 stays in Original.
check_effector() {
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_SPEED=respect EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/effector_speed.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$sdata" --frames 2700 --renderer null >/dev/null 2>"$log" || true
    s=$(tenths_of "$log"); ok=1
    [ -n "$s" ] || ok=0
    want="up -> $(fmt_t $((s + 1))) up -> $(fmt_t $((s + 2))) down -> $(fmt_t $((s + 1))) down -> $(fmt_t "$s")"
    got=$(grep -o 'effector [a-z]* -> [0-9.]*' "$log" | sed 's/effector //' | tr '\n' ' ' | sed 's/ $//')
    [ "$got" = "$(echo $want)" ] || ok=0
    sed -n '/speed: effector/,$p' "$log" | grep -q "the list set the game's index" && ok=0
    rm -f "$log"
    EMOTIONALSENSE_SPEED=original EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/effector_speed.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$sdata" --frames 2700 --renderer null >/dev/null 2>"$log" || true
    grep -q 'speed: effector' "$log" && ok=0
    rm -rf "$log" "$sdata"
    [ "$ok" = 1 ] || { echo "FAIL: effector speed (wanted: $want; got: $got)" >&2; return 1; }
    echo "OK: effector: up, up, down, down = $want (start $(fmt_t "$s")); Original untouched"
}
check_effector
# R and L (and LT / RT) during the song, in each of the five styles: the first five presses (R L R R L) give S+1 S S+1 S+2 S+1.
# LT / RT: 4T and 6T are L / R (two more steps); with triggers_2t=stick they are the analog stick in 3.2T and 4.2T (no step).
# 6.2T too: exactly 5 (LT/RT are the stick, never a step; 14 runs measured in round 36c, none with a sixth).
rt() { if [ -f "$root/scripts/$1_$ed.script" ]; then echo "$root/scripts/$1_$ed.script"; else echo "$root/scripts/$1.script"; fi; }   # the edition's variant of a route, if it has one
check_speed_play() {   # style
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_SPEED=respect EMOTIONALSENSE_POKE="${J}+0x7FC:0x42C80000" EMOTIONALSENSE_CONFIRM=circle \
    EMOTIONALSENSE_SCRIPT="@$(rt speed_play_$1)" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$sdata" --frames 3300 --renderer null >/dev/null 2>"$log" || true
    s=$(tenths_of "$log"); ok=1; [ -n "$s" ] || ok=0
    want="up -> $(fmt_t $((s + 1))) down -> $(fmt_t "$s") up -> $(fmt_t $((s + 1))) up -> $(fmt_t $((s + 2))) down -> $(fmt_t $((s + 1)))"
    got=$(grep -o 'speed: \(up\|down\) -> [0-9.]*' "$log" | sed 's/speed: //' | head -5 | tr '\n' ' ' | sed 's/ $//')
    [ "$got" = "$(echo $want)" ] || ok=0
    n=$(grep -c 'speed: \(up\|down\) ->' "$log" || true)
    case $1 in 4t|6t) [ "$n" = 7 ] || ok=0 ;; 32t|42t) [ "$n" = 5 ] || ok=0 ;; *) [ "$n" = 5 ] || ok=0 ;; esac
    last=$(grep -o 'speed: \(up\|down\) -> [0-9]*\.[0-9]' "$log" | tail -1 | sed 's/.*-> //; s/\.//')
    saved=$(sed -n 's/.*"tenths": \([0-9]*\).*/\1/p' "$(edir "$sdata")/es_speed.json" 2>/dev/null | head -1)
    [ -n "$saved" ] && [ "$saved" = "$last" ] || ok=0    # the value of the last step is the shared one (list, pause, effector, next song)
    rm -rf "$log" "$sdata"
    [ "$ok" = 1 ] || { echo "FAIL: speed in play, $1 (wanted: $want; got: $got; $n steps, saved ${saved:-none} / last ${last:-none})" >&2; return 1; }
    echo "OK: R/L in play, $1: $want, $n steps in all, saved $(fmt_t "$saved")"
}
for m in 4t 6t 32t 42t 62t; do check_speed_play $m; done

# Scroll speed in the captured picture: the same Auto Velocity number gives the same speed on a 114 and a 196
# BPM song; Original gives the PSP proportion (the tempo ratio). Needs the Vulkan renderer and python3 with PIL;
# skipped (and said so) when either is missing.
#
# Q1 (round 37): the measure no longer depends on the user's save. A save is *built here*: a data folder with an
# empty ms/ makes the game ask for a player name, scripts/dump/profile.script (the texture-dump bootstrap) answers it and the game writes a
# brand-new SD.BIN (always the same bytes: default skin, speed 2.5 after the poke below, song list on its first
# song, nothing played). Every measure runs on a copy of that, with the Respect speed set by es_speed.json
# (2.5) and the Original speed byte poked to 2.5 (index 5). Rebuilt on every run, never stored in the repository.
make_speed_base() {   # builds $tmp/speedbase/ms once
    [ -d "$(edir "$tmp/speedbase")/ms" ] && return 0
    mkdata "$tmp/speedbase" && rm -rf "$(edir "$tmp/speedbase")/ms" && mkdir -p "$(edir "$tmp/speedbase")/ms"
    EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/dump/profile.script" \
    EMOTIONALSENSE_CLOCK=virtual EMOTIONALSENSE_UNCAP=1 SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$tmp/speedbase" --frames 2700 --renderer null >/dev/null 2>&1 || true
    ls "$(edir "$tmp/speedbase")"/ms/PSP/SAVEDATA/*/SD.BIN >/dev/null 2>&1 || { echo "FAIL: the profile route did not create a save (scripts/dump/profile.script)" >&2; return 1; }
}
speed_data() {   # prints a new data dir: disc/module linked, the fresh save copied, Respect speed 2.5
    d=$(mktemp -d)
    mkdata "$d" || return 1
    rm -rf "$(edir "$d")/ms"; cp -a "$(edir "$tmp/speedbase")/ms" "$(edir "$d")/ms"
    printf '{\n "version": 1,\n "tenths": 25\n}\n' > "$(edir "$d")/es_speed.json"
    echo "$d"
}
measure_song() {   # script mode -> prints "px_per_vblank tempo"
    sdata=$(speed_data); log=$(mktemp); shots=$(mktemp -d)
    pokes="${J}+0x7FC:0x42C80000"
    [ "$2" = original ] && pokes="$pokes,$(da 0x130E62):5:1"    # the game's own speed index: 2.5
    export EMOTIONALSENSE_SPEED=$2 EMOTIONALSENSE_POKE="$pokes" EMOTIONALSENSE_CONFIRM=circle \
           EMOTIONALSENSE_CLOCK=virtual EMOTIONALSENSE_UNCAP=1 SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy
    EMOTIONALSENSE_SCRIPT="@$root/scripts/$1.script" EMOTIONALSENSE_POLL=scene \
        "$game" --data "$sdata" --frames 3300 --renderer vulkan >/dev/null 2>"$log" || true
    s3=$(grep '0x0805E874 = 0x00000003' "$log" | head -1 | sed 's/poll\[\([0-9]*\)\].*/\1/')
    tempo=$(grep -o 'chart tempo [0-9.]*' "$log" | head -1 | sed 's/chart tempo //')
    a=$((s3 + 500)); b=$((a + 1000))
    list=$(python3 -c "print(','.join(str(x) for x in range($a, $b + 1, 2)))")
    EMOTIONALSENSE_SCRIPT="@$root/scripts/$1.script" EMOTIONALSENSE_SHOT="$list" EMOTIONALSENSE_SHOT_DIR="$shots" \
        "$game" --data "$sdata" --frames $((b + 5)) --renderer vulkan --internal-scale 2 >/dev/null 2>"$log" || true
    px=$(python3 -I "$root/scripts/measure_speed.py" "$shots" $a $b 2 | sed -n 's/^px_per_vblank \([0-9.]*\).*/\1/p')
    unset EMOTIONALSENSE_SPEED EMOTIONALSENSE_POKE EMOTIONALSENSE_CLOCK EMOTIONALSENSE_UNCAP
    rm -rf "$sdata" "$log" "$shots"
    echo "$px ${tempo:-0}"
}
if python3 -c "import PIL" 2>/dev/null && [ "${ES_CHECK_NO_VULKAN:-0}" != 1 ]; then
    make_speed_base
    # One measure is good to about +-0.6 % (sigma, 11 runs of this script in round 37: the run-to-run spread of the
    # game itself, which a longer window does not average away), so a 1 % limit on a ratio of two of them misses
    # about one run in ten. A miss is measured once more; the check fails only when both attempts are out.
    speed_ok=0
    for attempt in 1 2; do
        set -- $(measure_song speed_a respect); ra=$1; ta=$2
        set -- $(measure_song speed_b respect); rb=$1; tb=$2
        set -- $(measure_song speed_a original); oa=$1
        set -- $(measure_song speed_b original); ob=$1
        if python3 - "$ra" "$rb" "$oa" "$ob" "$ta" "$tb" <<'PY'
import sys
ra, rb, oa, ob, ta, tb = (float(x or 0) for x in sys.argv[1:7])
if min(ra, rb, oa, ob, ta, tb) <= 0:
    sys.exit("measurement failed: %s" % sys.argv[1:])
r = rb / ra; o = ob / oa; want = tb / ta
print("   respect: %.4f vs %.4f px/vblank (B/A %.4f, tempo %g / %g); original: %.4f vs %.4f (B/A %.3f, tempo ratio %.3f)"
      % (ra, rb, r, ta, tb, oa, ob, o, want))
sys.exit(0 if abs(r - 1) <= 0.01 and abs(o / want - 1) <= 0.01 else 1)
PY
        then speed_ok=1; break
        else echo "   (attempt $attempt out of +-1 %)"; fi
    done
    if [ "$speed_ok" = 1 ]; then echo "OK: speed: Respect keeps the scroll speed across songs (+-1 %), Original keeps the PSP's tempo proportion (+-1 %)"
    else echo "FAIL: speed in px/s" >&2; exit 1; fi
else
    echo "SKIP: speed in px/s (needs python3 with PIL and a Vulkan renderer)"
fi

# --- MISSION is always Original (R). Every option is Respect; the mission route hammers the lanes with the life
# held and the MAX window wide, and the game's auto-fever flag forced to 0 (as check_fever does): in FreeStyle the
# host's Respect starts the Fever by itself (check_fever above), in the mission it must wait for CROSS; no speed
# song start is logged (the game's index stands); no Respect record is written.
check_mission() {
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_FEVER=respect EMOTIONALSENSE_SCORE=respect EMOTIONALSENSE_SPEED=respect \
    EMOTIONALSENSE_POKE="$fever_pokes" EMOTIONALSENSE_POLL="${J}+0x564*+0x13A:b,${J}+0x564*+0x13B:b,$(da 0x130E5C):b" \
    EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/mission_fever.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$sdata" --frames 5000 --renderer null >/dev/null 2>"$log" || true
    ok=1
    grep -q "$(dp 0x130E5C) = 0x00000002" "$log" || ok=0                       # the play mode byte says MISSION
    full=$(grep '= 0x00000001' "$log" | grep -v "$(dp 0x130E5C)" | head -1 | sed 's/poll\[\([0-9]*\)\].*/\1/')
    run=$(grep '= 0x00000001' "$log" | grep -v "$(dp 0x130E5C)" | sed -n 2p | sed 's/poll\[\([0-9]*\)\].*/\1/')
    [ -n "$full" ] && [ -n "$run" ] && [ $((run - full)) -ge 10 ] || ok=0 # gauge full, the Fever waited for CROSS
    ! grep -q 'speed: song start' "$log" || ok=0
    [ ! -f "$(edir "$sdata")/es_scores.json" ] || ok=0
    if [ "$ok" != 1 ]; then echo "FAIL: mission is Original (full=$full run=$run)" >&2; grep -E 'poll\[|speed:|score:' "$log" | head -12 >&2; rm -rf "$log" "$sdata"; return 1; fi
    rm -rf "$log" "$sdata"
    echo "OK: mission with Respect options: Fever waited for CROSS (gauge full at vblank $full, started $run), game's speed, no record"
}
check_mission

# --- 2T triggers (T, round 36). The style byte (options struct 0x130E58 +5: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T) holds in the song; 4.2T
# gets LT/RT (and E/R) hammered with no lane button, and the judge's weight sum (judge+0x814) tells whether the side notes were hit:
# triggers_2t=stick must beat lr by far (lr: LT/RT are L/R, the speed buttons). In 4T a trigger is L/R whatever the option says.
check_style_byte() {
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_POLL="scene,$(da 0x130E5D):b" EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/mode_62t.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$sdata" --frames 2000 --renderer null >/dev/null 2>"$log" || true
    ok=1; grep -q "$(dp 0x130E5D) = 0x00000004" "$log" || ok=0
    s3=$(grep '0x0805E874 = 0x00000003' "$log" | head -1 | sed 's/poll\[\([0-9]*\)\].*/\1/')
    sb=$(grep "$(dp 0x130E5D) = 0x00000004" "$log" | head -1 | sed 's/poll\[\([0-9]*\)\].*/\1/')
    [ -n "$s3" ] && [ -n "$sb" ] && [ "$sb" -le "$s3" ] || ok=0
    rm -rf "$log" "$sdata"
    if [ "$ok" != 1 ]; then echo "FAIL: style byte 0x130E5D in 6.2T" >&2; return 1; fi
    echo "OK: style byte 0x130E5D = 4 (6.2T) before the song starts"
}
check_style_byte
weight_of() {   # script option [pokes-extra]: prints the judge's weight sum at the end of the run
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_TRIGGERS_2T=$2 EMOTIONALSENSE_POKE="${J}+0x7FC:0x42C80000,${J}+0x560*+0x10:0x7f:1" \
    EMOTIONALSENSE_POLL="${J}+0x814" EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/$1.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$sdata" --frames 3300 --renderer null >/dev/null 2>"$log" || true
    v=$(grep 'poll\[' "$log" | tail -1 | sed 's/.*= 0x\([0-9A-Fa-f]*\) .*/\1/')
    rm -rf "$log" "$sdata"
    echo $(( 0x${v:-0} ))
}
w_stick=$(weight_of triggers_2t stick); w_lr=$(weight_of triggers_2t lr); w_keys=$(weight_of triggers_2t_keys lr)
if [ "$w_stick" -gt $((w_lr + 60)) ] && [ "$w_keys" -gt $((w_lr + 60)) ]; then
    echo "OK: 4.2T side notes: LT/RT as the stick judged weight $w_stick, as L/R $w_lr; E/R keys $w_keys"
else echo "FAIL: 2T triggers (stick $w_stick, lr $w_lr, E/R $w_keys)" >&2; exit 1; fi
check_trigger_4t() {   # a trigger is L/R in 4T: the speed changes (15 steps from 2.5 down to 1.0, then refused)
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_TRIGGERS_2T=$1 EMOTIONALSENSE_POKE="${J}+0x7FC:0x42C80000" EMOTIONALSENSE_CONFIRM=circle \
    EMOTIONALSENSE_SCRIPT="@$root/scripts/triggers_4t.script" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
        "$game" --data "$sdata" --frames 2300 --renderer null >/dev/null 2>"$log" || true
    n=$(grep -c 'speed: down ->' "$log" || true)
    rm -rf "$log" "$sdata"
    [ "$n" -ge 10 ] || { echo "FAIL: LT in 4T with triggers_2t=$1 changed the speed $n times" >&2; return 1; }
    echo "OK: LT in 4T (triggers_2t=$1) is L: $n speed steps"
}
check_trigger_4t stick
check_trigger_4t lr

# --- V4: the song list steps in tenths and the song starts at the chosen value.
check_speed_list() {
    log=$(mktemp); sdata=$(fresh_data)
    EMOTIONALSENSE_SPEED=respect EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/speed_list.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$sdata" --frames 2000 --renderer null >/dev/null 2>"$log" || true
    s=$(tenths_of "$log"); ok=1; [ -n "$s" ] || { s=25; ok=0; }
    a=$(( s - 1 )); b=$(( s - 2 ))
    grep -q "speed: list down -> $(( a / 10 )).$(( a % 10 ))" "$log" || ok=0
    grep -q "speed: list down -> $(( b / 10 )).$(( b % 10 ))" "$log" || ok=0
    grep -q "speed: song start, $(( b / 10 )).$(( b % 10 )) ->" "$log" || ok=0
    rm -rf "$log" "$sdata"
    [ "$ok" = 1 ] || { echo "FAIL: song list speed in tenths (start $s)" >&2; return 1; }
    echo "OK: song list: L twice from $(( s / 10 )).$(( s % 10 )) = $(( b / 10 )).$(( b % 10 )), the song starts at it"
}
check_speed_list

# --- U1 (round 36c): the result screen's "new content" notices with everything unlocked. A throwaway profile (level 1, experience 300:
# the poke before the gameplay scene, "<") makes the song end in a level up to 2, which the game announces with: the box item (message
# 0xC here), "3.2T unlocked" (0x1D) and a special mission (0x12). With the unlock on the first two are not opened (the level up and the
# box reveal stay), the mission stays (not part of the unlock); with EMOTIONALSENSE_UNLOCK=0 (or SHOW_NOTICES=1) all three open as the
# game does, and the SD.BIN of a skipped and a shown run (same inputs, same copy of the save) is byte for byte the same.
check_unlock_notices() {
    prof=$(printf '0x%X' $(( ((300 << 11) | (1 << 4)) ^ 0xC34F931B )))
    d1=$(fresh_data); d2=$(fresh_data); d3=$(fresh_data); d4=$(fresh_data); l1=$(mktemp); l2=$(mktemp); l3=$(mktemp); l4=$(mktemp)
    run_notices() {   # datadir log env
        env $3 EMOTIONALSENSE_TRACE_MSG=1 EMOTIONALSENSE_POKE="<$(da 0x130EAC):$prof,${J}+0x7FC:0x42C80000,${J}+0x560*+0x10:0x7f:1" \
        EMOTIONALSENSE_POLL=scene EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/unlock_notices.script" \
            SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$1" --frames 9800 --renderer null >/dev/null 2>"$2" || true
    }
    run_notices "$d1" "$l1" EMOTIONALSENSE_UNLOCK=1 &
    run_notices "$d2" "$l2" EMOTIONALSENSE_SHOW_NOTICES=1 &
    run_notices "$d3" "$l3" EMOTIONALSENSE_UNLOCK=0 &
    run_notices "$d4" "$l4" EMOTIONALSENSE_UNLOCK_ITEMS=0 &
    wait
    ok=1
    for id in 0xC 0x1D; do
        ! grep -q "msg: .* id=$id .* shown" "$l1" || ok=0                      # unlock on: not opened
        grep -q "msg: .* id=$id .* shown" "$l2" || ok=0                      # SHOW_NOTICES: opened
        grep -q "msg: .* id=$id .* shown" "$l3" || ok=0                      # unlock off: opened as before
    done
    grep -q "msg: .* level up dialog skipped" "$l1" || ok=0                  # everything unlocked: no level up dialog
    for l in "$l2" "$l3" "$l4"; do ! grep -q "level up dialog skipped" "$l" || ok=0; done
    grep -q "msg: .* id=0xC .* shown" "$l4" || ok=0                          # items still locked: the dialog gives one
    grep -q "msg: .* id=0x12 .* shown" "$l1" || ok=0                         # the special mission is not unlocked by us
    grep -q 'poll\[[0-9]*\]: 0x0805E874 = 0x0000000A' "$l1" || ok=0         # the result screen goes through
    grep 'poll\[' "$l1" | grep -A1 '0x0805E874 = 0x0000000A' | grep -q '0x0805E874 = 0x00000002' || ok=0   # and back to the list
    sd1=$(md5sum "$(edir "$d1")"/ms/PSP/SAVEDATA/*/SD.BIN | cut -d' ' -f1); sd2=$(md5sum "$(edir "$d2")"/ms/PSP/SAVEDATA/*/SD.BIN | cut -d' ' -f1)
    [ "$sd1" = "$sd2" ] || ok=0
    if [ "$ok" != 1 ]; then echo "FAIL: unlock notices (SD.BIN $sd1 / $sd2)" >&2; grep -H 'msg:' "$l1" "$l2" "$l3" "$l4" >&2; rm -rf "$d1" "$d2" "$d3" "$d4" "$l1" "$l2" "$l3" "$l4"; return 1; fi
    rm -rf "$d1" "$d2" "$d3" "$d4" "$l1" "$l2" "$l3" "$l4"
    echo "OK: unlock notices: no level up dialog with everything unlocked, shown with the unlock or the item unlock off; special mission kept; SD.BIN identical"
}
check_unlock_notices

# --- U1b (round 36d): "You have acquired a new HD / SS pattern" on the FIRST play of a chart (the play mark of (song, style, diff 1) is 0).
# The route plays song 18 (4T); the song has no such chart, so the test gives it one (poke of the chart-level byte 0x138E38 + 61 * song + 40
# + 3 * style + 1, memory only) and clears its play mark (poke "<": before the gameplay scene only; record 0x130EC8 + 150 * song + 10 *
# diff, the halfword XOR 0xB07F). Message 0x16 opens from 0x430DC: skipped with the unlock on, shown with UNLOCK=0 and with
# SHOW_NOTICES=1, and the SD.BIN of the skipped and the shown run is the same.
# The special mission's notice (0x12) needs no skip: the game only raises it for a mission THIS song unlocked (0x5C190 skips every
# mission whose bit in the word 0x134A30, XOR the key 0x9D321C55, is set), so with all 30 missions unlocked there is no window at all.
check_first_play_notice() {
    d1=$(fresh_data); d2=$(fresh_data); d3=$(fresh_data); d4=$(fresh_data); l1=$(mktemp); l2=$(mktemp); l3=$(mktemp); l4=$(mktemp)
    allm=$(printf '0x%X' $(( 0x3FFFFFFF ^ 0x9D321C55 )))
    run_first() {   # datadir log extra-poke env
        env $4 EMOTIONALSENSE_TRACE_MSG=1 EMOTIONALSENSE_POKE="$(da 0x1392AB):3:1,<$(da 0x13195E):0xB07F:2,$3${J}+0x7FC:0x42C80000,${J}+0x560*+0x10:0x7f:1" \
        EMOTIONALSENSE_POLL=scene EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_SCRIPT="@$root/scripts/unlock_notices.script" \
            SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$1" --frames 9800 --renderer null >/dev/null 2>"$2" || true
    }
    run_first "$d1" "$l1" "" EMOTIONALSENSE_UNLOCK=1 &
    run_first "$d2" "$l2" "" EMOTIONALSENSE_SHOW_NOTICES=1 &
    run_first "$d3" "$l3" "" EMOTIONALSENSE_UNLOCK=0 &
    run_first "$d4" "$l4" "<$(da 0x134A30):$allm," EMOTIONALSENSE_UNLOCK=1 &
    wait
    ok=1
    grep -q "msg: .* id=0x16 .* skipped" "$l1" || ok=0
    grep -q "msg: .* id=0x16 .* shown" "$l2" || ok=0
    grep -q "msg: .* id=0x16 .* shown" "$l3" || ok=0
    grep -q "msg: .* id=0x12 .* shown" "$l1" || ok=0               # a locked mission unlocked by this song: the notice stays
    ! grep -q "msg: .* id=0x12 " "$l4" || ok=0                     # every mission already unlocked: the game raises no notice
    grep 'poll\[' "$l1" | grep -A1 '0x0805E874 = 0x0000000A' | grep -q '0x0805E874 = 0x00000002' || ok=0
    sd1=$(md5sum "$(edir "$d1")"/ms/PSP/SAVEDATA/*/SD.BIN | cut -d' ' -f1); sd2=$(md5sum "$(edir "$d2")"/ms/PSP/SAVEDATA/*/SD.BIN | cut -d' ' -f1)
    [ "$sd1" = "$sd2" ] || ok=0
    if [ "$ok" != 1 ]; then echo "FAIL: first-play pattern notice (SD.BIN $sd1 / $sd2)" >&2; grep -h 'msg:' "$l1" "$l2" "$l3" "$l4" >&2; rm -rf "$d1" "$d2" "$d3" "$d4" "$l1" "$l2" "$l3" "$l4"; return 1; fi
    rm -rf "$d1" "$d2" "$d3" "$d4" "$l1" "$l2" "$l3" "$l4"
    echo "OK: first-play pattern notice skipped with the unlock on, shown with it off; locked mission notice kept, none with all missions unlocked; SD.BIN identical"
}
check_first_play_notice

# --- the calibration (docs/calibration.md). With no save it opens over the name screen, a stage can be left and dropped, and no
# save is made; "Reset to zero" writes launcher.json only when saved.
check_calib() {
    d=$(fresh_data); log=$(mktemp); e=$(edir "$d"); rm -rf "$e/ms"
    EMOTIONALSENSE_CALIBRATE=1 EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_CLOCK=virtual EMOTIONALSENSE_SCRIPT="@$root/scripts/calib_nosave.script" \
        SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$d" --frames 2500 --renderer null >/dev/null 2>"$log" || true
    if grep -q 'calib: opened on scene 0' "$log" && grep -q 'calib: stage 0' "$log" && grep -q 'calib: cancelled' "$log" &&
       grep -q 'calib: closed' "$log" && ! grep -q 'calib: stage 0 done' "$log" && [ -z "$(find "$e" -name SD.BIN)" ]; then
        echo "OK: calibration with no save: opens on the name screen, stage dropped, discarded, no save made"
    else echo "FAIL: calibration with no save" >&2; grep 'calib:' "$log" >&2; rm -rf "$d" "$log"; return 1; fi
    rm -rf "$d"
    d=$(fresh_data)
    printf '{\n "audio_offset": 50,\n "video_offset": -20\n}\n' > "$d/launcher.json"
    EMOTIONALSENSE_CALIBRATE=1 EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_CLOCK=virtual EMOTIONALSENSE_SCRIPT="@$root/scripts/calib_zero.script" \
        EMOTIONALSENSE_POLL=scene SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy "$game" --data "$d" --frames 1600 --renderer null >/dev/null 2>"$log" || true
    if grep -q 'calib: saved audio_offset=11 video_offset=-6' "$log" && grep -q '"audio_offset": 11' "$d/launcher.json"; then
        echo "OK: calibration zero, back to the menu, fine adjustment, saved"
    else echo "FAIL: calibration fine adjustment" >&2; grep 'calib:' "$log" >&2; cat "$d/launcher.json" >&2; rm -rf "$d" "$log"; return 1; fi
    rm -rf "$d" "$log"
}
check_calib

# --- B: button style. The PLAY MODE SELECT footer (No / Yes) is repainted: Xbox letters are green (A) and red (B); the PlayStation
# footer has no such colours. Needs PIL and Vulkan (skipped otherwise).
# The glyph rules are the edition's (game/editions/<key>_glyphs.inc, round 48b), so the check runs in every supported edition.
if python3 -c "import PIL" 2>/dev/null && [ "${ES_CHECK_NO_VULKAN:-0}" != 1 ]; then
    footer_colors() {   # style -> "green red" pixel counts of the footer, 480x272 capture at vblank 1000 of the modes route
        sdata=$(fresh_data); shots=$(mktemp -d)
        EMOTIONALSENSE_BUTTONS=$1 EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_CLOCK=virtual EMOTIONALSENSE_SHOT=1000 EMOTIONALSENSE_SHOT_DIR="$shots" \
        EMOTIONALSENSE_SCRIPT="@$root/scripts/dump/modes.script" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
            "$game" --data "$sdata" --frames 1010 --renderer vulkan --internal-scale 1 >/dev/null 2>&1 || true
        python3 -I - "$shots/frame_1000.ppm" <<'PY'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB").crop((170, 245, 330, 272))
g = r = 0
px = im.load()
for y in range(im.height):
    for x in range(im.width):
        R, G, B = px[x, y]
        if G > 140 and R < 120 and B < 100: g += 1
        if R > 190 and G < 90 and B < 90: r += 1
print(g, r)
PY
        rm -rf "$sdata" "$shots"
    }
    set -- $(footer_colors playstation); psg=$1; psr=$2
    set -- $(footer_colors xbox); xg=${1:-0}; xr=${2:-0}
    if [ "${xg:-0}" -ge 8 ] && [ "${xr:-0}" -ge 8 ] && [ "${psg:-0}" -lt 3 ] && [ "${psr:-0}" -lt 3 ]; then
        echo "OK: button style: Xbox footer has green $xg / red $xr pixels (A, B), PlayStation $psg / $psr"
    else echo "FAIL: button style footer (xbox $xg/$xr, playstation $psg/$psr)" >&2; exit 1; fi
    # Round 41f: the song list's centre panel is a dark translucent fill taken from the middle of the OK disc; with Xbox letters it
    # came out red (B) or green (A). Sample the panel's right part (x 312, y 100..110), beside the cover, at vblank 1850 of the FreeStyle 4T route.
    panel_dark() {   # style confirm script -> "max channel" of the panel pixels
        sdata=$(fresh_data); shots=$(mktemp -d)
        EMOTIONALSENSE_BUTTONS=$1 EMOTIONALSENSE_CONFIRM=$2 EMOTIONALSENSE_CLOCK=virtual EMOTIONALSENSE_SHOT=1850 EMOTIONALSENSE_SHOT_DIR="$shots" \
        EMOTIONALSENSE_SCRIPT="@$root/scripts/$3" SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
            "$game" --data "$sdata" --frames 1860 --renderer vulkan --internal-scale 1 >/dev/null 2>&1 || true
        python3 -I - "$shots/frame_1850.ppm" <<'PY'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
print(max(max(im.getpixel((312, y))) for y in range(100, 111)))
PY
        rm -rf "$sdata" "$shots"
    }
    px=$(panel_dark xbox circle freestyle_4t.script); pp=$(panel_dark playstation cross freestyle_4t_cross.script)
    if [ "${px:-999}" -lt 120 ] && [ "${pp:-999}" -lt 120 ]; then
        echo "OK: song list panel stays dark with the button symbols (xbox $px, playstation + cross confirm $pp)"
    else echo "FAIL: song list panel is tinted by a button glyph (xbox ${px:-?}, playstation cross ${pp:-?}; want < 120)" >&2; exit 1; fi
else
    echo "SKIP: button style capture (needs python3 with PIL and a Vulkan renderer)"
fi
