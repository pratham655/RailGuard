package com.railguard.android.data.local.dao

import androidx.room.*
import com.railguard.android.data.local.entity.JourneyEntity
import kotlinx.coroutines.flow.Flow

@Dao
interface JourneyDao {

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertJourney(journey: JourneyEntity)

    @Query("SELECT * FROM journeys WHERE isCompleted = 0 AND isCancelled = 0 ORDER BY estimatedArrivalEpochMillis ASC")
    fun getActiveJourneys(): Flow<List<JourneyEntity>>

    @Query("SELECT * FROM journeys WHERE isCompleted = 0 AND isCancelled = 0 AND isAlarmArmed = 1 ORDER BY estimatedArrivalEpochMillis ASC")
    suspend fun getEligibleJourneysForAlarmRecovery(): List<JourneyEntity>

    @Query("SELECT * FROM journeys WHERE journeyId = :journeyId LIMIT 1")
    suspend fun getJourneyById(journeyId: String): JourneyEntity?

    @Query("UPDATE journeys SET isCompleted = 1, isAlarmArmed = 0 WHERE journeyId = :journeyId")
    suspend fun markJourneyCompleted(journeyId: String)

    @Query("UPDATE journeys SET isCancelled = 1, isAlarmArmed = 0 WHERE journeyId = :journeyId")
    suspend fun markJourneyCancelled(journeyId: String)

    @Query("UPDATE journeys SET estimatedArrivalEpochMillis = :estimatedArrivalEpochMillis WHERE journeyId = :journeyId")
    suspend fun updateEstimatedArrival(journeyId: String, estimatedArrivalEpochMillis: Long)

    @Delete
    suspend fun deleteJourney(journey: JourneyEntity)
}
