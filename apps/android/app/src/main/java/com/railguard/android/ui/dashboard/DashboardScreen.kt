package com.railguard.android.ui.dashboard

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.railguard.android.core.alarm.BackgroundRestrictionStatus
import com.railguard.android.data.model.AuthState

@Composable
fun DashboardScreen(
    authState: AuthState = AuthState.Guest,
    activeJourneyCount: Int = 0,
    hasNotificationPermission: Boolean = true,
    canScheduleExactAlarms: Boolean = true,
    backgroundRestrictionStatus: BackgroundRestrictionStatus? = null,
    onRequestNotificationPermission: () -> Unit = {},
    onOpenExactAlarmSettings: () -> Unit = {},
    onOpenBatterySettings: () -> Unit = {},
    onNavigateToDiscovery: () -> Unit,
    onNavigateToLiveTracking: () -> Unit = {},
    onNavigateToDestinations: () -> Unit = {},
    onNavigateToEmergency: () -> Unit,
    onNavigateToVoice: () -> Unit,
    onNavigateTo3D: () -> Unit,
    onNavigateToAccount: () -> Unit = {}
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFFF8FAFC))
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        // App Header
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text(
                    text = "RailGuard",
                    fontSize = 22.sp,
                    fontWeight = FontWeight.Black,
                    color = Color(0xFF0F172A)
                )
                Text(
                    text = if (authState is AuthState.Authenticated) {
                        "Welcome back, ${authState.profile.displayName}"
                    } else {
                        "Railway Travel Intelligence • Guest Browsing"
                    },
                    fontSize = 11.sp,
                    color = Color(0xFF64748B)
                )
            }

            TextButton(onClick = onNavigateToAccount) {
                Surface(
                    color = if (authState is AuthState.Authenticated) Color(0xFFCCFBF1) else Color(0xFFE0F2FE),
                    shape = RoundedCornerShape(20.dp)
                ) {
                    Text(
                        text = if (authState is AuthState.Authenticated) {
                            authState.profile.displayName.substringBefore(" ")
                        } else {
                            "Sign In"
                        },
                        color = if (authState is AuthState.Authenticated) Color(0xFF0F766E) else Color(0xFF0369A1),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                    )
                }
            }
        }

        Spacer(modifier = Modifier.height(16.dp))

        // Inviting Hero Card
        Card(
            colors = CardDefaults.cardColors(containerColor = Color(0xFF0284C7)),
            shape = RoundedCornerShape(18.dp),
            elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(18.dp)) {
                Text(
                    text = "JOURNEY GUARDIAN",
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFFE0F2FE)
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = if (authState is AuthState.Authenticated) {
                        "Sync Active Across Devices"
                    } else {
                        "Explore Trains & Plan Safely"
                    },
                    fontWeight = FontWeight.ExtraBold,
                    fontSize = 18.sp,
                    color = Color.White
                )
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    text = "Search Indian Railways trains, explore station facilities & attractions, or arm offline wake-up alerts via AlarmManager.",
                    fontSize = 12.sp,
                    color = Color(0xFFE0F2FE)
                )
            }
        }

        Spacer(modifier = Modifier.height(14.dp))

        // Deterministic Alarm Readiness Card
        Card(
            colors = CardDefaults.cardColors(containerColor = Color.White),
            shape = RoundedCornerShape(16.dp),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = "Offline-Resilient Destination Alerts ($activeJourneyCount armed)",
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFF0F172A),
                    fontSize = 14.sp
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = if (canScheduleExactAlarms) {
                        "Exact AlarmClock reminders (45m, 20m, 10m, 5m) are enabled and survive Doze mode."
                    } else {
                        "Exact alarm permission is unavailable; using inexact RTC_WAKEUP fallback alarms which Android may defer during Doze."
                    },
                    color = Color(0xFF64748B),
                    fontSize = 12.sp
                )
                if (!hasNotificationPermission) {
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Android 13+ notification permission is denied. Wake-up alerts cannot be shown until granted.",
                        color = Color(0xFFBE123C),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    TextButton(onClick = onRequestNotificationPermission) {
                        Text("Allow Notifications", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    }
                }
                if (!canScheduleExactAlarms) {
                    TextButton(onClick = onOpenExactAlarmSettings) {
                        Text("Review Exact Alarm Settings", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    }
                }
                if (backgroundRestrictionStatus != null && backgroundRestrictionStatus.guidanceMessage.isNotBlank()) {
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        text = backgroundRestrictionStatus.guidanceMessage,
                        color = Color(0xFF475569),
                        fontSize = 11.sp
                    )
                    if (!backgroundRestrictionStatus.isIgnoringBatteryOptimizations || backgroundRestrictionStatus.isBackgroundRestricted) {
                        TextButton(onClick = onOpenBatterySettings) {
                            Text("Battery Optimization Settings (Optional)", fontSize = 11.sp)
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(18.dp))

        Button(
            onClick = onNavigateToDiscovery,
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0284C7)),
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth().height(48.dp)
        ) {
            Text("Discover Trains & Plan Journey", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color.White)
        }

        Spacer(modifier = Modifier.height(10.dp))

        Button(
            onClick = onNavigateToLiveTracking,
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0369A1)),
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth().height(48.dp)
        ) {
            Text("Live Train Tracking", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color.White)
        }

        Spacer(modifier = Modifier.height(10.dp))

        Button(
            onClick = onNavigateToDestinations,
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFF97316)),
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth().height(48.dp)
        ) {
            Text("Explore Destinations & Attractions", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color.White)
        }

        Spacer(modifier = Modifier.height(10.dp))

        Button(
            onClick = onNavigateToVoice,
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0D9488)),
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth().height(48.dp)
        ) {
            Text("Multilingual Voice Assistant", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color.White)
        }

        Spacer(modifier = Modifier.height(10.dp))

        Button(
            onClick = onNavigateTo3D,
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF334155)),
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth().height(48.dp)
        ) {
            Text("Schematic 3D Coach Explorer", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color.White)
        }

        Spacer(modifier = Modifier.height(10.dp))

        OutlinedButton(
            onClick = onNavigateToEmergency,
            colors = ButtonDefaults.outlinedButtonColors(contentColor = Color(0xFFE11D48)),
            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFE11D48)),
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth().height(48.dp)
        ) {
            Text("Emergency & Safety Helplines (139 / 112)", fontWeight = FontWeight.Bold, fontSize = 14.sp)
        }
    }
}
