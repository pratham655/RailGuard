package com.railguard.android.core.alarm

import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import com.railguard.android.RailGuardApp

/**
 * Executes safety-critical journey wake-up alarms.
 *
 * Checks Android 13+ POST_NOTIFICATIONS runtime permission and assigns distinct
 * notification IDs per (journeyId, stage) so reminder stages never overwrite each other.
 */
class JourneyAlarmReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        val journeyId = intent.getStringExtra(AlarmScheduler.EXTRA_JOURNEY_ID) ?: return
        val stage = intent.getStringExtra(AlarmScheduler.EXTRA_STAGE) ?: "Destination Arrival"

        if (!PermissionAndBatteryHelper.hasPostNotificationsPermission(context)) {
            return
        }

        val stageLabel = ReminderStage.fromKey(stage)?.displayTitle ?: stage
        val notificationManager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return

        val notification = NotificationCompat.Builder(context, RailGuardApp.GUARDIAN_CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
            .setContentTitle("RailGuard: Approaching Destination!")
            .setContentText("Stage: $stageLabel. Please prepare your luggage and verify your berth.")
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setAutoCancel(true)
            .build()

        val notificationId = JourneyTimeCalculator.notificationIdFor(journeyId, stage)
        try {
            notificationManager.notify(notificationId, notification)
        } catch (_: SecurityException) {
            // Permission revoked concurrently
        }
    }
}
