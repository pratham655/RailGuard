package com.railguard.android.core.alarm

import android.Manifest
import android.app.ActivityManager
import android.app.AlarmManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import androidx.core.content.ContextCompat

data class BackgroundRestrictionStatus(
    val isIgnoringBatteryOptimizations: Boolean,
    val isBackgroundRestricted: Boolean,
    val guidanceMessage: String
)

object PermissionAndBatteryHelper {

    fun hasPostNotificationsPermission(context: Context): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            return true
        }
        return ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED
    }

    fun canScheduleExactAlarms(context: Context): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) {
            return true
        }
        val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as? AlarmManager ?: return false
        return alarmManager.canScheduleExactAlarms()
    }

    fun checkBackgroundRestrictions(context: Context): BackgroundRestrictionStatus {
        val powerManager = context.getSystemService(Context.POWER_SERVICE) as? PowerManager
        val ignoringOptimizations = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && powerManager != null) {
            powerManager.isIgnoringBatteryOptimizations(context.packageName)
        } else {
            true
        }

        val activityManager = context.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager
        val backgroundRestricted = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P && activityManager != null) {
            activityManager.isBackgroundRestricted
        } else {
            false
        }

        val guidance = when {
            backgroundRestricted ->
                "Background execution is restricted in Android Battery settings. Scheduled alarms may be delayed or skipped unless you allow background activity."
            !ignoringOptimizations ->
                "Standard battery optimization is active. Exact AlarmClock reminders still wake the device, though background telemetry refreshes and inexact fallback alarms may be deferred during Doze."
            else ->
                "Battery optimization is unrestricted for RailGuard; wake-up alerts and background refreshes can run normally."
        }

        return BackgroundRestrictionStatus(
            isIgnoringBatteryOptimizations = ignoringOptimizations,
            isBackgroundRestricted = backgroundRestricted,
            guidanceMessage = guidance
        )
    }

    fun buildBatteryOptimizationSettingsIntent(context: Context): Intent {
        return Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
    }

    fun buildExactAlarmSettingsIntent(context: Context): Intent? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return null
        return Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM).apply {
            data = Uri.parse("package:${context.packageName}")
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
    }
}
