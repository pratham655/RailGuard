package com.railguard.android.data.local.entity

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "journeys")
data class JourneyEntity(
    @PrimaryKey
    val journeyId: String,
    val trainNumber: String,
    val trainName: String,
    val originStationCode: String,
    val destinationStationCode: String,
    val journeyDate: String = "",
    val scheduledArrivalEpochMillis: Long,
    val estimatedArrivalEpochMillis: Long,
    val isAlarmArmed: Boolean,
    val coach: String?,
    val berth: String?,
    val pnrNumber: String?,
    val isCompleted: Boolean = false,
    val isCancelled: Boolean = false,
    val alert45m: Boolean = true,
    val alert20m: Boolean = true,
    val alert10m: Boolean = true,
    val alert5mGeofence: Boolean = true
)
