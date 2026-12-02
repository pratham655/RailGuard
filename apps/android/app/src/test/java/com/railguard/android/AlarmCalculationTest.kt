package com.railguard.android

import com.railguard.android.core.alarm.JourneyTimeCalculator
import com.railguard.android.core.alarm.ReminderStage
import com.railguard.android.data.local.entity.JourneyEntity
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Clock
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.util.concurrent.TimeUnit

class AlarmCalculationTest {

    @Test
    fun ist_date_boundaries_roll_over_at_1830_utc() {
        // 2026-12-02T18:29:00Z == 2026-12-02 23:59:00 IST
        val beforeMidnightIst = Clock.fixed(Instant.parse("2026-12-02T18:29:00Z"), ZoneOffset.UTC)
        assertEquals(LocalDate.of(2026, 12, 2), JourneyTimeCalculator.currentIstDate(beforeMidnightIst))

        // 2026-12-02T18:30:00Z == 2026-12-03 00:00:00 IST
        val atMidnightIst = Clock.fixed(Instant.parse("2026-12-02T18:30:00Z"), ZoneOffset.UTC)
        assertEquals(LocalDate.of(2026, 12, 3), JourneyTimeCalculator.currentIstDate(atMidnightIst))
    }

    @Test
    fun overnight_journey_crosses_calendar_date_in_asia_kolkata() {
        val depMillis = JourneyTimeCalculator.computeIstEpochMillis("2026-12-02", "23:45")!!
        val arrMillis = JourneyTimeCalculator.computeArrivalEpochMillis(
            journeyDateIst = "2026-12-02",
            departureTimeIst = "23:45",
            arrivalTimeIst = "06:15"
        )!!

        // 23:45 IST -> 06:15 IST next day = 6h 30m
        assertEquals(TimeUnit.MINUTES.toMillis(390), arrMillis - depMillis)
    }

    @Test
    fun unique_notification_ids_and_request_codes_per_stage() {
        val journeyId = "jrn_12951_mmct_ndls"
        val notifIds = ReminderStage.entries.map {
            JourneyTimeCalculator.notificationIdFor(journeyId, it.key)
        }.toSet()
        val reqCodes = ReminderStage.entries.map {
            JourneyTimeCalculator.requestCodeFor(journeyId, it.key)
        }.toSet()

        assertEquals(ReminderStage.entries.size, notifIds.size)
        assertEquals(ReminderStage.entries.size, reqCodes.size)
        assertNotEquals(
            JourneyTimeCalculator.notificationIdFor("jrn_a", "45m"),
            JourneyTimeCalculator.notificationIdFor("jrn_b", "45m")
        )
    }

    @Test
    fun cancelled_completed_and_expired_journeys_produce_no_triggers() {
        val now = 1_764_700_000_000L
        val futureEta = now + TimeUnit.HOURS.toMillis(3)

        val cancelled = JourneyEntity(
            journeyId = "j_cancel",
            trainNumber = "12951",
            trainName = "Rajdhani",
            originStationCode = "MMCT",
            destinationStationCode = "NDLS",
            journeyDate = "2026-12-02",
            scheduledArrivalEpochMillis = futureEta,
            estimatedArrivalEpochMillis = futureEta,
            isAlarmArmed = true,
            coach = "B4",
            berth = "34",
            pnrNumber = null,
            isCompleted = false,
            isCancelled = true
        )
        assertTrue(JourneyTimeCalculator.calculateEligibleStageTriggers(cancelled, now).isEmpty())

        val completed = cancelled.copy(journeyId = "j_done", isCancelled = false, isCompleted = true)
        assertTrue(JourneyTimeCalculator.calculateEligibleStageTriggers(completed, now).isEmpty())

        val expired = cancelled.copy(
            journeyId = "j_exp",
            isCancelled = false,
            estimatedArrivalEpochMillis = now - TimeUnit.MINUTES.toMillis(1)
        )
        assertTrue(JourneyTimeCalculator.calculateEligibleStageTriggers(expired, now).isEmpty())
    }

    @Test
    fun eta_shift_updates_all_stage_triggers_and_skips_past_windows() {
        val now = 1_764_700_000_000L
        val etaSoon = now + TimeUnit.MINUTES.toMillis(25)
        val journey = JourneyEntity(
            journeyId = "j_eta",
            trainNumber = "12951",
            trainName = "Rajdhani",
            originStationCode = "MMCT",
            destinationStationCode = "NDLS",
            journeyDate = "2026-12-02",
            scheduledArrivalEpochMillis = etaSoon,
            estimatedArrivalEpochMillis = etaSoon,
            isAlarmArmed = true,
            coach = null,
            berth = null,
            pnrNumber = null
        )

        val triggersBeforeDelay = JourneyTimeCalculator.calculateEligibleStageTriggers(journey, now)
        // Only 20m, 10m, 5m are in the future when ETA is 25m away
        assertEquals(setOf(ReminderStage.STAGE_20M, ReminderStage.STAGE_10M, ReminderStage.STAGE_5M_GEOFENCE), triggersBeforeDelay.keys)

        // Train delayed by +40m -> 45m stage becomes future again
        val delayedJourney = journey.copy(estimatedArrivalEpochMillis = etaSoon + TimeUnit.MINUTES.toMillis(40))
        val triggersAfterDelay = JourneyTimeCalculator.calculateEligibleStageTriggers(delayedJourney, now)
        assertEquals(ReminderStage.entries.toSet(), triggersAfterDelay.keys)
    }
}
