package com.railguard.android.core.alarm

import com.railguard.android.data.local.entity.JourneyEntity
import java.time.Clock
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeParseException
import java.util.Objects
import java.util.concurrent.TimeUnit

enum class ReminderStage(
    val key: String,
    val leadMinutes: Long,
    val displayTitle: String
) {
    STAGE_45M("45m", 45L, "45 Minutes Before Arrival"),
    STAGE_20M("20m", 20L, "20 Minutes Before Arrival"),
    STAGE_10M("10m", 10L, "10 Minutes Before Arrival"),
    STAGE_5M_GEOFENCE("5m_geofence", 5L, "5 Minutes Final Approach");

    companion object {
        fun fromKey(key: String?): ReminderStage? = entries.firstOrNull { it.key == key }
    }
}

object JourneyTimeCalculator {
    val IST_ZONE_ID: ZoneId = ZoneId.of("Asia/Kolkata")

    fun currentIstDate(clock: Clock = Clock.system(IST_ZONE_ID)): LocalDate {
        return LocalDate.now(clock.withZone(IST_ZONE_ID))
    }

    fun currentIstDateString(clock: Clock = Clock.system(IST_ZONE_ID)): String {
        return currentIstDate(clock).toString()
    }

    /**
     * Converts a journey date (YYYY-MM-DD in Asia/Kolkata) and local IST time (HH:mm or HH:mm:ss)
     * plus optional dayOffset (for overnight trains crossing midnight) into UTC epoch millis.
     */
    fun computeIstEpochMillis(
        journeyDateIst: String,
        timeIst: String,
        dayOffset: Int = 0
    ): Long? {
        val trimmedDate = journeyDateIst.trim()
        val trimmedTime = timeIst.trim()
        if (trimmedDate.isEmpty() || trimmedTime.isEmpty()) return null
        return try {
            val baseDate = LocalDate.parse(trimmedDate).plusDays(dayOffset.coerceAtLeast(0).toLong())
            val localTime = LocalTime.parse(trimmedTime)
            ZonedDateTime.of(baseDate, localTime, IST_ZONE_ID).toInstant().toEpochMilli()
        } catch (_: DateTimeParseException) {
            null
        }
    }

    /**
     * Computes arrival epoch millis in Asia/Kolkata, automatically rolling over midnight (+1 day)
     * when arrivalTimeIst is earlier than departureTimeIst unless explicitDayOffset is provided.
     */
    fun computeArrivalEpochMillis(
        journeyDateIst: String,
        departureTimeIst: String,
        arrivalTimeIst: String,
        explicitDayOffset: Int? = null
    ): Long? {
        return try {
            val depTime = LocalTime.parse(departureTimeIst.trim())
            val arrTime = LocalTime.parse(arrivalTimeIst.trim())
            val resolvedDayOffset = explicitDayOffset ?: if (arrTime.isBefore(depTime)) 1 else 0
            computeIstEpochMillis(journeyDateIst, arrivalTimeIst, resolvedDayOffset)
        } catch (_: DateTimeParseException) {
            null
        }
    }

    /**
     * Returns only future reminder triggers for an eligible (armed, not completed, not cancelled,
     * non-expired) journey.
     */
    fun calculateEligibleStageTriggers(
        journey: JourneyEntity,
        nowEpochMillis: Long
    ): Map<ReminderStage, Long> {
        if (journey.isCompleted || journey.isCancelled || !journey.isAlarmArmed) {
            return emptyMap()
        }
        val arrivalMillis = journey.estimatedArrivalEpochMillis
        if (arrivalMillis <= nowEpochMillis) {
            return emptyMap()
        }

        val result = linkedMapOf<ReminderStage, Long>()
        for (stage in ReminderStage.entries) {
            val enabled = when (stage) {
                ReminderStage.STAGE_45M -> journey.alert45m
                ReminderStage.STAGE_20M -> journey.alert20m
                ReminderStage.STAGE_10M -> journey.alert10m
                ReminderStage.STAGE_5M_GEOFENCE -> journey.alert5mGeofence
            }
            if (!enabled) continue
            val triggerMillis = arrivalMillis - TimeUnit.MINUTES.toMillis(stage.leadMinutes)
            if (triggerMillis > nowEpochMillis) {
                result[stage] = triggerMillis
            }
        }
        return result
    }

    fun requestCodeFor(journeyId: String, stageKey: String): Int {
        return Objects.hash(journeyId, stageKey)
    }

    fun notificationIdFor(journeyId: String, stageKey: String): Int {
        val raw = Objects.hash("notif", journeyId, stageKey)
        return if (raw == 0) 1 else raw
    }
}
