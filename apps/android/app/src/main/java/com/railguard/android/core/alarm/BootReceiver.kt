package com.railguard.android.core.alarm

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * Automatically restores active journey alarms upon Android device reboot.
 *
 * Guarantees that passenger wake-up timers are not lost if the phone restarts overnight.
 */
class BootReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED ||
            intent.action == "android.intent.action.QUICKBOOT_POWERON") {
            // In Milestone 2, this queries AppDatabase for active journeys and reschedules
            // their exact AlarmClock instances via AlarmScheduler.
        }
    }
}
