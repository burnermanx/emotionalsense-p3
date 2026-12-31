package io.emotionalsense.p3

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

data class P3UiState(
    val screen: LauncherActivity.Screen,
    val edition: String,
    val availableEditions: List<String>,
    val snapshot: ModuleState.StatusSnapshot?,
    val kitStampShort: String,
    val setupBack: Boolean,
    val isoStatusText: String,
    val isoStatusOk: Boolean,
    val showPickUpdate: Boolean,
    val canPrepare: Boolean,
    val progressFrac: Float,
    val progressLabel: String,
    val lastLog: String,
    val logLines: List<String>,
    val logExpanded: Boolean,
    val busy: Boolean,
    val bannerText: String,
    val optionsTab: Int,
    // Video
    val renderer: String,
    val internalScale: String,
    val texFilter: String,
    val presentFilter: String,
    val aa: String,
    val texUpscale: String,
    val highFps: String,
    val highFpsEffects: String,
    val bgaSmooth: String,
    val videoUpscale: String,
    val subpixel: Boolean,
    val drawWarn: String,
    // Audio
    val audioDriver: String,
    val audioLatencyMs: Int,
    val audioOffsetMs: Int,
    val videoOffsetMs: Int,
    val audioOutput: String,
    val keysounds: String,
    // Textures
    val texPackAvail: Boolean,
    val texPackBuilt: Boolean,
    val texPackCount: Int,
    val texPackQueue: Int,
    val texPackConvert: Int,
    val texPackEstMin: Int,
    val texPackAuto: Boolean,
    // Controls
    val buttons: String,
    val confirm: String,
    val triggers2t: String,
    val touchMode: String,
    val touchLayout: String,
    val touchHaptics: String,
    // Rules
    val fever: String,
    val speed: String,
    val score: String,
    val unlock: Boolean,
    val unlockItems: Boolean,
    // General
    val appUpdateCheck: String,
    val autoLaunch: Boolean,
    val verbose: Boolean,
    val perf: Boolean,
    val minDelay: Boolean,
    // Dialogs
    val showTexInvite: Boolean,
    val showCalibInvite: Boolean,
    val appUpdateInfo: AppUpdate.Info?,
    val appUpdateDownloading: Boolean,
    val appUpdateProgress: Float,
    val showKeymapDialog: Boolean,
    val keymapEntries: List<Pair<String, String>>,
    val keymapCapture: Pair<String, String>?, // action -> label
    val keymapMessage: String,
    val switchingGame: Boolean,
)

