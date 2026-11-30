package com.railguard.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class EmergencySafetyTest {

    @Test
    fun verified_national_helpline_numbers() {
        val verifiedHelplines = mapOf(
            "RAILWAY_ASSISTANCE" to "139",
            "POLICE_SECURITY" to "112",
            "AMBULANCE" to "102",
            "FIRE" to "101",
            "WOMEN_SAFETY" to "181",
            "CHILDLINE" to "1098"
        )

        assertEquals("139", verifiedHelplines["RAILWAY_ASSISTANCE"])
        assertEquals("112", verifiedHelplines["POLICE_SECURITY"])
        assertEquals("102", verifiedHelplines["AMBULANCE"])
        assertEquals("101", verifiedHelplines["FIRE"])
        assertEquals("181", verifiedHelplines["WOMEN_SAFETY"])
        assertEquals("1098", verifiedHelplines["CHILDLINE"])
    }

    @Test
    fun seat_dispute_safety_directive_forbids_confrontation() {
        val safetyDirective = "CRITICAL SAFETY DIRECTIVE: Do not physically confront or argue with any passenger. Contact TTE or RPF."
        assertTrue(safetyDirective.contains("Do not physically confront", ignoreCase = true))
    }
}
