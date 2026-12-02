package com.railguard.android.ui.tracking

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.railguard.android.data.model.LiveTrackingError
import com.railguard.android.data.model.LiveTrackingState
import com.railguard.android.data.model.TrainRouteSummary
import com.railguard.android.data.remote.RailGuardApiClient

@Composable
fun LiveTrackingScreen(
    apiClient: RailGuardApiClient,
    initialTrainNumber: String = "12951",
    onBack: () -> Unit
) {
    var trainInput by remember { mutableStateOf(initialTrainNumber) }
    var activeTrain by remember { mutableStateOf(initialTrainNumber) }
    var liveState by remember { mutableStateOf<LiveTrackingState?>(null) }
    var liveError by remember { mutableStateOf<LiveTrackingError?>(null) }
    var routeSummary by remember { mutableStateOf<TrainRouteSummary?>(null) }
    var isLoading by remember { mutableStateOf(false) }

    LaunchedEffect(activeTrain) {
        isLoading = true
        val lookup = apiClient.getLiveTrainStatus(activeTrain)
        liveState = lookup.status
        liveError = lookup.error
        routeSummary = apiClient.getTrainRoute(activeTrain).getOrNull()
        isLoading = false
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFFF8FAFC))
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth()
        ) {
            TextButton(onClick = onBack) {
                Text("← Back", color = Color(0xFF0284C7), fontWeight = FontWeight.SemiBold)
            }
            Spacer(modifier = Modifier.weight(1f))
            Text(
                text = "Live Train Tracking",
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = Color(0xFF0F172A)
            )
            Spacer(modifier = Modifier.weight(1f))
        }

        Spacer(modifier = Modifier.height(10.dp))

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            OutlinedTextField(
                value = trainInput,
                onValueChange = { trainInput = it },
                placeholder = { Text("Train # (e.g. 12951)") },
                modifier = Modifier.weight(1f),
                singleLine = true,
                shape = RoundedCornerShape(12.dp)
            )
            Button(
                onClick = {
                    val trimmed = trainInput.trim()
                    if (trimmed.isNotEmpty()) activeTrain = trimmed
                },
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0284C7))
            ) {
                Text("Track", color = Color.White, fontWeight = FontWeight.Bold)
            }
        }

        Spacer(modifier = Modifier.height(14.dp))

        if (isLoading) {
            Box(modifier = Modifier.fillMaxWidth().padding(vertical = 24.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = Color(0xFF0284C7))
            }
        } else if (liveState != null) {
            val s = liveState!!
            Card(
                colors = CardDefaults.cardColors(containerColor = Color.White),
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "${s.trainNumber} • ${s.trainName}",
                        fontWeight = FontWeight.Bold,
                        fontSize = 16.sp,
                        color = Color(0xFF0F172A)
                    )
                    Text(
                        text = "Status: ${s.currentStatus}${s.statusText?.let { " ($it)" } ?: ""} • Freshness: ${s.dataFreshness}",
                        fontSize = 12.sp,
                        color = Color(0xFF0369A1),
                        fontWeight = FontWeight.SemiBold
                    )
                    if (s.isStale) {
                        Text(
                            text = "Stale Cached Telemetry (${s.unavailableReason ?: "throttled"}) — may no longer reflect actual position.",
                            fontSize = 11.sp,
                            color = Color(0xFF92400E)
                        )
                    }
                    if (s.cancellationMessage != null || s.diversionDetails != null) {
                        Text(
                            text = s.cancellationMessage ?: s.diversionDetails!!,
                            fontSize = 12.sp,
                            color = Color(0xFFBE123C),
                            fontWeight = FontWeight.Medium
                        )
                    }
                    Text(
                        text = "Last Reported: ${s.lastReportedStationName ?: "Unavailable"}",
                        fontSize = 12.sp,
                        color = Color(0xFF334155)
                    )
                    Text(
                        text = "Next Station: ${s.nextStationName ?: "Unavailable"}${s.platformNumber?.let { " [PF $it]" } ?: ""}",
                        fontSize = 12.sp,
                        color = Color(0xFF334155)
                    )
                    Text(
                        text = "Delay: ${s.currentDelayMinutes?.let { if (it > 0) "+$it min" else "On Time (0 min)" } ?: "Unavailable"}",
                        fontSize = 12.sp,
                        color = Color(0xFF334155)
                    )
                }
            }
        } else if (liveError != null) {
            val err = liveError!!
            Card(
                colors = CardDefaults.cardColors(containerColor = Color(0xFFFFFBEB)),
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Live Telemetry Unavailable (${err.reason})",
                        fontWeight = FontWeight.Bold,
                        fontSize = 14.sp,
                        color = Color(0xFF92400E)
                    )
                    Text(text = err.message, fontSize = 12.sp, color = Color(0xFF78350F))
                    err.retryAfterSeconds?.let {
                        Text(text = "Retry available in ${it}s.", fontSize = 11.sp, color = Color(0xFF92400E))
                    }
                }
            }
        }

        if (routeSummary != null && routeSummary!!.isHistoricalArchival) {
            Spacer(modifier = Modifier.height(12.dp))
            Card(
                colors = CardDefaults.cardColors(containerColor = Color(0xFFFEF3C7)),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = "Historical 2017 Archival Route Disclaimer (${routeSummary!!.datasetVersion ?: "OGD-2017"}): static archival timetable only — not live telemetry or verified current schedule.",
                    fontSize = 11.sp,
                    color = Color(0xFF92400E),
                    modifier = Modifier.padding(14.dp)
                )
            }
        }
    }
}
