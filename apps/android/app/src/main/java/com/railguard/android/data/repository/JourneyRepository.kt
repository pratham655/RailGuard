package com.railguard.android.data.repository

import com.railguard.android.core.alarm.AlarmScheduleResult
import com.railguard.android.core.alarm.AlarmScheduler
import com.railguard.android.core.alarm.JourneyTimeCalculator
import com.railguard.android.data.local.dao.JourneyDao
import com.railguard.android.data.local.entity.JourneyEntity
import com.railguard.android.data.remote.RailGuardApiClient
import kotlinx.coroutines.flow.Flow
import java.time.Instant
import java.util.UUID

class JourneyRepository(
    private val journeyDao: JourneyDao,
    private val alarmScheduler: AlarmScheduler? = null
) {
    val activeJourneys: Flow<List<JourneyEntity>> = journeyDao.getActiveJourneys()

    suspend fun createLocalJourney(
        trainNumber: String,
        trainName: String,
        boardingStation: String,
        destinationStation: String,
        scheduledArrivalEpochMillis: Long,
        coach: String?,
        berth: String?,
        pnr: String?,
        journeyDateIst: String = JourneyTimeCalculator.currentIstDateString(),
        isAlarmArmed: Boolean = true,
        alert45m: Boolean = true,
        alert20m: Boolean = true,
        alert10m: Boolean = true,
        alert5mGeofence: Boolean = true
    ): JourneyEntity {
        val entity = JourneyEntity(
            journeyId = UUID.randomUUID().toString(),
            trainNumber = trainNumber,
            trainName = trainName,
            originStationCode = boardingStation,
            destinationStationCode = destinationStation,
            journeyDate = journeyDateIst,
            scheduledArrivalEpochMillis = scheduledArrivalEpochMillis,
            estimatedArrivalEpochMillis = scheduledArrivalEpochMillis,
            isAlarmArmed = isAlarmArmed,
            coach = coach,
            berth = berth,
            pnrNumber = pnr,
            isCompleted = false,
            isCancelled = false,
            alert45m = alert45m,
            alert20m = alert20m,
            alert10m = alert10m,
            alert5mGeofence = alert5mGeofence
        )
        journeyDao.insertJourney(entity)
        if (isAlarmArmed) {
            alarmScheduler?.scheduleGuardianAlarmsForJourney(entity)
        }
        return entity
    }

    suspend fun updateJourneyEstimatedArrival(
        journeyId: String,
        newEstimatedArrivalEpochMillis: Long
    ): AlarmScheduleResult? {
        val existing = journeyDao.getJourneyById(journeyId) ?: return null
        journeyDao.updateEstimatedArrival(journeyId, newEstimatedArrivalEpochMillis)
        val updated = existing.copy(estimatedArrivalEpochMillis = newEstimatedArrivalEpochMillis)
        return alarmScheduler?.scheduleGuardianAlarmsForJourney(updated)
    }

    suspend fun getJourney(journeyId: String): JourneyEntity? {
        return journeyDao.getJourneyById(journeyId)
    }

    suspend fun completeJourney(journeyId: String) {
        alarmScheduler?.cancelAllAlarmsForJourney(journeyId)
        journeyDao.markJourneyCompleted(journeyId)
    }

    suspend fun cancelJourney(journeyId: String) {
        alarmScheduler?.cancelAllAlarmsForJourney(journeyId)
        journeyDao.markJourneyCancelled(journeyId)
    }

    suspend fun rescheduleAllEligibleAlarms(nowEpochMillis: Long = System.currentTimeMillis()): Int {
        val eligible = journeyDao.getEligibleJourneysForAlarmRecovery()
        var count = 0
        for (journey in eligible) {
            val res = alarmScheduler?.scheduleGuardianAlarmsForJourney(journey, nowEpochMillis)
            if (res != null && res.scheduledStages.isNotEmpty()) {
                count++
            }
        }
        return count
    }

    suspend fun syncLiveEtaWithBackend(
        journeyId: String,
        apiClient: RailGuardApiClient
    ): Result<AlarmScheduleResult?> {
        val result = apiClient.recalculateJourneyAlerts(journeyId)
        val payload = result.getOrElse { return Result.failure(it) }
        if (!payload.available || payload.recalculatedEtaUtc.isNullOrBlank()) {
            return Result.success(null)
        }
        val etaMillis = runCatching { Instant.parse(payload.recalculatedEtaUtc).toEpochMilli() }.getOrNull()
            ?: return Result.success(null)
        val scheduleRes = updateJourneyEstimatedArrival(journeyId, etaMillis)
        return Result.success(scheduleRes)
    }
}
