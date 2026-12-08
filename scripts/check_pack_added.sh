#!/bin/sh
# Round 56: the game picks up files that appear in the texture pack while it runs.
# Usage: scripts/check_pack_added.sh <data dir with disc/ module/ ms/ linked or copied (NOT work/data)> <pack dir (a copy; written to)>
# Needs a Vulkan window (the pack lives in the Vulkan renderer). It takes the keys the pack answers in scenes 2 and 3 of
# gameplay_fast.script, moves their files out, starts the game, copies them back while the title is up and rewrites
# <pack>/.added: the log must say "tex pack: +N new files" and the same keys must be answered from the pack in scenes 2 and 3.
set -eu
data=$1; pack=$2
root=$(cd "$(dirname "$0")/.." && pwd)
game=${EMOTIONALSENSE_GAME:-$root/build/game/EmotionalSense-P3-game}
case $(cd "$data" && pwd -P) in */work/data) echo "refusing to run on work/data" >&2; exit 1 ;; esac
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT INT TERM
run() { EMOTIONALSENSE_CONFIRM=circle EMOTIONALSENSE_LOG=1 EMOTIONALSENSE_TEX_TRACE=1 EMOTIONALSENSE_TEX_PACK="$pack" \
    EMOTIONALSENSE_SCRIPT="@$root/scripts/gameplay_fast.script" SDL_AUDIODRIVER=dummy "$game" --data "$data" --frames 1400 --renderer vulkan > "$1" 2>&1; }
run "$work/base.log"
sed -n 's/^tex: pack hit key=\([0-9a-f]*\) scene=[23]$/\1/p' "$work/base.log" > "$work/keys"
n=$(wc -l < "$work/keys"); [ "$n" -gt 0 ] || { echo "FAIL: the baseline run answered nothing from the pack in scenes 2 and 3" >&2; exit 1; }
mkdir "$work/held"; for k in $(cat "$work/keys"); do mv "$pack/$k".* "$work/held/"; done
( until grep -q '^tex: scene=1' "$work/new.log" 2>/dev/null; do sleep 0.02; done; cp "$work"/held/* "$pack"/; echo x >> "$pack/.added" ) &
run "$work/new.log"; wait
ok=1
grep -q "^tex pack: +$n new files" "$work/new.log" || ok=0
for s in 2 3; do
    a=$(grep -c "^tex: pack hit .* scene=$s\$" "$work/base.log"); b=$(grep -c "^tex: pack hit .* scene=$s\$" "$work/new.log")
    [ "$a" = "$b" ] || ok=0
done
if [ "$ok" != 1 ]; then echo "FAIL: pack files added while the game ran ($n keys)" >&2; grep "tex pack" "$work/new.log" >&2; exit 1; fi
echo "OK: $n files copied into the pack while the game ran were picked up (+$n new files) and used in scenes 2 and 3"