@Composable
fun P3LauncherScreen(
    state: P3UiState,
    assets: P3Assets,
    onSelectEdition: (String) -> Unit,
    onPlay: () -> Unit,
    onInstall: () -> Unit,
    onPrepare: () -> Unit,
    onPickIso: () -> Unit,
    onPickUpdate: () -> Unit,
    onOpenOptions: () -> Unit,
    onOpenSetup: () -> Unit,
    onCancelJob: () -> Unit,
    onBack: () -> Unit,
    onSelectTab: (Int) -> Unit,
    onSetString: (String, String) -> Unit,
    onSetBool: (String, Boolean) -> Unit,
    onStepMs: (String, Int) -> Unit,
    onTexBuild: () -> Unit,
    onTexRemove: () -> Unit,
    onTouchPosition: () -> Unit,
    onOpenKeymap: () -> Unit,
    onKeymapPick: (String, String) -> Unit,
    onKeymapRestore: () -> Unit,
    onKeymapDismiss: () -> Unit,
    onKeymapCancelCapture: () -> Unit,
    onRestoreDefaults: () -> Unit,
    onCalibrate: () -> Unit,
    onExportPerf: () -> Unit,
    onImportSave: () -> Unit,
    onToggleLog: () -> Unit,
    onTexInviteAccept: () -> Unit,
    onTexInviteLater: () -> Unit,
    onCalibInviteAccept: () -> Unit,
    onCalibInviteLater: () -> Unit,
    onAppUpdateAccept: () -> Unit,
    onAppUpdateLater: () -> Unit,
    onAppUpdateSkip: () -> Unit,
    onAppUpdateCancel: () -> Unit,
) {
    if (state.switchingGame) {
        Box(modifier = Modifier.fillMaxSize().background(Color.Black))
        return
    }

    P3ComposeTheme {
        val bgImage = remember(assets) { assets.bgBitmap?.asImageBitmap() }
        val wordmarkFamily = remember(assets) {
            assets.wordmarkTypeface?.let { FontFamily(it) } ?: FontFamily.SansSerif
        }
        val navBottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()

        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(P3Colors.Bg),
        ) {
            if (bgImage != null) {
                Image(
                    bitmap = bgImage,
                    contentDescription = null,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            }
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(
                        Brush.verticalGradient(
                            colors = listOf(Color(0x90050709), Color(0xBD050709), Color(0xEC050709))
                        )
                    ),
            )
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(160.dp)
                    .background(
                        Brush.verticalGradient(
                            colors = listOf(P3Colors.Cyan.copy(alpha = 0.12f), Color.Transparent)
                        )
                    ),
            )

            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .windowInsetsPadding(WindowInsets.statusBars)
                    .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))
                    .padding(horizontal = 18.dp)
                    .padding(top = 10.dp),
            ) {
                // Header
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                text = "EMOTIONALSENSE-", // i18n-ok
                                color = P3Colors.TextPrimary,
                                fontFamily = wordmarkFamily,
                                fontWeight = FontWeight.Bold,
                                fontSize = 20.sp,
                                letterSpacing = 0.8.sp,
                                maxLines = 1,
                            )
                            Text(
                                text = "P3", // i18n-ok
                                color = P3Colors.Green,
                                fontFamily = wordmarkFamily,
                                fontWeight = FontWeight.Bold,
                                fontSize = 20.sp,
                                letterSpacing = 0.8.sp,
                                maxLines = 1,
                            )
                        }
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(
                            text = "v${BuildConfig.VERSION_NAME}", // i18n-ok
                            color = P3Colors.TextSecondary,
                            fontSize = 12.5.sp,
                            fontWeight = FontWeight.SemiBold,
                            letterSpacing = 0.5.sp,
                        )
                    }
                    Surface(
                        shape = RoundedCornerShape(14.dp),
                        color = P3Colors.SurfaceFrosted,
                        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
                    ) {
                        Text(
                            text = Edition.label(state.edition),
                            color = P3Colors.Cyan,
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Bold,
                            maxLines = 1,
                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                        )
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                AnimatedContent(
                    targetState = state.screen,
                    transitionSpec = { fadeIn(tween(180)) togetherWith fadeOut(tween(130)) },
                    modifier = Modifier.weight(1f),
                    label = "p3Screen",
                ) { active ->
                    when (active) {
                        LauncherActivity.Screen.PLAY -> PlayScreen(
                            state = state,
                            bottomInset = navBottom,
                            onSelectEdition = onSelectEdition,
                            onPlay = onPlay,
                            onInstall = onInstall,
                            onPrepare = onPrepare,
                            onOpenOptions = onOpenOptions,
                            onOpenSetup = onOpenSetup,
                        )
                        LauncherActivity.Screen.SETUP -> SetupScreen(
                            state = state,
                            bottomInset = navBottom,
                            onPickIso = onPickIso,
                            onPickUpdate = onPickUpdate,
                            onPrepare = onPrepare,
                            onBack = onBack,
                        )
                        LauncherActivity.Screen.LOADING -> LoadingScreen(
                            state = state,
                            bottomInset = navBottom,
                            onCancel = onCancelJob,
                        )
                        LauncherActivity.Screen.OPTIONS -> OptionsScreen(
                            state = state,
                            bottomInset = navBottom,
                            onBack = onBack,
                            onSelectTab = onSelectTab,
                            onSetString = onSetString,
                            onSetBool = onSetBool,
                            onStepMs = onStepMs,
                            onTexBuild = onTexBuild,
                            onTexRemove = onTexRemove,
                            onTouchPosition = onTouchPosition,
                            onOpenKeymap = onOpenKeymap,
                            onRestoreDefaults = onRestoreDefaults,
                            onCalibrate = onCalibrate,
                            onExportPerf = onExportPerf,
                            onImportSave = onImportSave,
                            onToggleLog = onToggleLog,
                        )
                    }
                }
            }

            // Texture pack invitation dialog
            if (state.showTexInvite) {
                AlertDialog(
                    onDismissRequest = onTexInviteLater,
                    containerColor = P3Colors.Surface,
                    titleContentColor = P3Colors.TextPrimary,
                    textContentColor = P3Colors.TextSecondary,
                    shape = RoundedCornerShape(20.dp),
                    title = { Text(Txt.s(R.string.invite_title), fontWeight = FontWeight.Bold) },
                    text = {
                        Text(
                            Txt.s(R.string.invite_body, state.texPackEstMin),
                            fontSize = 14.sp,
                            lineHeight = 20.sp,
                        )
                    },
                    confirmButton = {
                        Button(
                            onClick = onTexInviteAccept,
                            colors = ButtonDefaults.buttonColors(containerColor = P3Colors.Magenta, contentColor = Color.White),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text(Txt.s(R.string.invite_now), fontWeight = FontWeight.Bold)
                        }
                    },
                    dismissButton = {
                        TextButton(onClick = onTexInviteLater) {
                            Text(Txt.s(R.string.invite_later), color = P3Colors.TextSecondary)
                        }
                    },
                )
            }

            // Calibration invitation dialog (once, after a preparation)
            if (state.showCalibInvite) {
                AlertDialog(
                    onDismissRequest = onCalibInviteLater,
                    containerColor = P3Colors.Surface,
                    titleContentColor = P3Colors.TextPrimary,
                    textContentColor = P3Colors.TextSecondary,
                    shape = RoundedCornerShape(20.dp),
                    title = { Text(Txt.s(R.string.calib_invite_title), fontWeight = FontWeight.Bold) },
                    text = { Text(Txt.s(R.string.calib_invite_body), fontSize = 14.sp, lineHeight = 20.sp) },
                    confirmButton = {
                        Button(
                            onClick = onCalibInviteAccept,
                            colors = ButtonDefaults.buttonColors(containerColor = P3Colors.Magenta, contentColor = Color.White),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text(Txt.s(R.string.calib_invite_now), fontWeight = FontWeight.Bold)
                        }
                    },
                    dismissButton = {
                        TextButton(onClick = onCalibInviteLater) {
                            Text(Txt.s(R.string.invite_later), color = P3Colors.TextSecondary)
                        }
                    },
                )
            }

            // App update dialog
            state.appUpdateInfo?.let { info ->
                AlertDialog(
                    onDismissRequest = { if (!state.appUpdateDownloading) onAppUpdateLater() },
                    containerColor = P3Colors.Surface,
                    titleContentColor = P3Colors.TextPrimary,
                    textContentColor = P3Colors.TextSecondary,
                    shape = RoundedCornerShape(20.dp),
                    title = { Text(Txt.s(R.string.au_title, info.version, AppUpdate.current), fontWeight = FontWeight.Bold) },
                    text = {
                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            if (state.appUpdateDownloading) {
                                Text(Txt.s(R.string.au_downloading), color = P3Colors.TextPrimary)
                                LinearProgressIndicator(
                                    progress = { state.appUpdateProgress.coerceIn(0f, 1f) },
                                    color = P3Colors.Cyan,
                                    trackColor = P3Colors.SurfaceBorder,
                                    modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
                                )
                            } else if (info.notes.isNotBlank()) {
                                Text(
                                    info.notes,
                                    fontSize = 13.5.sp,
                                    lineHeight = 19.sp,
                                    modifier = Modifier.verticalScroll(rememberScrollState()),
                                )
                            }
                        }
                    },
                    confirmButton = {
                        if (!state.appUpdateDownloading) {
                            Button(
                                onClick = onAppUpdateAccept,
                                colors = ButtonDefaults.buttonColors(containerColor = P3Colors.Green, contentColor = P3Colors.OnAccentDark),
                                shape = RoundedCornerShape(12.dp),
                            ) {
                                Text(Txt.s(R.string.au_update), fontWeight = FontWeight.Bold)
                            }
                        }
                    },
                    dismissButton = {
                        if (state.appUpdateDownloading) {
                            TextButton(onClick = onAppUpdateCancel) {
                                Text(Txt.s(R.string.btn_cancel), color = P3Colors.Error)
                            }
                        } else {
                            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                TextButton(onClick = onAppUpdateSkip) {
                                    Text(Txt.s(R.string.au_skip), color = P3Colors.TextSecondary)
                                }
                                TextButton(onClick = onAppUpdateLater) {
                                    Text(Txt.s(R.string.au_later), color = P3Colors.TextSecondary)
                                }
                            }
                        }
                    },
                )
            }

            // Keyboard remap list dialog
            if (state.showKeymapDialog) {
                AlertDialog(
                    onDismissRequest = onKeymapDismiss,
                    containerColor = P3Colors.Surface,
                    titleContentColor = P3Colors.TextPrimary,
                    shape = RoundedCornerShape(20.dp),
                    title = { Text(Txt.s(R.string.km_title), fontWeight = FontWeight.Bold) },
                    text = {
                        LazyColumn(
                            modifier = Modifier.fillMaxWidth().height(320.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            items(state.keymapEntries, key = { it.first }) { (action, labelAndKey) ->
                                val parts = labelAndKey.split(" — ", limit = 2)
                                val label = parts.getOrElse(0) { action }
                                val keyLabel = parts.getOrElse(1) { "" }
                                Surface(
                                    shape = RoundedCornerShape(12.dp),
                                    color = P3Colors.SurfaceFrosted,
                                    border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(12.dp))
                                        .clickable { onKeymapPick(action, label) },
                                ) {
                                    Row(
                                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                    ) {
                                        Text(label, color = P3Colors.TextPrimary, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                                        Text(keyLabel, color = P3Colors.Cyan, fontSize = 13.5.sp, fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        }
                    },
                    confirmButton = {
                        TextButton(onClick = onKeymapDismiss) {
                            Text(Txt.s(R.string.km_close), color = P3Colors.Green, fontWeight = FontWeight.Bold)
                        }
                    },
                    dismissButton = {
                        TextButton(onClick = onKeymapRestore) {
                            Text(Txt.s(R.string.km_restore), color = P3Colors.TextSecondary)
                        }
                    },
                )
            }

            // Key capture prompt dialog
            state.keymapCapture?.let { (_, label) ->
                AlertDialog(
                    onDismissRequest = onKeymapCancelCapture,
                    containerColor = P3Colors.Surface,
                    titleContentColor = P3Colors.TextPrimary,
                    textContentColor = P3Colors.TextSecondary,
                    shape = RoundedCornerShape(20.dp),
                    title = { Text(label, fontWeight = FontWeight.Bold) },
                    text = {
                        Text(
                            state.keymapMessage.ifBlank { Txt.s(R.string.km_press) },
                            fontSize = 14.sp,
                            lineHeight = 20.sp,
                        )
                    },
                    confirmButton = {},
                    dismissButton = {
                        TextButton(onClick = onKeymapCancelCapture) {
                            Text(Txt.s(R.string.btn_cancel), color = P3Colors.TextSecondary)
                        }
                    },
                )
            }
        }
    }
}

@Composable
private fun PlayScreen(
    state: P3UiState,
    bottomInset: Dp,
    onSelectEdition: (String) -> Unit,
    onPlay: () -> Unit,
    onInstall: () -> Unit,
    onPrepare: () -> Unit,
    onOpenOptions: () -> Unit,
    onOpenSetup: () -> Unit,
) {
    val snap = state.snapshot
    val readiness = snap?.readiness ?: ReadinessState.NEEDS_ISO

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val isLandscape = maxWidth >= 600.dp && maxWidth > maxHeight
        if (isLandscape) {
            Row(
                modifier = Modifier.fillMaxSize().padding(bottom = bottomInset + 14.dp),
                horizontalArrangement = Arrangement.spacedBy(16.dp),
                verticalAlignment = Alignment.Top,
            ) {
                Column(
                    modifier = Modifier.weight(1.12f).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    if (state.availableEditions.size >= 2) {
                        EditionPickerRow(state.availableEditions, state.edition, onSelectEdition)
                    }
                    HeroStatusCard(state, snap, readiness)
                }
                Column(
                    modifier = Modifier.weight(0.88f).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    if (state.bannerText.isNotBlank()) BannerCard(state.bannerText, readiness == ReadinessState.READY)
                    PlayActions(readiness, onPlay, onInstall, onPrepare, onOpenSetup, onOpenOptions)
                }
            }
        } else {
            Column(
                modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                if (state.availableEditions.size >= 2) {
                    EditionPickerRow(state.availableEditions, state.edition, onSelectEdition)
                }
                HeroStatusCard(state, snap, readiness)
                if (state.bannerText.isNotBlank()) BannerCard(state.bannerText, readiness == ReadinessState.READY)
                PlayActions(readiness, onPlay, onInstall, onPrepare, onOpenSetup, onOpenOptions)
                Spacer(modifier = Modifier.height(bottomInset + 16.dp))
            }
        }
    }
}

@Composable
private fun EditionPickerRow(editions: List<String>, active: String, onSelect: (String) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        for (key in editions) {
            val selected = key == active
            val bg by animateColorAsState(if (selected) P3Colors.Cyan.copy(alpha = 0.22f) else P3Colors.SurfaceFrosted, tween(160), label = "ed_$key")
            Surface(
                shape = RoundedCornerShape(14.dp),
                color = bg,
                border = BorderStroke(if (selected) 1.5.dp else 1.dp, if (selected) P3Colors.Cyan else P3Colors.SurfaceBorder),
                modifier = Modifier.clip(RoundedCornerShape(14.dp)).clickable { onSelect(key) },
            ) {
                Text(
                    text = Edition.label(key),
                    color = if (selected) P3Colors.TextPrimary else P3Colors.TextSecondary,
                    fontSize = 13.5.sp,
                    fontWeight = if (selected) FontWeight.Bold else FontWeight.SemiBold,
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
                )
            }
        }
    }
}

