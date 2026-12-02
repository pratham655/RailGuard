package com.railguard.android

import android.Manifest
import android.app.AlarmManager
import android.app.Application
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.os.Build
import com.railguard.android.core.alarm.AlarmScheduler
import com.railguard.android.core.alarm.JourneyAlarmReceiver
import com.railguard.android.core.alarm.JourneyTimeCalculator
import com.railguard.android.core.alarm.PermissionAndBatteryHelper
import com.railguard.android.core.alarm.ReminderStage
import com.railguard.android.data.local.dao.JourneyDao
import com.railguard.android.data.local.entity.JourneyEntity
import com.railguard.android.data.repository.JourneyRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowAlarmManager
import java.util.concurrent.TimeUnit

private class FakeJourneyDao : JourneyDao {
    val store = linkedMapOf<String, JourneyEntity>()

    override suspend fun insertJourney(journey: JourneyEntity) {
        store[journey.journeyId] = journey
    }

    override fun getActiveJourneys(): Flow<List<JourneyEntity>> {
        return flowOf(store.values.filter { !it.isCompleted && !it.isCancelled })
    }

    override suspend fun getEligibleJourneysForAlarmRecovery(): List<JourneyEntity> {
        return store.values.filter { !it.isCompleted && !it.isCancelled && it.isAlarmArmed }
    }

    override suspend fun getJourneyById(journeyId: String): JourneyEntity? = store[journeyId]

    override suspend fun markJourneyCompleted(journeyId: String) {
        store[journeyId]?.let { store[journeyId] = it.copy(isCompleted = true, isAlarmArmed = false) }
    }

    override suspend fun markJourneyCancelled(journeyId: String) {
        store[journeyId]?.let { store[journeyId] = it.copy(isCancelled = true, isAlarmArmed = false) }
    }

    override suspend fun updateEstimatedArrival(journeyId: String, estimatedArrivalEpochMillis: Long) {
        store[journeyId]?.let { store[journeyId] = it.copy(estimatedArrivalEpochMillis = estimatedArrivalEpochMillis) }
    }

