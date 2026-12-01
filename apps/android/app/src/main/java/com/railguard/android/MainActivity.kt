package com.railguard.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import com.railguard.android.core.auth.SecureTokenStorage
import com.railguard.android.data.repository.AuthRepository
import com.railguard.android.ui.account.AccountScreen
import com.railguard.android.ui.dashboard.DashboardScreen
import com.railguard.android.ui.destinations.DestinationScreen
import com.railguard.android.ui.discovery.TrainDiscoveryScreen
import com.railguard.android.ui.emergency.EmergencyScreen
import com.railguard.android.ui.voice.VoiceScreen
import com.railguard.android.ui.train3d.Train3DExplorerScreen
import com.railguard.android.ui.navigation.Screen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val tokenStorage = SecureTokenStorage(applicationContext)
        val authRepository = AuthRepository(tokenStorage)

        setContent {
            RailGuardTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = Color(0xFFF8FAFC)
                ) {
                    var currentScreen by remember { mutableStateOf<Screen>(Screen.Dashboard) }
                    val authState by authRepository.authState.collectAsState()

                    when (currentScreen) {
                        is Screen.Dashboard -> {
                            DashboardScreen(
                                authState = authState,
                                onNavigateToDiscovery = { currentScreen = Screen.TrainDiscovery },
                                onNavigateToDestinations = { currentScreen = Screen.Destinations },
                                onNavigateToEmergency = { currentScreen = Screen.Emergency },
                                onNavigateToVoice = { currentScreen = Screen.Voice },
                                onNavigateTo3D = { currentScreen = Screen.Train3D },
                                onNavigateToAccount = { currentScreen = Screen.Account }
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
                        is Screen.Destinations -> {
                            DestinationScreen(
                                onExploreTrainTo = { _ -> currentScreen = Screen.TrainDiscovery },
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
                        is Screen.Account -> {
                            AccountScreen(
                                authRepository = authRepository,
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
        colorScheme = lightColorScheme(
            background = Color(0xFFF8FAFC),
            surface = Color(0xFFFFFFFF),
            primary = Color(0xFF0284C7),
            secondary = Color(0xFF0D9488),
            onBackground = Color(0xFF0F172A),
            onSurface = Color(0xFF0F172A),
            onPrimary = Color.White
        ),
        content = content
    )
}
