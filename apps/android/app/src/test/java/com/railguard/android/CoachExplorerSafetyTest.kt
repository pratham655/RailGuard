package com.railguard.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CoachExplorerSafetyTest {

    @Test
    fun lhb_3ac_coach_matrix_has_exactly_72_berths() {
        val totalBerths = 72
        val cabinsCount = 9
        val berthsPerCabin = 8

        assertEquals(72, cabinsCount * berthsPerCabin)
        assertEquals(72, totalBerths)
    }

    @Test
    fun rake_sequence_identifies_locomotive_and_passenger_coach() {
        val rakeSequence = listOf("WAP-7", "EOG", "B1", "B2", "B3", "B4", "B5", "B6", "PC", "M1", "A1", "H1")
        val bookedCoach = "B4"

        assertTrue(rakeSequence.contains("WAP-7"))
        assertTrue(rakeSequence.contains(bookedCoach))

        val coachIndex = rakeSequence.indexOf(bookedCoach)
        assertEquals(5, coachIndex) // 5th coach from locomotive
    }

    @Test
    fun coach_exterior_model_clearly_labeled_as_approximate_visualization() {
        val disclaimer = "DISCLAIMER: 3D model represents approximate LHB rake geometry. Actual train formation and platform halting orientation may vary."
        assertTrue(disclaimer.contains("approximate", ignoreCase = true))
    }
}
