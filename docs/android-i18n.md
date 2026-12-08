# Android app languages (round 63)

The Android app follows the system language: English (default), Portuguese, Spanish, Japanese and Korean. Same rule as the game
(`GameActivity`): Portuguese of Portugal also uses the Brazilian texts (the folder is `values-pt`, not `values-pt-rBR`); any other language shows English.

- Texts: `android/app/src/main/res/values*/strings.xml`. Code with an Activity uses `Txt.s(R.string.x, args)`; so does code without one
  (`Txt.app` is set by `App`, the Application class). `Txt.dflt(...)` writes "X (default)" in the language; `Txt.n(R.plurals.x, n)` for counts.
- Reuse: where the option is the same as in the PC launcher, the phrase comes from `launcher/locales/<lang>.json`; texts that exist only on Android
  (touch control, preparing on the device, the PBOOT.PBP folder) are written in the same tone. The PC files are not edited from here.
- Test: `python3 -m unittest launcher.tests.test_android_strings` (same keys in every language; no visible literal left in a `.kt`).
  A literal that must stay (a technical name such as "Vulkan", a log line for developers) ends with `// i18n-ok`.
- Check on a device: change the system language (Settings > Languages), open the launcher and read `uiautomator dump`; restore the language afterwards.
- The progress labels and the log lines the app itself writes in the launcher follow the language; the tool output (compiler lines, exceptions) stays as it is.