    override suspend fun deleteJourney(journey: JourneyEntity) {
        store.remove(journey.journeyId)
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
class JourneyGuardianLifecycleTest {

    @Test
    fun post_notifications_permission_granted_and_denied() {
        val app = RuntimeEnvironment.getApplication()
        val shadowApp = shadowOf(app as Application)

        shadowApp.denyPermissions(Manifest.permission.POST_NOTIFICATIONS)
        assertFalse(PermissionAndBatteryHelper.hasPostNotificationsPermission(app))

        // Receiver must silently skip notify when POST_NOTIFICATIONS is denied
        val receiver = JourneyAlarmReceiver()
        val intent = Intent(app, JourneyAlarmReceiver::class.java).apply {
            putExtra(AlarmScheduler.EXTRA_JOURNEY_ID, "jrn_perm")
            putExtra(AlarmScheduler.EXTRA_STAGE, "45m")
        }
        receiver.onReceive(app, intent)
        val nm = app.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        assertEquals(0, shadowOf(nm).allNotifications.size)

        // When granted, distinct notifications are posted for each reminder stage
        shadowApp.grantPermissions(Manifest.permission.POST_NOTIFICATIONS)
        assertTrue(PermissionAndBatteryHelper.hasPostNotificationsPermission(app))
        receiver.onReceive(app, intent)
        receiver.onReceive(
            app,
            Intent(app, JourneyAlarmReceiver::class.java).apply {
                putExtra(AlarmScheduler.EXTRA_JOURNEY_ID, "jrn_perm")
                putExtra(AlarmScheduler.EXTRA_STAGE, "20m")
            }
        )
        assertEquals(2, shadowOf(nm).allNotifications.size)
    }

    @Test
    fun exact_alarm_unavailable_falls_back_to_inexact_and_prevents_duplicates() {
        val app = RuntimeEnvironment.getApplication()
        val alarmManager = app.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val shadowAlarmManager = shadowOf(alarmManager)

        val now = System.currentTimeMillis()
        val futureEta = now + TimeUnit.HOURS.toMillis(2)
        val journey = JourneyEntity(
            journeyId = "jrn_exact_fallback",
            trainNumber = "20607",
            trainName = "Vande Bharat",
            originStationCode = "MAS",
            destinationStationCode = "MYS",
            journeyDate = "2026-12-02",
            scheduledArrivalEpochMillis = futureEta,
            estimatedArrivalEpochMillis = futureEta,
            isAlarmArmed = true,
            coach = "C1",
            berth = "12",
            pnrNumber = null
        )

        // Exact alarm denied -> falls back to inexact setAndAllowWhileIdle
        ShadowAlarmManager.setCanScheduleExactAlarms(false)
        val scheduler = AlarmScheduler(app)
        val fallbackResult = scheduler.scheduleGuardianAlarmsForJourney(journey, now)
        assertTrue(fallbackResult.fallbackToInexact)
        assertFalse(fallbackResult.usedExactAlarms)
        assertEquals(4, fallbackResult.scheduledStages.size)
        assertEquals(4, shadowAlarmManager.scheduledAlarms.size)

        // Repeated scheduling with same journeyId + stages must update in-place without duplicates
        val repeatedResult = scheduler.scheduleGuardianAlarmsForJourney(journey, now)
        assertEquals(4, repeatedResult.scheduledStages.size)
        assertEquals(4, shadowAlarmManager.scheduledAlarms.size)
    }

    @Test
    fun repository_lifecycle_schedules_updates_cancels_and_recovers_eligible_only() = runTest {
        val app = RuntimeEnvironment.getApplication()
        val alarmManager = app.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val shadowAlarmManager = shadowOf(alarmManager)
        ShadowAlarmManager.setCanScheduleExactAlarms(true)

        val dao = FakeJourneyDao()
        val scheduler = AlarmScheduler(app)
        val repo = JourneyRepository(dao, scheduler)

        val now = System.currentTimeMillis()
        val activeEta = now + TimeUnit.HOURS.toMillis(3)
        val activeJourney = repo.createLocalJourney(
            trainNumber = "12951",
            trainName = "Rajdhani",
            boardingStation = "MMCT",
            destinationStation = "NDLS",
            scheduledArrivalEpochMillis = activeEta,
            coach = "B4",
            berth = "34",
            pnr = null,
            journeyDateIst = JourneyTimeCalculator.currentIstDateString()
        )
        assertEquals(4, shadowAlarmManager.scheduledAlarms.size)

        // Update ETA -> reschedules in-place without duplicates
        repo.updateJourneyEstimatedArrival(activeJourney.journeyId, activeEta + TimeUnit.MINUTES.toMillis(30))
        assertEquals(4, shadowAlarmManager.scheduledAlarms.size)

        // Create a cancelled and an expired journey in DAO
        val cancelled = repo.createLocalJourney(
            trainNumber = "12002",
            trainName = "Shatabdi",
            boardingStation = "NDLS",
            destinationStation = "BPL",
            scheduledArrivalEpochMillis = activeEta,
            coach = null,
            berth = null,
            pnr = null
        )
        repo.cancelJourney(cancelled.journeyId)

        dao.insertJourney(
            JourneyEntity(
                journeyId = "jrn_expired",
                trainNumber = "00107",
                trainName = "Expired",
                originStationCode = "SWV",
                destinationStationCode = "MAO",
                journeyDate = "2026-12-01",
                scheduledArrivalEpochMillis = now - TimeUnit.HOURS.toMillis(1),
                estimatedArrivalEpochMillis = now - TimeUnit.HOURS.toMillis(1),
                isAlarmArmed = true,
                coach = null,
                berth = null,
                pnrNumber = null
            )
        )

        // Clear AlarmManager to simulate reboot, then recover eligible journeys
        shadowAlarmManager.scheduledAlarms.clear()
        val recoveredCount = repo.rescheduleAllEligibleAlarms(now)
        assertEquals(1, recoveredCount)
        assertEquals(ReminderStage.entries.size, shadowAlarmManager.scheduledAlarms.size)
    }
}
