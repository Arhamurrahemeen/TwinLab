package com.omnitex.twinlab.ui.alerts

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.omnitex.twinlab.ui.common.ErrorState
import com.omnitex.twinlab.ui.common.TwinLabTopBar

@Composable
fun AlertsScreen(
    vm: AlertsViewModel,
    onOpen: (String) -> Unit,
    onBack: () -> Unit,
) {
    val state by vm.state.collectAsStateWithLifecycle()

    Scaffold(
        topBar = {
            TwinLabTopBar(
                title = { Text("Alerts") },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back") }
                },
            )
        },
    ) { pad ->
        when (val s = state) {
            AlertsViewModel.UiState.Loading -> Box(Modifier.fillMaxSize().padding(pad), contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
            is AlertsViewModel.UiState.Error -> ErrorState(
                title = "Can’t load alerts right now", onRetry = { vm.refresh() }, modifier = Modifier.padding(pad),
            )
            is AlertsViewModel.UiState.Content ->
                if (s.alerts.isEmpty()) {
                    Box(Modifier.fillMaxSize().padding(pad), contentAlignment = Alignment.Center) {
                        Text("No alerts. Every machine has stayed inside its limits.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                } else {
                    LazyColumn(Modifier.fillMaxSize().padding(pad).background(Color.White)) {
                        itemsIndexed(s.alerts, key = { i, a -> "$i-${a.device_id}-${a.ts}-${a.sensor}" }) { _, a ->
                            AlertRow(a, s.names[a.device_id]) { onOpen(a.device_id) }
                        }
                    }
                }
        }
    }
}
