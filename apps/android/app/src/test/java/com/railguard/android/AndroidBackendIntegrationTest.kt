package com.railguard.android

import android.app.AlarmManager
import android.content.Context
import android.os.Build
import com.railguard.android.core.alarm.AlarmScheduler
import com.railguard.android.data.local.dao.JourneyDao
import com.railguard.android.data.local.entity.JourneyEntity
import com.railguard.android.data.remote.HttpResponseData
import com.railguard.android.data.remote.HttpTransport
import com.railguard.android.data.remote.RailGuardApiClient
import com.railguard.android.data.repository.JourneyRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowAlarmManager
import java.time.Instant
import java.util.concurrent.TimeUnit

private class InMemoryJourneyDao : JourneyDao {
    val items = linkedMapOf<String, JourneyEntity>()
    override suspend fun insertJourney(journey: JourneyEntity) { items[journey.journeyId] = journey }
    override fun getActiveJourneys(): Flow<List<JourneyEntity>> = flowOf(items.values.toList())
    override suspend fun getEligibleJourneysForAlarmRecovery(): List<JourneyEntity> =
        items.values.filter { !it.isCompleted && !it.isCancelled && it.isAlarmArmed }
    override suspend fun getJourneyById(journeyId: String): JourneyEntity? = items[journeyId]
    override suspend fun markJourneyCompleted(journeyId: String) {
        items[journeyId]?.let { items[journeyId] = it.copy(isCompleted = true, isAlarmArmed = false) }
    }
    override suspend fun markJourneyCancelled(journeyId: String) {
        items[journeyId]?.let { items[journeyId] = it.copy(isCancelled = true, isAlarmArmed = false) }
    }
    override suspend fun updateEstimatedArrival(journeyId: String, estimatedArrivalEpochMillis: Long) {
        items[journeyId]?.let { items[journeyId] = it.copy(estimatedArrivalEpochMillis = estimatedArrivalEpochMillis) }
    }
    override suspend fun deleteJourney(journey: JourneyEntity) { items.remove(journey.journeyId) }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
class AndroidBackendIntegrationTest {

    @Test
    fun search_trains_preserves_historical_flag_and_handles_503_catalogue_unavailable() = runTest {
        val okClient = RailGuardApiClient(
            transport = HttpTransport { _, _, _ ->
                HttpResponseData(
                    200,
                    """{"results":[{"train_number":"00107","train_name":"SWV-MAO-VLNK","train_type":"Passenger","origin_station_code":"SWV","destination_station_code":"MAO","total_distance_km":null,"data_freshness":"HISTORICAL","is_historical_archival":true,"dataset_version":"option-a-baseline-2026-12-v1"}]}"""
                )
            }
        )
        val trains = okClient.searchTrains("00107").getOrThrow()
        assertEquals(1, trains.size)
        assertEquals("00107", trains[0].trainNumber)
        assertTrue(trains[0].isHistoricalArchival)
        assertNull(trains[0].totalDistanceKm)

        val errClient = RailGuardApiClient(
            transport = HttpTransport { _, _, _ ->
                HttpResponseData(503, """{"detail":"Catalogue unavailable"}""")
            }
        )
        val failRes = errClient.searchTrains("12951")
        assertTrue(failRes.isFailure)
        assertTrue(failRes.exceptionOrNull()?.message?.contains("Catalogue unavailable") == true)
    }

    @Test
    fun live_tracking_preserves_rate_limit_error_and_syncs_eta_with_alarm_scheduler() = runTest {
        val app = RuntimeEnvironment.getApplication()
        val alarmManager = app.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val shadowAlarmManager = shadowOf(alarmManager)
        ShadowAlarmManager.setCanScheduleExactAlarms(true)

        val rateLimitedClient = RailGuardApiClient(
            transport = HttpTransport { _, _, _ ->
                HttpResponseData(
                    429,
                    """{"error":{"reason":"RATE_LIMITED","message":"Throttled","retry_after_seconds":60,"route_provenance":{"is_historical_archival":true}}}""",
                    retryAfterHeader = "60"
                )
            }
        )
        val lookup = rateLimitedClient.getLiveTrainStatus("00107")
        assertNull(lookup.status)
        assertNotNull(lookup.error)
        assertEquals("RATE_LIMITED", lookup.error!!.reason)
        assertEquals(60, lookup.error!!.retryAfterSeconds)
        assertTrue(lookup.error!!.isHistoricalRoute)

        val futureEtaIso = Instant.ofEpochMilli(System.currentTimeMillis() + TimeUnit.HOURS.toMillis(3)).toString()
        val recalcClient = RailGuardApiClient(
            tokenProvider = { "jwt_tok" },
            transport = HttpTransport { _, _, headers ->
                assertEquals("Bearer jwt_tok", headers["Authorization"])
                HttpResponseData(
                    200,
                    """{"journey_id":"jrn_1","available":true,"recalculated_eta_utc":"$futureEtaIso","delay_offset_minutes":12,"reschedule_reason":"Shifted +12m","alert_triggers_epoch_millis":{"45m":1}}"""
                )
            }
        )
        val dao = InMemoryJourneyDao()
        val repo = JourneyRepository(dao, AlarmScheduler(app))
        val j = repo.createLocalJourney(
            trainNumber = "12951",
            trainName = "Rajdhani",
            boardingStation = "MMCT",
            destinationStation = "NDLS",
            scheduledArrivalEpochMillis = System.currentTimeMillis() + TimeUnit.HOURS.toMillis(2),
            coach = "B4",
            berth = "34",
            pnr = null
        )
        val syncRes = repo.syncLiveEtaWithBackend(j.journeyId, recalcClient).getOrThrow()
        assertNotNull(syncRes)
        assertEquals(4, syncRes!!.scheduledStages.size)
        assertEquals(4, shadowAlarmManager.scheduledAlarms.size)
    }
}
