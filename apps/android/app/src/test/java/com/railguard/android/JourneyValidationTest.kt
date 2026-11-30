package com.railguard.android

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class JourneyValidationTest {

    @Test
    fun valid_halt_sequence_passes_validation() {
        val haltSequence = listOf("MMCT", "BVI", "ST", "BRC", "RTM", "KOTA", "NDLS")
        val boardingStation = "MMCT"
        val destinationStation = "NDLS"

        val boardingIndex = haltSequence.indexOf(boardingStation)
        val destinationIndex = haltSequence.indexOf(destinationStation)

        assertTrue(boardingIndex != -1)
        assertTrue(destinationIndex != -1)
        assertTrue(boardingIndex < destinationIndex)
    }

    @Test
    fun reverse_halt_sequence_fails_validation() {
        val haltSequence = listOf("MMCT", "BVI", "ST", "BRC", "RTM", "KOTA", "NDLS")
        // Reverse direction: passenger selecting New Delhi as boarding and Mumbai as destination
        val boardingStation = "NDLS"
        val destinationStation = "MMCT"

        val boardingIndex = haltSequence.indexOf(boardingStation)
        val destinationIndex = haltSequence.indexOf(destinationStation)

        assertFalse(boardingIndex < destinationIndex)
    }

    @Test
    fun identical_stations_fail_validation() {
        val haltSequence = listOf("MMCT", "BVI", "ST", "BRC", "RTM", "KOTA", "NDLS")
        val boardingStation = "BRC"
        val destinationStation = "BRC"

        val isValid = (boardingStation != destinationStation) &&
                haltSequence.indexOf(boardingStation) < haltSequence.indexOf(destinationStation)

        assertFalse(isValid)
    }
}
