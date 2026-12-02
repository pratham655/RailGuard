package com.railguard.android.data.remote

import com.railguard.android.data.model.AlertRecalculationResult
import com.railguard.android.data.model.HaltItem
import com.railguard.android.data.model.LiveTrackingError
import com.railguard.android.data.model.LiveTrackingLookupResult
import com.railguard.android.data.model.LiveTrackingState
import com.railguard.android.data.model.StationSummary
import com.railguard.android.data.model.TrainRouteSummary
import com.railguard.android.data.model.TrainSummary
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

data class HttpResponseData(
    val statusCode: Int,
    val body: String,
    val retryAfterHeader: String? = null
)

fun interface HttpTransport {
    fun execute(
        url: String,
        method: String,
        headers: Map<String, String>
    ): HttpResponseData
}

object DefaultHttpTransport : HttpTransport {
    override fun execute(
        url: String,
        method: String,
        headers: Map<String, String>
    ): HttpResponseData {
        val conn = (URL(url).openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 8_000
            readTimeout = 15_000
            setRequestProperty("Accept", "application/json")
            for ((k, v) in headers) {
                setRequestProperty(k, v)
            }
        }
        return try {
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val body = if (stream != null) {
                BufferedReader(InputStreamReader(stream)).use { it.readText() }
            } else {
                ""
            }
            HttpResponseData(
                statusCode = code,
                body = body,
                retryAfterHeader = conn.getHeaderField("Retry-After")
            )
        } finally {
            conn.disconnect()
        }
    }
}

