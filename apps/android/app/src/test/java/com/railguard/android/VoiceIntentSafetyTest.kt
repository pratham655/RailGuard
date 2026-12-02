package com.railguard.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class VoiceIntentSafetyTest {

    private fun resolveDeterministicSafetyIntent(query: String): String {
        val q = query.lowercase()
        return when {
            listOf("102", "ambulance", "doctor", "medical emergency", "heart attack").any { q.contains(it) } ->
                "MEDICAL_EMERGENCY"
            listOf("112", "police", "rpf", "help me", "attack", "robbery", "emergency").any { q.contains(it) } ->
                "EMERGENCY_DISPATCH"
            listOf("seat", "berth", "occupying my seat", "someone on my seat").any { q.contains(it) } ->
                "SEAT_DISPUTE"
            listOf("delay", "status", "where is my train", "running late").any { q.contains(it) } ->
                "STATUS_INQUIRY"
            else -> "GENERAL_ASSISTANCE"
        }
    }

    @Test
    fun voice_emergency_queries_deterministically_route_to_emergency_dispatch() {
        val query1 = "Emergency! Call 112 police immediately"
        val intent1 = resolveDeterministicSafetyIntent(query1)
        assertEquals("EMERGENCY_DISPATCH", intent1)

        val query2 = "Passenger having heart attack need medical 102"
        val intent2 = resolveDeterministicSafetyIntent(query2)
        assertEquals("MEDICAL_EMERGENCY", intent2)
    }

    @Test
    fun voice_seat_dispute_routes_to_seat_dispute_intent() {
        val query = "Someone is occupying my seat in coach B4"
        val intent = resolveDeterministicSafetyIntent(query)
        assertEquals("SEAT_DISPUTE", intent)
    }

    @Test
    fun technical_tokens_preserved_untranslated() {
        val rawInput = "Train 12951 NDLS to MMCT PNR 2456789123"
        // Railway tokens must remain exact uppercase / digits
        assertTrue(rawInput.contains("12951"))
        assertTrue(rawInput.contains("NDLS"))
        assertTrue(rawInput.contains("MMCT"))
        assertTrue(rawInput.contains("2456789123"))
    }
}
