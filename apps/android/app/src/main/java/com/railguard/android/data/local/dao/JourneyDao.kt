package com.railguard.android.data.local.dao

import androidx.room.*
import com.railguard.android.data.local.entity.JourneyEntity
import kotlinx.coroutines.flow.Flow

@Dao
interface JourneyDao {

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertJourney(journey: JourneyEntity)

    @Query("SELECT * FROM journeys WHERE isCompleted = 0 ORDER BY estimatedArrivalEpochMillis ASC")
    fun getActiveJourneys(): Flow<List<JourneyEntity>>

    @Query("SELECT * FROM journeys WHERE journeyId = :journeyId LIMIT 1")
    suspend fun getJourneyById(journeyId: String): JourneyEntity?

    @Query("UPDATE journeys SET isCompleted = 1 WHERE journeyId = :journeyId")
    suspend fun markJourneyCompleted(journeyId: String)

    @Delete
    suspend fun deleteJourney(journey: JourneyEntity)
}
