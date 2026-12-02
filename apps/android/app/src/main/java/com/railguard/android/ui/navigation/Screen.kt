package com.railguard.android.ui.navigation

sealed class Screen(val route: String) {
    object Dashboard : Screen("dashboard")
    object TrainDiscovery : Screen("train_discovery")
    object LiveTracking : Screen("live_tracking")
    object Destinations : Screen("destinations")
    object Emergency : Screen("emergency")
    object Voice : Screen("voice")
    object Train3D : Screen("train_3d")
    object Account : Screen("account")
}
