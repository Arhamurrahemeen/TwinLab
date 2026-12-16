package com.omnitex.twinlab.ui.common

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.omnitex.twinlab.ui.theme.Ink2

/**
 * "Can't reach TwinLab" with a way out. The raw exception never reaches the owner;
 * screens keep polling in the background, Retry just doesn't make him wait for it.
 */
@Composable
fun ErrorState(
    title: String,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
    detail: String = "Check the phone's internet. TwinLab keeps trying every few seconds.",
    onSettings: (() -> Unit)? = null,
) {
    Column(
        modifier.fillMaxSize().padding(32.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(title, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        Text(detail, style = MaterialTheme.typography.bodyMedium, color = Ink2, textAlign = TextAlign.Center)
        OutlinedButton(onClick = onRetry) { Text("Retry") }
        if (onSettings != null) androidx.compose.material3.TextButton(onClick = onSettings) { Text("Backend settings") }
    }
}