@Composable
private fun HeroStatusCard(state: P3UiState, snap: ModuleState.StatusSnapshot?, readiness: ReadinessState) {
    val discOk = snap?.discReady == true
    val discLabel = when {
        discOk -> Txt.s(R.string.ui_ok)
        snap?.preparedSoExists == true -> Txt.s(R.string.st_incomplete)
        else -> Txt.s(R.string.st_absent)
    }
    val modLabel = when (readiness) {
        ReadinessState.READY -> Txt.s(R.string.ui_ok) + " (v${snap?.installedVersionCode ?: 0})"
        ReadinessState.NEEDS_INSTALL -> Txt.s(R.string.st_not_installed)
        ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED -> Txt.s(R.string.st_incomplete)
        else -> Txt.s(R.string.st_absent)
    }
    val modColor = when (readiness) {
        ReadinessState.READY -> P3Colors.Green
        ReadinessState.NEEDS_INSTALL, ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED -> P3Colors.Amber
        else -> P3Colors.TextSecondary
    }
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(4.dp)
                    .background(Brush.horizontalGradient(listOf(P3Colors.Green, P3Colors.Cyan, P3Colors.Magenta)))
            )
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = Edition.label(state.edition),
                    color = P3Colors.TextPrimary,
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Bold,
                )
                StatusDotRow(Txt.s(R.string.st_kit, state.kitStampShort), P3Colors.Green)
                StatusDotRow(Txt.s(R.string.st_disc, discLabel), if (discOk) P3Colors.Green else P3Colors.TextSecondary)
                StatusDotRow(Txt.s(R.string.st_module, modLabel), modColor)
                if (state.texPackBuilt) {
                    StatusDotRow(Txt.s(R.string.tex_built, state.texPackCount), P3Colors.Magenta)
                }
            }
        }
    }
}

