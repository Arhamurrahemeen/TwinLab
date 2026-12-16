package com.omnitex.twinlab.ui.alerts

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.omnitex.twinlab.data.Alert
import com.omnitex.twinlab.domain.Status
import com.omnitex.twinlab.ui.common.StatusChip
import com.omnitex.twinlab.ui.common.relativeTime
import com.omnitex.twinlab.ui.theme.Ink
import com.omnitex.twinlab.ui.theme.Ink2
import com.omnitex.twinlab.ui.theme.Rule2

/** critical -> DANGER, warning -> CHECK; anything else (consumable reorder) has no machine status. */
fun alertStatus(severity: String): Status? = when (severity.lowercase()) {
    "critical" -> Status.DANGER
    "warning" -> Status.CHECK
    else -> null
}

private fun fmt(v: Double) = if (kotlin.math.abs(v) < 10) "%.2f".format(v).trimEnd('0').trimEnd('.') else "%.1f".format(v).trimEnd('0').trimEnd('.')

/**
 * One alert as a flat ruled row (Shade Card: no soft cards). Machine name, not device ID;
 * Roman Urdu first (the owner's language), the reading in plain English under it.
 */
@Composable
fun AlertRow(a: Alert, machineName: String?, onClick: (() -> Unit)? = null) {
    val name = machineName ?: a.device_id
    val status = alertStatus(a.severity)
    val reading = if (a.sensor.isNotBlank()) {
        listOfNotNull(
            "${a.sensor.replace('_', ' ').replaceFirstChar { it.uppercase() }} ${fmt(a.value)} ${a.unit}".trim(),
            a.detail.ifBlank { null },
        ).joinToString(" · ")
    } else a.message_en.replace(a.device_id, name)
    val urdu = a.message_ur.replace(a.device_id, name)

    Column(
        Modifier
            .fillMaxWidth()
            .then(if (onClick != null) Modifier.clickable(onClickLabel = "Open $name", onClick = onClick) else Modifier)
            .heightIn(min = 48.dp)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            if (status != null) StatusChip(status, Modifier.width(118.dp), height = 30.dp, fontSize = 14.sp)
            else Text("SERVICE", color = Ink, fontWeight = FontWeight.ExtraBold, fontSize = 14.sp)
            Text(name, style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        }
        if (urdu.isNotBlank()) Text(urdu, style = MaterialTheme.typography.bodyLarge, color = Ink)
        Text(reading, style = MaterialTheme.typography.bodyMedium, color = Ink2)
        Text(
            relativeTime(a.created_at.ifBlank { a.ts.toString() }) + if (a.push_sent) " · sent to phones" else "",
            style = MaterialTheme.typography.labelMedium, color = Ink2,
        )
    }
    HorizontalDivider(color = Rule2)
}
