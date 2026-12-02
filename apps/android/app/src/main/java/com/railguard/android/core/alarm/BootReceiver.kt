package com.railguard.android.core.alarm

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.railguard.android.data.local.AppDatabase
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * Automatically restores eligible active journey alarms upon Android device reboot.
 *
 * Filters out expired, cancelled, and completed journeys before rescheduling pending alarms.
 */
class BootReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        val action = intent.action ?: return
        val isSupportedBootAction =
            action == Intent.ACTION_BOOT_COMPLETED ||
                action == "android.intent.action.QUICKBOOT_POWERON" ||
                action == "com.htc.intent.action.QUICKBOOT_POWERON"
        if (!isSupportedBootAction) return

        val pendingResult = goAsync()
        val appContext = context.applicationContext
        CoroutineScope(SupervisorJob() + Dispatchers.IO).launch {
            try {
                val dao = AppDatabase.getInstance(appContext).journeyDao()
                val scheduler = AlarmScheduler(appContext)
                val nowMillis = System.currentTimeMillis()
                val eligibleJourneys = dao.getEligibleJourneysForAlarmRecovery()
                for (journey in eligibleJourneys) {
                    scheduler.scheduleGuardianAlarmsForJourney(journey, nowMillis)
                }
            } finally {
                pendingResult.finish()
            }
        }
    }
}