@Composable
private fun StatusDotRow(text: String, dot: Color) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(9.dp)) {
        Box(modifier = Modifier.size(8.dp).clip(CircleShape).background(dot))
        Text(text, color = P3Colors.TextPrimary, fontSize = 14.5.sp, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun BannerCard(text: String, ok: Boolean) {
    val accent = if (ok) P3Colors.Green else P3Colors.Amber
    Surface(
        shape = RoundedCornerShape(14.dp),
        color = accent.copy(alpha = 0.14f),
        border = BorderStroke(1.dp, accent),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Text(text, color = P3Colors.TextPrimary, fontSize = 14.sp, lineHeight = 19.sp, modifier = Modifier.padding(13.dp))
    }
}

@Composable
private fun PlayActions(
    readiness: ReadinessState,
    onPlay: () -> Unit,
    onInstall: () -> Unit,
    onPrepare: () -> Unit,
    onOpenSetup: () -> Unit,
    onOpenOptions: () -> Unit,
) {
    val (label, action, grad) = when (readiness) {
        ReadinessState.READY -> Triple("▶  " + Txt.s(R.string.play), onPlay, listOf(P3Colors.Green, P3Colors.GreenDark))
        ReadinessState.NEEDS_INSTALL -> Triple(Txt.s(R.string.btn_install), onInstall, listOf(P3Colors.Amber, Color(0xFFD97706)))
        ReadinessState.NEEDS_PREPARE_FIRST,
        ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED -> Triple(Txt.s(R.string.btn_prepare), onPrepare, listOf(P3Colors.Cyan, Color(0xFF0284C7)))
        ReadinessState.NEEDS_ISO -> Triple(Txt.s(R.string.btn_pick_iso), onOpenSetup, listOf(P3Colors.Cyan, Color(0xFF0284C7)))
    }
    Button(
        onClick = action,
        colors = ButtonDefaults.buttonColors(containerColor = Color.Transparent, contentColor = P3Colors.OnAccentDark),
        contentPadding = PaddingValues(0.dp),
        shape = RoundedCornerShape(16.dp),
        modifier = Modifier.fillMaxWidth().height(60.dp),
    ) {
        Box(
            modifier = Modifier.fillMaxSize().background(Brush.horizontalGradient(grad), RoundedCornerShape(16.dp)),
            contentAlignment = Alignment.Center,
        ) {
            Text(label, color = P3Colors.OnAccentDark, fontSize = 18.sp, fontWeight = FontWeight.Bold)
        }
    }
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        OutlinedButton(
            onClick = onOpenOptions,
            border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
            colors = ButtonDefaults.outlinedButtonColors(containerColor = P3Colors.SurfaceFrosted, contentColor = P3Colors.TextPrimary),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.weight(1f).height(52.dp),
        ) {
            Text(Txt.s(R.string.ui_options), fontSize = 15.5.sp, fontWeight = FontWeight.Bold)
        }
        OutlinedButton(
            onClick = onOpenSetup,
            border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
            colors = ButtonDefaults.outlinedButtonColors(containerColor = P3Colors.SurfaceFrosted, contentColor = P3Colors.TextPrimary),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.weight(1f).height(52.dp),
        ) {
            Text(Txt.s(R.string.ui_other_disc), fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
private fun SetupScreen(
    state: P3UiState,
    bottomInset: Dp,
    onPickIso: () -> Unit,
    onPickUpdate: () -> Unit,
    onPrepare: () -> Unit,
    onBack: () -> Unit,
) {
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        if (state.setupBack) {
            Row { BackPill(onBack) }
        }
        Surface(
            shape = RoundedCornerShape(18.dp),
            color = P3Colors.SurfaceFrosted,
            border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(Txt.s(R.string.sec_status), color = P3Colors.Cyan, fontSize = 13.sp, fontWeight = FontWeight.Bold)
                StatusDotRow(state.isoStatusText, if (state.isoStatusOk) P3Colors.Green else P3Colors.TextSecondary)
                if (state.bannerText.isNotBlank()) {
                    Text(state.bannerText, color = P3Colors.TextSecondary, fontSize = 13.5.sp, lineHeight = 19.sp)
                }
            }
        }
        OutlinedButton(
            onClick = onPickIso,
            border = BorderStroke(1.5.dp, P3Colors.Cyan),
            colors = ButtonDefaults.outlinedButtonColors(containerColor = P3Colors.SurfaceFrosted, contentColor = P3Colors.TextPrimary),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.fillMaxWidth().height(54.dp),
        ) {
            Text(Txt.s(R.string.btn_pick_iso), fontSize = 16.sp, fontWeight = FontWeight.Bold)
        }
        if (state.showPickUpdate) {
            OutlinedButton(
                onClick = onPickUpdate,
                border = BorderStroke(1.dp, P3Colors.Amber),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = P3Colors.SurfaceFrosted, contentColor = P3Colors.Amber),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth().height(52.dp),
            ) {
                Text(Txt.s(R.string.btn_update), fontSize = 14.5.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        Button(
            onClick = onPrepare,
            enabled = state.canPrepare,
            colors = ButtonDefaults.buttonColors(containerColor = P3Colors.Green, contentColor = P3Colors.OnAccentDark),
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth().height(58.dp),
        ) {
            Text(Txt.s(R.string.btn_prepare), fontSize = 17.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(modifier = Modifier.height(bottomInset + 16.dp))
    }
}

@Composable
private fun LoadingScreen(state: P3UiState, bottomInset: Dp, onCancel: () -> Unit) {
    val frac by animateFloatAsState(state.progressFrac.coerceIn(0f, 1f), tween(220), label = "prog")
    val pct = (state.progressFrac.coerceIn(0f, 1f) * 100f).toInt()
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Surface(
            shape = RoundedCornerShape(18.dp),
            color = P3Colors.SurfaceFrosted,
            border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Bottom,
                ) {
                    Text(
                        text = state.progressLabel.ifBlank { Txt.s(R.string.idle) },
                        color = P3Colors.TextPrimary,
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.weight(1f),
                    )
                    if (state.progressFrac >= 0f) {
                        Spacer(modifier = Modifier.width(10.dp))
                        Text(text = "$pct%", color = P3Colors.Cyan, fontSize = 28.sp, fontWeight = FontWeight.Bold) // i18n-ok
                    }
                }
                val barShape = Modifier.fillMaxWidth().height(10.dp).clip(RoundedCornerShape(5.dp))
                if (state.progressFrac >= 0f) {
                    LinearProgressIndicator(progress = { frac }, color = P3Colors.Green, trackColor = P3Colors.SurfaceBorder, modifier = barShape)
                } else {
                    LinearProgressIndicator(color = P3Colors.Green, trackColor = P3Colors.SurfaceBorder, modifier = barShape)
                }
                if (state.lastLog.isNotBlank()) {
                    Surface(shape = RoundedCornerShape(10.dp), color = Color(0x99050709), modifier = Modifier.fillMaxWidth()) {
                        Text(
                            text = state.lastLog,
                            color = P3Colors.TextSecondary,
                            fontSize = 13.sp,
                            maxLines = 3,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.padding(10.dp),
                        )
                    }
                }
            }
        }
        if (state.busy) {
            OutlinedButton(
                onClick = onCancel,
                border = BorderStroke(1.dp, P3Colors.Error),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = P3Colors.SurfaceFrosted, contentColor = P3Colors.Error),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth().height(52.dp),
            ) {
                Text(Txt.s(R.string.btn_cancel), fontSize = 16.sp, fontWeight = FontWeight.Bold)
            }
        }
        Spacer(modifier = Modifier.height(bottomInset + 16.dp))
    }
}

@Composable
private fun OptionsScreen(
    state: P3UiState,
    bottomInset: Dp,
    onBack: () -> Unit,
    onSelectTab: (Int) -> Unit,
    onSetString: (String, String) -> Unit,
    onSetBool: (String, Boolean) -> Unit,
    onStepMs: (String, Int) -> Unit,
    onTexBuild: () -> Unit,
    onTexRemove: () -> Unit,
    onTouchPosition: () -> Unit,
    onOpenKeymap: () -> Unit,
    onRestoreDefaults: () -> Unit,
    onCalibrate: () -> Unit,
    onExportPerf: () -> Unit,
    onImportSave: () -> Unit,
    onToggleLog: () -> Unit,
) {
    val tabNames = listOf(
        Txt.s(R.string.tab_video),
        Txt.s(R.string.sec_audio),
        Txt.s(R.string.tab_textures),
        Txt.s(R.string.tab_controls),
        Txt.s(R.string.tab_rules),
        Txt.s(R.string.tab_general),
    )
    val activeTab = state.optionsTab.coerceIn(0, tabNames.lastIndex)

    Column(modifier = Modifier.fillMaxSize()) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            BackPill(onBack)
            Text(Txt.s(R.string.ui_options), color = P3Colors.TextPrimary, fontSize = 21.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(modifier = Modifier.height(10.dp))

        Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            tabNames.forEachIndexed { idx, name ->
                val active = idx == activeTab
                val bg by animateColorAsState(if (active) P3Colors.Cyan else P3Colors.SurfaceFrosted, tween(150), label = "tab_$idx")
                Surface(
                    shape = RoundedCornerShape(20.dp),
                    color = bg,
                    border = BorderStroke(1.dp, if (active) P3Colors.Cyan else P3Colors.SurfaceBorder),
                    modifier = Modifier.clip(RoundedCornerShape(20.dp)).clickable { onSelectTab(idx) },
                ) {
                    Text(
                        text = name,
                        color = if (active) P3Colors.OnAccentDark else P3Colors.TextPrimary,
                        fontSize = 14.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 15.dp, vertical = 9.dp),
                    )
                }
            }
        }
        Spacer(modifier = Modifier.height(10.dp))

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            contentPadding = PaddingValues(bottom = bottomInset + 20.dp),
        ) {
            when (activeTab) {
                0 -> { // Video
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_renderer),
                            listOf("vulkan" to "Vulkan", "software" to "Software"), // i18n-ok
                            state.renderer,
                        ) { onSetString("renderer", it) }
                    }
                    item {
                        val scales = listOf("auto", "1", "2", "3", "4")
                        val labels = listOf(Txt.s(R.string.opt_auto), "1x", "2x", "3x", "4x") // i18n-ok
                        OptionStepperCard(Txt.s(R.string.row_scale), scales, labels, state.internalScale) { onSetString("internal_scale", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_aa),
                            listOf("off" to Txt.s(R.string.opt_off), "ssaa2" to "SSAA 2x", "ssaa4" to "SSAA 4x"), // i18n-ok
                            state.aa,
                        ) { onSetString("aa", it) }
                    }
                    if (state.drawWarn.isNotBlank()) {
                        item { BannerCard(state.drawWarn, ok = false) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_present),
                            listOf("sharp" to Txt.s(R.string.opt_sharp), "nearest" to "Nearest", "linear" to "Linear"), // i18n-ok
                            state.presentFilter,
                        ) { onSetString("present_filter", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_high_fps),
                            listOf("auto" to Txt.s(R.string.opt_auto), "off" to Txt.s(R.string.opt_off), "on" to Txt.s(R.string.opt_on)),
                            state.highFps,
                        ) { onSetString("high_fps", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_high_fps_fx),
                            listOf("on" to Txt.s(R.string.opt_on), "off" to Txt.s(R.string.opt_off)),
                            state.highFpsEffects,
                        ) { onSetString("high_fps_effects", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_video_upscale),
                            listOf("on" to Txt.s(R.string.opt_on), "off" to Txt.s(R.string.opt_off)),
                            state.videoUpscale,
                        ) { onSetString("video_upscale", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_bga),
                            listOf("0" to Txt.s(R.string.opt_off), "blend" to Txt.s(R.string.bga_blend)),
                            state.bgaSmooth,
                        ) { onSetString("bga_smooth", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_subpixel), state.subpixel) { onSetBool("subpixel", it) }
                    }
                }
                1 -> { // Audio
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_audio_output),
                            listOf("stereo" to Txt.s(R.string.opt_stereo), "mono" to Txt.s(R.string.opt_mono)),
                            state.audioOutput,
                        ) { onSetString("audio_output", it) }
                    }
                    item {
                        Text(Txt.s(R.string.hint_audio_output), color = P3Colors.TextPrimary, fontSize = 13.sp)
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_audio_driver),
                            listOf("auto" to Txt.s(R.string.opt_automatic), "aaudio" to "AAudio", "openslES" to "OpenSL ES"), // i18n-ok
                            state.audioDriver,
                        ) { onSetString("audio_driver", it) }
                    }
                    item {
                        MsStepperCard(Txt.s(R.string.lbl_latency), state.audioLatencyMs, zeroLabel = Txt.s(R.string.opt_automatic)) { onStepMs("audio_latency_ms", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_keysounds),
                            listOf("buttons" to Txt.s(R.string.opt_keysounds_buttons), "music" to Txt.s(R.string.opt_keysounds_music)),
                            state.keysounds,
                        ) { onSetString("keysounds", it) }
                    }
                    item {
                        Text(Txt.s(R.string.hint_keysounds), color = P3Colors.TextPrimary, fontSize = 13.sp)
                    }
                    item {
                        MsStepperCard(Txt.s(R.string.lbl_audio_offset), state.audioOffsetMs) { onStepMs("audio_offset", it) }
                    }
                    item {
                        MsStepperCard(Txt.s(R.string.lbl_video_offset), state.videoOffsetMs) { onStepMs("video_offset", it) }
                    }
                    item {
                        ActionCard(Txt.s(R.string.hint_calibrate), Txt.s(R.string.btn_calibrate), P3Colors.Cyan, onCalibrate)
                    }
                }
                2 -> { // Textures + AI Pack
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_tex_filter),
                            listOf("auto" to Txt.s(R.string.opt_auto), "linear" to "Linear", "nearest" to "Nearest"), // i18n-ok
                            state.texFilter,
                        ) { onSetString("tex_filter", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_tex_upscale),
                            listOf("off" to Txt.s(R.string.opt_off), "lanczos" to Txt.s(R.string.tex_lanczos_mem)),
                            state.texUpscale,
                        ) { onSetString("tex_upscale", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_tex_auto), state.texPackAuto) { onSetBool("texpack_auto", it) }
                    }
                    item {
                        TexPackCard(state, onTexBuild, onTexRemove)
                    }
                }
                3 -> { // Controls
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_touch_mode),
                            listOf("auto" to Txt.s(R.string.opt_auto), "on" to Txt.s(R.string.opt_always), "off" to Txt.s(R.string.opt_off)),
                            state.touchMode,
                        ) { onSetString("touch_mode", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_touch_layout),
                            listOf("adaptive" to Txt.s(R.string.touch_adaptive), "classic" to Txt.s(R.string.touch_classic)),
                            state.touchLayout,
                            hint = Txt.s(R.string.hint_touch),
                        ) { onSetString("touch_layout", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_touch_haptics),
                            listOf(
                                "off" to Txt.s(R.string.haptics_off),
                                "low" to Txt.s(R.string.haptics_low),
                                "medium" to Txt.s(R.string.haptics_medium),
                                "high" to Txt.s(R.string.haptics_high),
                            ),
                            state.touchHaptics,
                        ) { onSetString("touch_haptics", it) }
                    }
                    item {
                        ActionCard(Txt.s(R.string.touch_position_title), Txt.s(R.string.touch_position), P3Colors.Cyan, onTouchPosition)
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_confirm),
                            listOf("auto" to Txt.s(R.string.opt_auto), "cross" to Txt.s(R.string.confirm_cross), "circle" to Txt.s(R.string.confirm_circle)),
                            state.confirm,
                        ) { onSetString("confirm", it) }
                    }
                    item {
                        val vals = listOf("auto", "playstation", "xbox", "steamdeck", "switch", "keyboard")
                        val labels = listOf(Txt.s(R.string.opt_auto), "PlayStation", "Xbox", "Steam Deck", "Switch") // i18n-ok
                        OptionStepperCard(Txt.s(R.string.row_buttons), vals, labels, state.buttons) { onSetString("buttons", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_triggers),
                            listOf("stick" to Txt.s(R.string.triggers_stick_def), "lr" to Txt.s(R.string.triggers_lr)),
                            state.triggers2t,
                        ) { onSetString("triggers_2t", it) }
                    }
                    item {
                        ActionCard(Txt.s(R.string.km_title), Txt.s(R.string.btn_keyboard), P3Colors.Cyan, onOpenKeymap)
                    }
                }
                4 -> { // Rules
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_fever),
                            listOf("respect" to Txt.s(R.string.opt_respect), "original" to Txt.s(R.string.opt_original)),
                            state.fever,
                        ) { onSetString("fever", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_speed),
                            listOf("respect" to Txt.s(R.string.opt_respect), "original" to Txt.s(R.string.opt_original)),
                            state.speed,
                        ) { onSetString("speed", it) }
                    }
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_score),
                            listOf("respect" to Txt.s(R.string.opt_respect), "original" to Txt.s(R.string.opt_original)),
                            state.score,
                        ) { onSetString("score", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_unlock), state.unlock) { onSetBool("unlock", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_unlock_items), state.unlockItems) { onSetBool("unlock_items", it) }
                    }
                }
                5 -> { // General & Diagnostics
                    item {
                        OptionChipsCard(
                            Txt.s(R.string.row_app_update),
                            listOf("on" to Txt.s(R.string.opt_on), "off" to Txt.s(R.string.opt_off)),
                            state.appUpdateCheck,
                        ) { onSetString("app_update_check", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_auto_launch), state.autoLaunch) { onSetBool("auto_launch", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_verbose), state.verbose) { onSetBool("verbose", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_perf), state.perf) { onSetBool("perf", it) }
                    }
                    item {
                        OptionSwitchCard(Txt.s(R.string.cb_min_delay), state.minDelay) { onSetBool("min_delay", it) }
                    }
                    item {
                        ActionCard(Txt.s(R.string.imp_title), Txt.s(R.string.imp_button), P3Colors.Cyan, onImportSave)
                    }
                    item {
                        ActionCard(Txt.s(R.string.sec_diag), Txt.s(R.string.btn_export_perf), P3Colors.Cyan, onExportPerf)
                    }
                    item {
                        ActionCard(Txt.s(R.string.sec_general), Txt.s(R.string.btn_restore), P3Colors.Amber, onRestoreDefaults)
                    }
                    item {
                        LogCard(state.logLines, state.logExpanded, onToggleLog)
                    }
                }
            }
        }
    }
}