class RailGuardApiClient(
    private val baseUrl: String = "http://10.0.2.2:8000",
    private val tokenProvider: () -> String? = { null },
    private val transport: HttpTransport = DefaultHttpTransport
) {
    private val cleanBase = baseUrl.trimEnd('/')

    private fun authHeaders(): Map<String, String> {
        val tok = tokenProvider()?.trim()
        return if (!tok.isNullOrEmpty()) mapOf("Authorization" to "Bearer $tok") else emptyMap()
    }

    suspend fun searchTrains(query: String): Result<List<TrainSummary>> = withContext(Dispatchers.IO) {
        try {
            val encoded = URLEncoder.encode(query.trim(), "UTF-8")
            val resp = transport.execute("$cleanBase/api/v1/trains/search?q=$encoded&limit=25", "GET", emptyMap())
            if (resp.statusCode == 503) {
                val detail = optDetail(resp.body) ?: "Railway catalogue database is currently unavailable."
                return@withContext Result.failure(IllegalStateException(detail))
            }
            if (resp.statusCode !in 200..299) {
                return@withContext Result.failure(IllegalStateException("Train search failed (HTTP ${resp.statusCode})."))
            }
            val json = JSONObject(resp.body)
            val arr = json.optJSONArray("results") ?: JSONArray()
            val list = buildList {
                for (i in 0 until arr.length()) {
                    val obj = arr.getJSONObject(i)
                    val prov = obj.optJSONObject("provenance")
                    val freshness = obj.optString("data_freshness")
                        .ifBlank { prov?.optString("freshness") ?: "VERIFIED_SCHEDULE" }
                    add(
                        TrainSummary(
                            trainNumber = obj.optString("train_number"),
                            trainName = obj.optString("train_name"),
                            trainType = obj.optString("train_type", "Express"),
                            originCode = obj.optString("origin_station_code"),
                            destinationCode = obj.optString("destination_station_code"),
                            totalDistanceKm = if (obj.isNull("total_distance_km")) null else obj.optDouble("total_distance_km"),
                            dataFreshness = freshness,
                            isHistoricalArchival = obj.optBoolean("is_historical_archival", freshness == "HISTORICAL"),
                            datasetVersion = obj.optString("dataset_version").ifBlank { null }
                        )
                    )
                }
            }
            Result.success(list)
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getTrainRoute(trainNumber: String): Result<TrainRouteSummary> = withContext(Dispatchers.IO) {
        try {
            val encoded = URLEncoder.encode(trainNumber.trim(), "UTF-8")
            val resp = transport.execute("$cleanBase/api/v1/trains/$encoded/route", "GET", emptyMap())
            if (resp.statusCode !in 200..299) {
                return@withContext Result.failure(IllegalStateException(optDetail(resp.body) ?: "Route unavailable (HTTP ${resp.statusCode})."))
            }
            val obj = JSONObject(resp.body)
            val prov = obj.optJSONObject("provenance")
            val freshness = obj.optString("data_freshness")
                .ifBlank { prov?.optString("freshness") ?: "VERIFIED_SCHEDULE" }
            val haltsArr = obj.optJSONArray("halts") ?: JSONArray()
            val halts = buildList {
                for (i in 0 until haltsArr.length()) {
                    val h = haltsArr.getJSONObject(i)
                    add(
                        HaltItem(
                            stationCode = h.optString("station_code"),
                            stationName = h.optString("station_name"),
                            arrivalTime = h.optString("scheduled_arrival").ifBlank { null },
                            departureTime = h.optString("scheduled_departure").ifBlank { null },
                            haltMinutes = h.optInt("halt_minutes", 0),
                            sequenceNumber = i + 1
                        )
                    )
                }
            }
            Result.success(
                TrainRouteSummary(
                    trainNumber = obj.optString("train_number"),
                    trainName = obj.optString("train_name"),
                    originStationCode = obj.optString("origin_station_code"),
                    destinationStationCode = obj.optString("destination_station_code"),
                    isHistoricalArchival = obj.optBoolean("is_historical_archival", freshness == "HISTORICAL"),
                    dataFreshness = freshness,
                    datasetVersion = obj.optString("dataset_version").ifBlank { null },
                    halts = halts
                )
            )
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun searchStations(query: String): Result<List<StationSummary>> = withContext(Dispatchers.IO) {
        try {
            val encoded = URLEncoder.encode(query.trim(), "UTF-8")
            val resp = transport.execute("$cleanBase/api/v1/stations/search?q=$encoded", "GET", emptyMap())
            if (resp.statusCode !in 200..299) {
                return@withContext Result.failure(IllegalStateException(optDetail(resp.body) ?: "Station search failed (HTTP ${resp.statusCode})."))
            }
            val json = JSONObject(resp.body)
            val arr = json.optJSONArray("results") ?: JSONArray()
            val list = buildList {
                for (i in 0 until arr.length()) {
                    val obj = arr.getJSONObject(i)
                    add(
                        StationSummary(
                            stationCode = obj.optString("station_code"),
                            stationName = obj.optString("station_name"),
                            city = obj.optString("city").ifBlank { null },
                            state = obj.optString("state").ifBlank { null },
                            platformsCount = if (obj.isNull("platforms_count")) null else obj.optInt("platforms_count")
                        )
                    )
                }
            }
            Result.success(list)
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getLiveTrainStatus(trainNumber: String, journeyDate: String? = null): LiveTrackingLookupResult =
        withContext(Dispatchers.IO) {
            try {
                val encoded = URLEncoder.encode(trainNumber.trim(), "UTF-8")
                val qs = if (!journeyDate.isNullOrBlank()) "?journey_date=${URLEncoder.encode(journeyDate, "UTF-8")}" else ""
                val resp = transport.execute("$cleanBase/api/v1/tracking/$encoded$qs", "GET", emptyMap())
                if (resp.statusCode in 200..299) {
                    val obj = JSONObject(resp.body)
                    val prov = obj.optJSONObject("provenance")
                    val state = LiveTrackingState(
                        trainNumber = obj.optString("train_number"),
                        trainName = obj.optString("train_name"),
                        journeyDate = obj.optString("journey_date"),
                        currentStatus = obj.optString("current_status", "RUNNING"),
                        statusText = obj.optString("status_text").ifBlank { null },
                        lastReportedStationCode = obj.optString("last_reported_station_code").ifBlank { null },
                        lastReportedStationName = obj.optString("last_reported_station_name").ifBlank { null },
                        nextStationCode = obj.optString("next_station_code").ifBlank { null },
                        nextStationName = obj.optString("next_station_name").ifBlank { null },
                        nextStationDistanceKm = if (obj.isNull("next_station_distance_km")) null else obj.optDouble("next_station_distance_km"),
                        nextStationEta = obj.optString("next_station_eta").ifBlank { null },
                        destinationEta = obj.optString("destination_eta").ifBlank { null },
                        currentDelayMinutes = if (obj.isNull("current_delay_minutes")) null else obj.optInt("current_delay_minutes"),
                        platformNumber = obj.optString("platform_number").ifBlank { null },
                        isCancelled = obj.optBoolean("is_cancelled", false),
                        isDiverted = obj.optBoolean("is_diverted", false),
                        cancellationMessage = obj.optString("cancellation_message").ifBlank { null },
                        diversionDetails = obj.optString("diversion_details").ifBlank { null },
                        isStale = obj.optBoolean("is_stale", prov?.optBoolean("is_stale", false) ?: false),
                        unavailableReason = obj.optString("unavailable_reason").ifBlank { null },
                        dataFreshness = prov?.optString("freshness") ?: "LIVE_TELEMETRY"
                    )
                    return@withContext LiveTrackingLookupResult(status = state, error = null)
                }

                val root = runCatching { JSONObject(resp.body) }.getOrNull()
                val errObj = root?.optJSONObject("error")
                val reason = errObj?.optString("reason")?.ifBlank { null }
                    ?: when (resp.statusCode) {
                        429 -> "RATE_LIMITED"
                        404 -> "NOT_RUNNING_ON_DATE"
                        400 -> "INVALID_TRAIN_NUMBER"
                        else -> "UNAVAILABLE"
                    }
                val message = errObj?.optString("message")?.ifBlank { null }
                    ?: root?.optString("detail")?.ifBlank { null }
                    ?: "Live railway telemetry unavailable (HTTP ${resp.statusCode})."
                val retryAfter = if (errObj != null && !errObj.isNull("retry_after_seconds")) {
                    errObj.optInt("retry_after_seconds")
                } else {
                    resp.retryAfterHeader?.trim()?.toIntOrNull()
                }
                val routeProv = errObj?.optJSONObject("route_provenance")
                LiveTrackingLookupResult(
                    status = null,
                    error = LiveTrackingError(
                        reason = reason,
                        message = message,
                        retryAfterSeconds = retryAfter,
                        isHistoricalRoute = routeProv?.optBoolean("is_historical_archival", false) ?: false
                    )
                )
            } catch (e: Exception) {
                LiveTrackingLookupResult(
                    status = null,
                    error = LiveTrackingError(
                        reason = "NETWORK_ERROR",
                        message = e.message ?: "Unable to connect to RailGuard backend."
                    )
                )
            }
        }

    suspend fun recalculateJourneyAlerts(journeyId: String): Result<AlertRecalculationResult> =
        withContext(Dispatchers.IO) {
            try {
                val encoded = URLEncoder.encode(journeyId.trim(), "UTF-8")
                val resp = transport.execute(
                    "$cleanBase/api/v1/tracking/journeys/$encoded/recalculate-alerts",
                    "POST",
                    authHeaders()
                )
                if (resp.statusCode !in 200..299) {
                    val detail = optDetail(resp.body) ?: "Alert recalculation failed (HTTP ${resp.statusCode})."
                    return@withContext Result.failure(IllegalStateException(detail))
                }
                val obj = JSONObject(resp.body)
                val triggersJson = obj.optJSONObject("alert_triggers_epoch_millis")
                val triggers = buildMap<String, Long> {
                    if (triggersJson != null) {
                        val keys = triggersJson.keys()
                        while (keys.hasNext()) {
                            val k = keys.next()
                            put(k, triggersJson.getLong(k))
                        }
                    }
                }
                Result.success(
                    AlertRecalculationResult(
                        journeyId = obj.optString("journey_id"),
                        available = obj.optBoolean("available", true),
                        unavailableReason = obj.optString("unavailable_reason").ifBlank { null },
                        recalculatedEtaUtc = obj.optString("recalculated_eta_utc").ifBlank { null },
                        delayOffsetMinutes = if (obj.isNull("delay_offset_minutes")) null else obj.optInt("delay_offset_minutes"),
                        rescheduleReason = obj.optString("reschedule_reason"),
                        alertTriggersEpochMillis = triggers
                    )
                )
            } catch (e: Exception) {
                Result.failure(e)
            }
        }

    private fun optDetail(body: String): String? {
        return runCatching {
            val obj = JSONObject(body)
            obj.optString("detail").ifBlank {
                obj.optJSONObject("error")?.optString("message")?.ifBlank { null }
            }
        }.getOrNull()
    }
}
