package com.railguard.android.data.model

data class TrainSummary(
    val trainNumber: String,
    val trainName: String,
    val trainType: String,
    val originCode: String,
    val destinationCode: String,
    val totalDistanceKm: Double,
    val isDemo: Boolean = true
)

data class HaltItem(
    val stationCode: String,
    val stationName: String,
    val arrivalTime: String?,
    val departureTime: String?,
    val haltMinutes: Int,
    val sequenceNumber: Int
)

data class JourneyCreationRequest(
    val trainNumber: String,
    val trainName: String,
    val boardingStationCode: String,
    val destinationStationCode: String,
    val journeyDate: String,
    val coach: String?,
    val berth: String?,
    val pnr: String?
)
