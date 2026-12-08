# The updates: Korea 1.02 (`kr102`) and USA 1.01 (`us101`)

Each update is an edition of its own, with the update's **code and data** (round 51). The earlier mix (the 1.00 code with the
update's `DATA.TPA` laid over the disc's, `game/update_overlay.c`, the `update` option, `<data>/update/`) is gone.

What an update is: a folder `PSP/GAME/<DISC_ID>/` with a `PBOOT.PBP` (the new executable, the encrypted `DATA.PSP` inside it) and a
`DATA.TPA` (the entries that replace some of the disc's). The Korean 1.02 replaces 6 entries and brings an executable 8 KB bigger
(178 new functions of the later JP/PSN generation); the US 1.01 replaces 5 entries (`docs/editions.md` sections 5 and 10).

Each update is valid for **one** disc only: KR 1.02 for the Korean disc (ULKS46236, `kr100`), US 1.01 for the US disc 1.00
(ULUS10538, `us100`, not the PSN 2.00). The disc stays where it is; the update keeps no copy of it.

## Use

    EmotionalSense-P3 --update <folder or PBOOT.PBP>     # the folder that holds PSP/GAME/<ID>/PBOOT.PBP and DATA.TPA
    EmotionalSense-P3 --edition kr102 --run              # or us101
    EmotionalSense-P3 --edition kr102 --remove-update    # removes the game, code and files of the update; saves and scores stay

`--update` reads the `PARAM.SFO` inside the `PBOOT.PBP` (`DISC_ID`, `DISC_VERSION`, `APP_VER`) to know which update it is and
refuses an unknown one, the update's own patcher `.exe` and a base edition that is not prepared yet ("prepare `kr100` first").
Then, like a disc: the `DATA.PSP` is decrypted by `pspdecrypt` (a separate process, with the project's patch
`packaging/pspdecrypt-pboot-seed.patch`), the sha256 of the module is checked (`es_edition.check_executable`, even with `--force`),
the code is recompiled and the game compiled into `<data>/editions/<key>/`.

The update's files go where a PSP keeps them: `<edition folder>/ms/PSP/GAME/<DISC_ID>/PBOOT.PBP` and `DATA.TPA`.
The first time, if the base edition has a save and the update has none, the save folder and `es_scores.json` are copied over
(a backup of the base's save is in `<base>/save-backups/` first; a save the update already has is never touched).
The old `<data>/update/` of the mix is not used and not deleted; the launcher says so once (`update_notice` in `launcher.json`).

In the PC window: the "Disc and save..." screen's "Prepare an update..." (or the setup screen's update row) takes the folder or the `PBOOT.PBP`,
prepares the edition, makes it the current one and copies the base's save once (`docs/editions.md` section 15).

The app opens the **edition played last** (`edition` in `launcher.json`, written when a game starts); if that edition is no longer
prepared, it falls back to KR 1.00, as before.

## How the game finds the update

The host reads the base edition's disc through `psp_io_set_disc_root` (`disc0:` is `<base folder>/disc`, and the LBAs of the
anti-copy check come from `<base folder>/disc_lba.txt`): `game/editions/kr102.h` and `us101.h` name the base in `ES_DISC_EDITION`.
No link and no copy of the disc: it works the same on Windows (no symlinks) and Android.

Nothing mixes the data. The update's executable opens `ms0:/PSP/GAME/<DISC_ID>/DATA.TPA` **by itself** (the string
`ms0:/PSP/GAME/%s/DATA.TPA` is in the module) and combines it with the disc's `DATA.TPA` the way the console does. Measured with
`PSPRECOMP_TRACE_IO=1` (round 51, section 14 of `docs/editions.md`): the module opens the disc's `DATA.TPA`, then the update's, reads
the update's 6 (KR) or 5 (US) entry table and the entries it replaces, **without a working directory or an `argv[0]` of the
`PBOOT.PBP`** (PPSSPP sets both; this code did not need them).

## Debugging

`PSPRECOMP_TRACE_IO=1` names every open and read. `EMOTIONALSENSE_UPDATE` and `EMOTIONALSENSE_UPDATE_MASK` no longer exist.
