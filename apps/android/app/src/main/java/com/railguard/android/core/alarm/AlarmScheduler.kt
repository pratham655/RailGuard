package com.railguard.android.core.alarm

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import com.railguard.android.data.local.entity.JourneyEntity

data class AlarmScheduleResult(
    val scheduledStages: List<String>,
    val usedExactAlarms: Boolean,
    val fallbackToInexact: Boolean,
    val skippedReason: String? = null
)

/**
 * Deterministic Alarm Scheduler for RailGuard Journey Guardian.
 *
 * Uses AlarmManager.setAlarmClock when exact alarms are permitted, with automatic
 * SecurityException / permission-denied fallback to setAndAllowWhileIdle.
 * Deterministic request codes and FLAG_UPDATE_CURRENT prevent duplicate alarms.
 */
class AlarmScheduler(private val context: Context) {

    private val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager

    fun scheduleGuardianAlarmsForJourney(
        journey: JourneyEntity,
        nowEpochMillis: Long = System.currentTimeMillis()
    ): AlarmScheduleResult {
        val eligibleTriggers = JourneyTimeCalculator.calculateEligibleStageTriggers(journey, nowEpochMillis)

        // Cancel any stage that is no longer eligible (expired, disabled, cancelled, or shifted)
        for (stage in ReminderStage.entries) {
            if (!eligibleTriggers.containsKey(stage)) {
                cancelGuardianAlarm(journey.journeyId, stage.key)
            }
        }

        if (eligibleTriggers.isEmpty()) {
            val reason = when {
                journey.isCancelled -> "Journey cancelled"
                journey.isCompleted -> "Journey completed"
                !journey.isAlarmArmed -> "Alarms disarmed"
                journey.estimatedArrivalEpochMillis <= nowEpochMillis -> "Journey already expired"
                else -> "All enabled reminder windows have already passed"
            }
            return AlarmScheduleResult(
                scheduledStages = emptyList(),
                usedExactAlarms = false,
                fallbackToInexact = false,
                skippedReason = reason
            )
        }

        var usedExact = false
        var usedInexact = false
        val scheduled = mutableListOf<String>()

        for ((stage, triggerEpochMillis) in eligibleTriggers) {
            val exactResult = scheduleGuardianAlarm(journey.journeyId, stage.key, triggerEpochMillis)
            if (exactResult) {
                usedExact = true
            } else {
                usedInexact = true
            }
            scheduled.add(stage.key)
        }

        return AlarmScheduleResult(
            scheduledStages = scheduled,
            usedExactAlarms = usedExact,
            fallbackToInexact = usedInexact
        )
    }

    /**
     * Schedules (or updates in-place via FLAG_UPDATE_CURRENT) a single reminder stage.
     * Returns true if exact AlarmClock scheduling succeeded, false if it fell back to inexact.
     */
    fun scheduleGuardianAlarm(
        journeyId: String,
        stage: String,
        triggerTimeEpochMillis: Long
    ): Boolean {
        val intent = Intent(context, JourneyAlarmReceiver::class.java).apply {
            putExtra(EXTRA_JOURNEY_ID, journeyId)
            putExtra(EXTRA_STAGE, stage)
        }

        val requestCode = JourneyTimeCalculator.requestCodeFor(journeyId, stage)
        val pendingIntent = PendingIntent.getBroadcast(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val canUseExact = PermissionAndBatteryHelper.canScheduleExactAlarms(context)
        if (canUseExact) {
            try {
                val alarmClockInfo = AlarmManager.AlarmClockInfo(triggerTimeEpochMillis, pendingIntent)
                alarmManager.setAlarmClock(alarmClockInfo, pendingIntent)
                return true
            } catch (_: SecurityException) {
                // Fall through to inexact fallback when exact alarm permission is revoked at runtime
            }
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            alarmManager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerTimeEpochMillis, pendingIntent)
        } else {
            alarmManager.set(AlarmManager.RTC_WAKEUP, triggerTimeEpochMillis, pendingIntent)
        }
        return false
    }

    fun cancelAllAlarmsForJourney(journeyId: String) {
        for (stage in ReminderStage.entries) {
            cancelGuardianAlarm(journeyId, stage.key)
        }
    }

    fun cancelGuardianAlarm(journeyId: String, stage: String) {
        val intent = Intent(context, JourneyAlarmReceiver::class.java)
        val requestCode = JourneyTimeCalculator.requestCodeFor(journeyId, stage)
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
