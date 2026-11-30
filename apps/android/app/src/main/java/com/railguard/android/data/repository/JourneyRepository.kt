package com.railguard.android.data.repository

import com.railguard.android.data.local.dao.JourneyDao
import com.railguard.android.data.local.entity.JourneyEntity
import kotlinx.coroutines.flow.Flow
import java.util.UUID

class JourneyRepository(
    private val journeyDao: JourneyDao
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
        pnr: String?
    ): JourneyEntity {
        val entity = JourneyEntity(
            journeyId = UUID.randomUUID().toString(),
            trainNumber = trainNumber,
            trainName = trainName,
            originStationCode = boardingStation,
            destinationStationCode = destinationStation,
            scheduledArrivalEpochMillis = scheduledArrivalEpochMillis,
            estimatedArrivalEpochMillis = scheduledArrivalEpochMillis,
            isAlarmArmed = true,
            coach = coach,
            berth = berth,
            pnrNumber = pnr,
            isCompleted = false
        )
        journeyDao.insertJourney(entity)
        return entity
    }

    suspend fun getJourney(journeyId: String): JourneyEntity? {
        return journeyDao.getJourneyById(journeyId)
    }

    suspend fun completeJourney(journeyId: String) {
        journeyDao.markJourneyCompleted(journeyId)
    }
}
