@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.components

import androidx.compose.ui.Alignment
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.ui.graphics.Color
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

/**
 * The frame every form shares. On the stage the fields scroll over the page with the problem under them, and the bar holds the way
 * out: Cancel (and back) on the left, [saveLabel] on the right, both locked while saving. Off the stage, and for a [secure] form, it
 * is a full-screen window: a close button and title on top, and Save floating over the foot.
 */
@Composable
fun FormDialog(
    title: String,
    saveLabel: String,
    busy: Boolean,
    error: String?,
    snackbar: SnackbarHostState,
    onClose: () -> Unit,
    onSave: () -> Unit,
    secure: Boolean = false,
    content: @Composable ColumnScope.() -> Unit,
) {
    val onStage = !secure && stageSheet {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, top = 8.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                content()
                error?.let { FormError(it) }
                Spacer(Modifier.height(16.dp))
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
    // a form showing secrets keeps its own window, which is kept out of screenshots; the app's own window is not
    if (onStage) {
        StageTask(title, done = if (busy) "Saving…" else saveLabel, onDone = { if (!busy) onSave() }, onCancel = { if (!busy) onClose() })
        return
    }
    Dialog(onDismissRequest = { if (!busy) onClose() }, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        if (secure) SecureWindow()
        BackdropPage {
            Scaffold(
                            containerColor = Color.Transparent,
                snackbarHost = { SnackbarHost(snackbar, Modifier.padding(bottom = SaveButtonRoom)) },
                topBar = {
                    TopAppBar(
                        colors = glowTopBarColors(),
                        title = { Text(title) },
                        navigationIcon = { IconButton(onClick = onClose, enabled = !busy) { Icon(Icons.Outlined.Close, "Close") } },
                    )
                },
            ) { padding ->
                Box(Modifier.padding(padding).fillMaxSize().imePadding()) {
                    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                        content()
                        Spacer(Modifier.height(SaveButtonRoom))
                    }
                    FloatingSave(saveLabel, busy, error, onSave, Modifier.align(Alignment.BottomCenter))
                }
            }
        }
    }
}
