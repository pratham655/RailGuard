package com.railguard.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import com.railguard.android.ui.dashboard.DashboardScreen
import com.railguard.android.ui.discovery.TrainDiscoveryScreen
import com.railguard.android.ui.emergency.EmergencyScreen
import com.railguard.android.ui.voice.VoiceScreen
import com.railguard.android.ui.train3d.Train3DExplorerScreen
import com.railguard.android.ui.navigation.Screen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            RailGuardTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = Color(0xFF090D16)
                ) {
                    var currentScreen by remember { mutableStateOf<Screen>(Screen.Dashboard) }

                    when (currentScreen) {
                        is Screen.Dashboard -> {
                            DashboardScreen(
                                onNavigateToDiscovery = { currentScreen = Screen.TrainDiscovery },
                                onNavigateToEmergency = { currentScreen = Screen.Emergency },
                                onNavigateToVoice = { currentScreen = Screen.Voice },
                                onNavigateTo3D = { currentScreen = Screen.Train3D }
                            )
                        }
                        is Screen.TrainDiscovery -> {
                            TrainDiscoveryScreen(
                                onTrainSelected = { _ ->
                                    currentScreen = Screen.Dashboard
                                },
                                onBack = { currentScreen = Screen.Dashboard }
                            )
                        }
                        is Screen.Emergency -> {
                            EmergencyScreen(
                                onBack = { currentScreen = Screen.Dashboard }
                            )
                        }
                        is Screen.Voice -> {
                            VoiceScreen(
                                onBack = { currentScreen = Screen.Dashboard }
                            )
                        }
                        is Screen.Train3D -> {
                            Train3DExplorerScreen(
                                bookedCoach = "B4",
                                bookedBerth = 34,
                                onBack = { currentScreen = Screen.Dashboard }
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun RailGuardTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(
            background = Color(0xFF090D16),
            surface = Color(0xFF111827),
            primary = Color(0xFF2563EB)
        ),
        content = content
    )
}
