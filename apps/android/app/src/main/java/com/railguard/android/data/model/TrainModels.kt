package com.railguard.android.data.model

data class TrainSummary(
    val trainNumber: String,
    val trainName: String,
    val trainType: String,
    val originCode: String,
    val destinationCode: String,
    val totalDistanceKm: Double?,
    val dataFreshness: String = "VERIFIED_SCHEDULE",
    val isHistoricalArchival: Boolean = false,
    val datasetVersion: String? = null
)

data class StationSummary(
    val stationCode: String,
    val stationName: String,
    val city: String?,
    val state: String?,
    val platformsCount: Int?
)

data class HaltItem(
    val stationCode: String,
    val stationName: String,
    val arrivalTime: String?,
    val departureTime: String?,
    val haltMinutes: Int,
    val sequenceNumber: Int
)

data class TrainRouteSummary(
    val trainNumber: String,
    val trainName: String,
    val originStationCode: String,
    val destinationStationCode: String,
    val isHistoricalArchival: Boolean,
    val dataFreshness: String,
    val datasetVersion: String?,
    val halts: List<HaltItem>
)

data class LiveTrackingState(
    val trainNumber: String,
    val trainName: String,
    val journeyDate: String,
    val currentStatus: String,
    val statusText: String? = null,
    val lastReportedStationCode: String? = null,
    val lastReportedStationName: String? = null,
    val nextStationCode: String? = null,
    val nextStationName: String? = null,
    val nextStationDistanceKm: Double? = null,
    val nextStationEta: String? = null,
    val destinationEta: String? = null,
    val currentDelayMinutes: Int? = null,
    val platformNumber: String? = null,
    val isCancelled: Boolean = false,
    val isDiverted: Boolean = false,
    val cancellationMessage: String? = null,
    val diversionDetails: String? = null,
    val isStale: Boolean = false,
    val unavailableReason: String? = null,
    val dataFreshness: String = "LIVE_TELEMETRY"
)

data class LiveTrackingError(
    val reason: String,
    val message: String,
    val retryAfterSeconds: Int? = null,
    val isHistoricalRoute: Boolean = false
)

data class LiveTrackingLookupResult(
    val status: LiveTrackingState? = null,
    val error: LiveTrackingError? = null
)

data class AlertRecalculationResult(
    val journeyId: String,
    val available: Boolean,
    val unavailableReason: String? = null,
    val recalculatedEtaUtc: String? = null,
    val delayOffsetMinutes: Int? = null,
    val rescheduleReason: String,
    val alertTriggersEpochMillis: Map<String, Long> = emptyMap()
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
