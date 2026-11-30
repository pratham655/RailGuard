package com.railguard.android.core.alarm

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build

/**
 * Deterministic Alarm Scheduler for RailGuard Journey Guardian.
 *
 * Uses AlarmManager.setAlarmClock to guarantee execution through Android Doze mode
 * without relying on network or remote cloud messaging.
 */
class AlarmScheduler(private val context: Context) {

    private val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager

    fun scheduleGuardianAlarm(
        journeyId: String,
        stage: String,
        triggerTimeEpochMillis: Long
    ) {
        val intent = Intent(context, JourneyAlarmReceiver::class.java).apply {
            putExtra(EXTRA_JOURNEY_ID, journeyId)
            putExtra(EXTRA_STAGE, stage)
        }

        val requestCode = (journeyId.hashCode() + stage.hashCode())
        val pendingIntent = PendingIntent.getBroadcast(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val alarmClockInfo = AlarmManager.AlarmClockInfo(triggerTimeEpochMillis, pendingIntent)
        alarmManager.setAlarmClock(alarmClockInfo, pendingIntent)
    }

    fun cancelGuardianAlarm(journeyId: String, stage: String) {
        val intent = Intent(context, JourneyAlarmReceiver::class.java)
        val requestCode = (journeyId.hashCode() + stage.hashCode())
        val pendingIntent = PendingIntent.getBroadcast(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_NO_CREATE or PendingIntent.FLAG_IMMUTABLE
        )
        if (pendingIntent != null) {
            alarmManager.cancel(pendingIntent)
            pendingIntent.cancel()
        }
    }

    companion object {
        const val EXTRA_JOURNEY_ID = "extra_journey_id"
        const val EXTRA_STAGE = "extra_stage"
    }
}
