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
 * Fires vibration, sound and high-priority notification heads-up display.
 */
class JourneyAlarmReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        val journeyId = intent.getStringExtra(AlarmScheduler.EXTRA_JOURNEY_ID) ?: return
        val stage = intent.getStringExtra(AlarmScheduler.EXTRA_STAGE) ?: "Destination Arrival"

        val notificationManager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        val notification = NotificationCompat.Builder(context, RailGuardApp.GUARDIAN_CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
            .setContentTitle("RailGuard: Approaching Destination!")
            .setContentText("Stage: $stage. Please prepare your luggage and verify your berth.")
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setAutoCancel(true)
            .build()

        notificationManager.notify(journeyId.hashCode(), notification)
    }
}
