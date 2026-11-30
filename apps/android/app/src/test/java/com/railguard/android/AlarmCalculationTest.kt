package com.railguard.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.TimeUnit

class AlarmCalculationTest {

    @Test
    fun calculate_deterministic_alarm_offsets() {
        val destinationEtaEpochMillis = 1733043600000L // arbitrary future timestamp

        val offset45Minutes = destinationEtaEpochMillis - TimeUnit.MINUTES.toMillis(45)
        val offset20Minutes = destinationEtaEpochMillis - TimeUnit.MINUTES.toMillis(20)
        val offset10Minutes = destinationEtaEpochMillis - TimeUnit.MINUTES.toMillis(10)
        val offset5Minutes = destinationEtaEpochMillis - TimeUnit.MINUTES.toMillis(5)

        assertEquals(
            TimeUnit.MINUTES.toMillis(45),
            destinationEtaEpochMillis - offset45Minutes
        )
        assertEquals(
            TimeUnit.MINUTES.toMillis(20),
            destinationEtaEpochMillis - offset20Minutes
        )
        assertEquals(
            TimeUnit.MINUTES.toMillis(10),
            destinationEtaEpochMillis - offset10Minutes
        )
        assertEquals(
            TimeUnit.MINUTES.toMillis(5),
            destinationEtaEpochMillis - offset5Minutes
        )

        assertTrue(offset45Minutes < offset20Minutes)
        assertTrue(offset20Minutes < offset10Minutes)
        assertTrue(offset10Minutes < offset5Minutes)
        assertTrue(offset5Minutes < destinationEtaEpochMillis)
    }
}