@Composable
private fun TexPackCard(state: P3UiState, onBuild: () -> Unit, onRemove: () -> Unit) {
    val desc = when {
        !state.texPackAvail -> Txt.s(R.string.tex_na)
        state.texPackBuilt && state.texPackConvert > 0 -> Txt.s(R.string.tex_convert, state.texPackConvert)
        state.texPackBuilt -> Txt.s(R.string.tex_built, state.texPackCount)
        else -> Txt.s(R.string.tex_not_built, state.texPackEstMin)
    }
    val buildLabel = when {
        state.busy -> Txt.s(R.string.btn_cancel)
        state.texPackBuilt && state.texPackConvert > 0 -> Txt.s(R.string.btn_convert_pack, state.texPackConvert)
        state.texPackBuilt && state.texPackQueue > 0 -> Txt.s(R.string.btn_tex_build) + " (${state.texPackQueue})"
        state.texPackBuilt -> Txt.s(R.string.btn_pack_ready)
        else -> Txt.s(R.string.btn_build_pack_min, state.texPackEstMin)
    }
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.Magenta.copy(alpha = 0.55f)),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(Txt.s(R.string.sec_ai_textures), color = P3Colors.Magenta, fontSize = 15.sp, fontWeight = FontWeight.Bold)
            Text(desc, color = P3Colors.TextSecondary, fontSize = 13.sp, lineHeight = 18.sp)
            if (state.texPackAvail) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = onBuild,
                        enabled = !state.texPackBuilt || state.texPackQueue > 0 || state.texPackConvert > 0 || state.busy,
                        colors = ButtonDefaults.buttonColors(containerColor = P3Colors.Magenta, contentColor = Color.White),
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.weight(1f),
                    ) {
                        Text(buildLabel, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    if (state.texPackBuilt) {
                        OutlinedButton(
                            onClick = onRemove,
                            border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = P3Colors.TextPrimary),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text(Txt.s(R.string.btn_tex_remove), fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun OptionChipsCard(
    title: String,
    options: List<Pair<String, String>>,
    selectedValue: String,
    hint: String = "",
    onSelect: (String) -> Unit,
) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(horizontal = 15.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, color = P3Colors.TextPrimary, fontSize = 15.5.sp, fontWeight = FontWeight.Bold)
            if (hint.isNotBlank()) {
                Text(hint, color = P3Colors.TextSecondary, fontSize = 12.5.sp, lineHeight = 17.sp)
            }
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for ((raw, label) in options) {
                    val selected = raw == selectedValue
                    Surface(
                        shape = RoundedCornerShape(10.dp),
                        color = if (selected) P3Colors.Cyan else Color.Transparent,
                        border = BorderStroke(1.dp, if (selected) P3Colors.Cyan else P3Colors.SurfaceBorder),
                        modifier = Modifier.weight(1f).clip(RoundedCornerShape(10.dp)).clickable { onSelect(raw) },
                    ) {
                        Box(contentAlignment = Alignment.Center, modifier = Modifier.padding(horizontal = 8.dp, vertical = 10.dp)) {
                            Text(
                                text = label,
                                color = if (selected) P3Colors.OnAccentDark else P3Colors.TextPrimary,
                                fontSize = 13.sp,
                                fontWeight = if (selected) FontWeight.Bold else FontWeight.SemiBold,
                                textAlign = TextAlign.Center,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun OptionStepperCard(
    title: String,
    values: List<String>,
    labels: List<String>,
    selectedValue: String,
    onSelect: (String) -> Unit,
) {
    val idx = values.indexOf(selectedValue).coerceAtLeast(0)
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(horizontal = 15.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, color = P3Colors.TextPrimary, fontSize = 15.5.sp, fontWeight = FontWeight.Bold)
            Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                StepBtn("◀") { onSelect(values[(idx - 1 + values.size) % values.size]) } // i18n-ok
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = P3Colors.Cyan.copy(alpha = 0.12f),
                    border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
                    modifier = Modifier.weight(1f).padding(horizontal = 10.dp),
                ) {
                    Text(
                        text = labels.getOrElse(idx) { selectedValue },
                        color = P3Colors.TextPrimary,
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Bold,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 10.dp),
                    )
                }
                StepBtn("▶") { onSelect(values[(idx + 1) % values.size]) } // i18n-ok
            }
        }
    }
}

@Composable
private fun MsStepperCard(title: String, ms: Int, zeroLabel: String? = null, onStep: (Int) -> Unit) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(horizontal = 15.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, color = P3Colors.TextPrimary, fontSize = 15.5.sp, fontWeight = FontWeight.Bold)
            Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                StepBtn("◀") { onStep(-5) } // i18n-ok
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = P3Colors.Cyan.copy(alpha = 0.12f),
                    border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
                    modifier = Modifier.weight(1f).padding(horizontal = 10.dp),
                ) {
                    Text(
                        text = if (ms == 0 && zeroLabel != null) zeroLabel else "$ms ms", // i18n-ok
                        color = P3Colors.TextPrimary,
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Bold,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 10.dp),
                    )
                }
                StepBtn("▶") { onStep(5) } // i18n-ok
            }
        }
    }
}

