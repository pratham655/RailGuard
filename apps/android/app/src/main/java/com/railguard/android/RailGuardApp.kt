package com.railguard.android

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

class RailGuardApp : Application() {

    override fun onCreate() {
        super.onCreate()
        createNotificationChannels()
    }

    private fun createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val guardianChannel = NotificationChannel(
                GUARDIAN_CHANNEL_ID,
                "Smart Journey Guardian Alerts",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Critical destination arrival wake-up alarms and station geofencing warnings"
                enableVibration(true)
                vibrationPattern = longArrayOf(0, 1000, 500, 1000, 500, 1500)
            }

            val trackingChannel = NotificationChannel(
                TRACKING_CHANNEL_ID,
                "Live Journey Tracking",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "Ongoing foreground train journey status and next station countdown"
            }

            val notificationManager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            notificationManager.createNotificationChannel(guardianChannel)
            notificationManager.createNotificationChannel(trackingChannel)
        }
    }

    companion object {
        const val GUARDIAN_CHANNEL_ID = "railguard_guardian_channel"
        const val TRACKING_CHANNEL_ID = "railguard_tracking_channel"
    }
}
