# Program updates (`app update`, round 52)

The launcher tells you when a new version of **the program** is out and updates it with one click. This is not the game's
own updates (the Korean 1.02 and USA 1.01 `PBOOT.PBP`, see `update-1.02.md`); inside the code this feature is always
called `app_update`.

## What it does

- **Check:** once a day at most, in a thread, the launcher asks `api.github.com/repos/burnermanx/emotionalsense-p3/releases/latest`
  (only final releases: a `-rc` is never "latest" and is never offered), with a 5 s timeout. The answer is cached in
  `launcher.json` (`app_update_last`, `app_update_info`). A network error is only logged, never a dialog.
- **Notice:** the launcher opens (instead of the game, once per version) on an Update screen with the release notes for players
  and **Update to X** / **Later** / **Skip this version** (`app_update_skipped`). Later hides it until the next start; the play
  screen keeps a row "Update available" until the version is updated or skipped. The game's title screen is untouched.
- **Update:** you click. It downloads the package of your platform with progress (Back cancels), checks its sha256 against the
  release's `SHA256SUMS` (nothing is installed without it) and swaps the files. Any failure or cancel leaves the installed
  program as it was.
  - **AppImage:** `EmotionalSense-P3-<new>-linux-<arch>.AppImage` is written beside the old one (chmod +x) and started; the new
    one deletes the old at its first start.
  - **Windows `.zip`, Linux `.tar.gz`:** unpacked in a sibling folder, then file by file: an existing file is renamed to
    `<name>.old` (a running `.exe` or loaded DLL can be renamed), the new one moves in; any error undoes every step. Only files
    of the package are touched, **never `EmotionalSense-P3-data/`**. The `.old` files are listed in `.app_update_from` and deleted
    at the next start.
  - **Android:** the `-android-arm64.apk` goes to the app's cache, is checked, and installed by a `PackageInstaller` session over
    the installed app (the system asks you to confirm; the "install unknown apps" permission is asked for if missing). A build
    that did not come from the official release has another signature and cannot be updated over: the message says so and
    nothing is uninstalled.
  - **RecompLauncher:** only the notice; the frontend installs.
- After restarting, the game is rebuilt by the existing mechanism (the kit's `version_full` is part of `prepared.json`, so a
  new version recompiles once and logs `prepare.rebuild_notice`; on Android the module stamp does it).

## Options

| Where | Value |
|---|---|
| `launcher.json` `app_update_check` | `on` (default) or `off` |
| `--app-update-check on\|off` | same, for one run |
| `EMOTIONALSENSE_APP_UPDATE_CHECK` | same; wins over `launcher.json` |
| `--check-update` | prints the current and the available version (asks now) and exits 0 |
| Options > General | "Check for updates" (also on Android: "General and advanced"; and `recomplauncher.json`, which only turns the notice off) |
| `EMOTIONALSENSE_APP_UPDATE_URL` | **tests only**: another URL for the "latest release" JSON (the unit tests serve a fake release from `http.server`; GitHub is never touched by them) |

## Release side

`release.yml` writes `SHA256SUMS` (sha256 of every package of the release) in the publish job and runs `sha256sum -c` on it.
`release_guard.py` accepts that name. The packages keep their fixed names (`EmotionalSense-P3-<version>-<system>-<arch>.<ext>`).

## Android permission

The app now declares `INTERNET` (it had none): it is used only for this check and the download you ask for. Nothing derived from
the game is ever sent.