@Composable
private fun OptionSwitchCard(title: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().clickable { onChange(!checked) }.padding(horizontal = 15.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(title, color = P3Colors.TextPrimary, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
            Spacer(modifier = Modifier.width(12.dp))
            Switch(
                checked = checked,
                onCheckedChange = onChange,
                colors = SwitchDefaults.colors(checkedThumbColor = P3Colors.OnAccentDark, checkedTrackColor = P3Colors.Green),
            )
        }
    }
}

@Composable
private fun ActionCard(title: String, buttonLabel: String, accent: Color, onClick: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 15.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(title, color = P3Colors.TextPrimary, fontSize = 15.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
            Spacer(modifier = Modifier.width(10.dp))
            OutlinedButton(
                onClick = onClick,
                border = BorderStroke(1.dp, accent),
                colors = ButtonDefaults.outlinedButtonColors(contentColor = accent),
                shape = RoundedCornerShape(12.dp),
            ) {
                Text(buttonLabel, fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun LogCard(lines: List<String>, expanded: Boolean, onToggle: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth().clickable(onClick = onToggle),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = (if (expanded) "▾ " else "▸ ") + Txt.s(R.string.log_title), // i18n-ok
                    color = P3Colors.TextPrimary,
                    fontSize = 14.5.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
            if (expanded) {
                Surface(shape = RoundedCornerShape(10.dp), color = Color(0xAA050709), modifier = Modifier.fillMaxWidth()) {
                    Text(
                        text = lines.takeLast(80).joinToString("\n").ifBlank { Txt.s(R.string.idle) },
                        color = P3Colors.TextSecondary,
                        fontSize = 11.5.sp,
                        fontFamily = FontFamily.Monospace,
                        modifier = Modifier.padding(10.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun BackPill(onClick: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = P3Colors.SurfaceFrosted,
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.clip(RoundedCornerShape(20.dp)).clickable(onClick = onClick),
    ) {
        Text(
            text = "‹  " + Txt.s(R.string.ui_back), // i18n-ok
            color = P3Colors.TextPrimary,
            fontSize = 14.5.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
        )
    }
}

@Composable
private fun StepBtn(label: String, onClick: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(10.dp),
        color = P3Colors.Cyan.copy(alpha = 0.14f),
        border = BorderStroke(1.dp, P3Colors.SurfaceBorder),
        modifier = Modifier.width(48.dp).height(42.dp).clip(RoundedCornerShape(10.dp)).clickable(onClick = onClick),
    ) {
        Box(contentAlignment = Alignment.Center) {
            Text(label, color = P3Colors.TextPrimary, fontSize = 16.sp, fontWeight = FontWeight.Bold)
        }
    }
}
