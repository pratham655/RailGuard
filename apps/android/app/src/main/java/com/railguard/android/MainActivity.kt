package com.railguard.android

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import com.railguard.android.core.alarm.AlarmScheduler
import com.railguard.android.core.alarm.BackgroundRestrictionStatus
import com.railguard.android.core.alarm.PermissionAndBatteryHelper
import com.railguard.android.core.auth.SecureTokenStorage
import com.railguard.android.data.local.AppDatabase
import com.railguard.android.data.remote.RailGuardApiClient
import com.railguard.android.data.repository.AuthRepository
import com.railguard.android.data.repository.JourneyRepository
import com.railguard.android.ui.account.AccountScreen
import com.railguard.android.ui.dashboard.DashboardScreen
import com.railguard.android.ui.destinations.DestinationScreen
import com.railguard.android.ui.discovery.TrainDiscoveryScreen
import com.railguard.android.ui.emergency.EmergencyScreen
import com.railguard.android.ui.navigation.Screen
import com.railguard.android.ui.tracking.LiveTrackingScreen
import com.railguard.android.ui.train3d.Train3DExplorerScreen
import com.railguard.android.ui.voice.VoiceScreen

class MainActivity : ComponentActivity() {

    private var hasNotificationPermissionState by mutableStateOf(true)
    private var canScheduleExactAlarmsState by mutableStateOf(true)
    private var backgroundStatusState by mutableStateOf(
        BackgroundRestrictionStatus(
            isIgnoringBatteryOptimizations = true,
            isBackgroundRestricted = false,
            guidanceMessage = ""
        )
    )

    private val notificationPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            hasNotificationPermissionState = granted ||
                PermissionAndBatteryHelper.hasPostNotificationsPermission(this)
        }

    private fun refreshGuardianSystemStatus() {
        hasNotificationPermissionState = PermissionAndBatteryHelper.hasPostNotificationsPermission(this)
        canScheduleExactAlarmsState = PermissionAndBatteryHelper.canScheduleExactAlarms(this)
        backgroundStatusState = PermissionAndBatteryHelper.checkBackgroundRestrictions(this)
    }

    private fun requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            !PermissionAndBatteryHelper.hasPostNotificationsPermission(this)
        ) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    override fun onResume() {
        super.onResume()
        refreshGuardianSystemStatus()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        refreshGuardianSystemStatus()
        requestNotificationPermissionIfNeeded()

        val tokenStorage = SecureTokenStorage(applicationContext)
        val authRepository = AuthRepository(tokenStorage)
        val database = AppDatabase.getInstance(applicationContext)
        val alarmScheduler = AlarmScheduler(applicationContext)
        val journeyRepository = JourneyRepository(database.journeyDao(), alarmScheduler)
        val apiClient = RailGuardApiClient(tokenProvider = { tokenStorage.getToken() })

        setContent {
            RailGuardTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = Color(0xFFF8FAFC)
                ) {
                    var currentScreen by remember { mutableStateOf<Screen>(Screen.Dashboard) }
                    var selectedTrainNumber by remember { mutableStateOf("12951") }
                    val authState by authRepository.authState.collectAsState()
                    val activeJourneys by journeyRepository.activeJourneys.collectAsState(initial = emptyList())

                    when (currentScreen) {
                        is Screen.Dashboard -> {
                            DashboardScreen(
                                authState = authState,
                                activeJourneyCount = activeJourneys.size,
                                hasNotificationPermission = hasNotificationPermissionState,
                                canScheduleExactAlarms = canScheduleExactAlarmsState,
                                backgroundRestrictionStatus = backgroundStatusState,
                                onRequestNotificationPermission = { requestNotificationPermissionIfNeeded() },
                                onOpenExactAlarmSettings = {
                                    PermissionAndBatteryHelper.buildExactAlarmSettingsIntent(this@MainActivity)?.let {
                                        startActivity(it)
                                    }
                                },
                                onOpenBatterySettings = {
                                    startActivity(
                                        PermissionAndBatteryHelper.buildBatteryOptimizationSettingsIntent(
                                            this@MainActivity
                                        )
                                    )
                                },
                                onNavigateToDiscovery = { currentScreen = Screen.TrainDiscovery },
                                onNavigateToLiveTracking = { currentScreen = Screen.LiveTracking },
                                onNavigateToDestinations = { currentScreen = Screen.Destinations },
                                onNavigateToEmergency = { currentScreen = Screen.Emergency },
                                onNavigateToVoice = { currentScreen = Screen.Voice },
                                onNavigateTo3D = { currentScreen = Screen.Train3D },
                                onNavigateToAccount = { currentScreen = Screen.Account }
                            )
                        }
                        is Screen.TrainDiscovery -> {
                            TrainDiscoveryScreen(
                                apiClient = apiClient,
                                onTrainSelected = { train ->
                                    selectedTrainNumber = train.trainNumber
                                    currentScreen = Screen.LiveTracking
                                },
                                onBack = { currentScreen = Screen.Dashboard }
                            )
                        }
                        is Screen.LiveTracking -> {
                            LiveTrackingScreen(
                                apiClient = apiClient,
                                initialTrainNumber = selectedTrainNumber,
                                onBack = { currentScreen = Screen.Dashboard }
                            )
                        }
                        is Screen.Destinations -> {
                            DestinationScreen(
                                apiClient = apiClient,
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
            error = Color(0xFFE11D48)
        ),
        content = content
    )
}
