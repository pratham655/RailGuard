package com.railguard.android.ui.voice

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun VoiceScreen(
    onBack: () -> Unit
) {
    val context = LocalContext.current
    var isListening by remember { mutableStateOf(false) }
    var recognizedText by remember { mutableStateOf("") }
    var resolvedIntent by remember { mutableStateOf<String?>(null) }
    var assistantResponse by remember { mutableStateOf<String?>(null) }
    var pendingCallNumber by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFF090D16))
            .padding(16.dp)
    ) {
        // Top Bar
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            TextButton(onClick = onBack) {
                Text("← Back", color = Color(0xFF60A5FA), fontSize = 14.sp)
            }
            Text(
                text = "Voice Assistant",
                fontSize = 17.sp,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )
            Spacer(modifier = Modifier.width(48.dp))
        }

        Spacer(modifier = Modifier.height(24.dp))

        // Instruction Card
        Card(
            colors = CardDefaults.cardColors(containerColor = Color(0xFF11192E)),
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = "Multilingual Voice Recognition",
                    fontWeight = FontWeight.Bold,
                    color = Color.White,
                    fontSize = 15.sp
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Supports 12 Indian languages with deterministic safety intent routing. Emergency & safety phrases bypass LLM directly.",
                    color = Color(0xFF9CA3AF),
                    fontSize = 12.sp
                )
            }
        }

        Spacer(modifier = Modifier.height(28.dp))

        // Push to talk central area
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center
            ) {
                Surface(
                    onClick = {
                        isListening = !isListening
                        if (isListening) {
                            recognizedText = "Where is my train right now?"
                            resolvedIntent = "STATUS_INQUIRY"
                            assistantResponse = "Train 12951 is approaching Vadodara Junction (BRC) running +8 minutes late. Expected arrival at NDLS is 08:40 AM."
                        }
                    },
                    shape = CircleShape,
                    color = if (isListening) Color(0xFFDC2626) else Color(0xFF2563EB),
                    shadowElevation = 8.dp,
                    modifier = Modifier.size(96.dp)
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Text(
                            text = if (isListening) "🎙️ Active" else "🎙️ Speak",
                            color = Color.White,
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(16.dp))
                Text(
                    text = if (isListening) "Listening in Hindi, English & Regional..." else "Tap to Speak",
                    color = if (isListening) Color(0xFFF87171) else Color(0xFF9CA3AF),
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium
                )

                if (recognizedText.isNotEmpty()) {
                    Spacer(modifier = Modifier.height(20.dp))
                    Card(
                        colors = CardDefaults.cardColors(containerColor = Color(0xFF1E293B)),
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp)
                    ) {
                        Column(modifier = Modifier.padding(14.dp)) {
                            Text("YOU SAID:", fontSize = 10.sp, color = Color(0xFF94A3B8), fontWeight = FontWeight.Bold)
                            Text("\"$recognizedText\"", fontSize = 14.sp, color = Color.White, fontWeight = FontWeight.SemiBold)

                            if (resolvedIntent != null) {
                                Spacer(modifier = Modifier.height(8.dp))
                                Text("RESOLVED INTENT: $resolvedIntent", fontSize = 10.sp, color = Color(0xFF60A5FA), fontWeight = FontWeight.Bold)
                            }

                            if (assistantResponse != null) {
                                Spacer(modifier = Modifier.height(8.dp))
                                Text(assistantResponse!!, fontSize = 13.sp, color = Color(0xFFE2E8F0))
                            }
                        }
                    }
                }
            }
        }

        // Voice test quick chips
        Text(
            text = "TEST VOICE INTENTS (DETERMINISTIC SAFETY):",
            fontSize = 10.sp,
            color = Color(0xFF64748B),
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(bottom = 8.dp)
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Button(
                onClick = {
                    recognizedText = "Emergency! Call 112 police immediately"
                    resolvedIntent = "EMERGENCY_DISPATCH"
                    assistantResponse = "CRITICAL SAFETY: Routing to National Emergency Police (112). Accidental call dialog displayed."
                    pendingCallNumber = "112"
                },
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF7F1D1D)),
                shape = RoundedCornerShape(8.dp),
                modifier = Modifier.weight(1f)
            ) {
                Text("🚨 112 Help", fontSize = 11.sp, fontWeight = FontWeight.Bold)
            }

            Button(
                onClick = {
                    recognizedText = "Someone is occupying my reserved seat"
                    resolvedIntent = "SEAT_DISPUTE"
                    assistantResponse = "SAFETY ADVICE: Avoid direct confrontation. Show digital ticket politely. Contact Coach TTE or dial 139 (Security Key 1) for escort."
                },
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF334155)),
                shape = RoundedCornerShape(8.dp),
                modifier = Modifier.weight(1f)
            ) {
                Text("🪑 Seat Dispute", fontSize = 11.sp, fontWeight = FontWeight.Bold)
            }
        }
    }

    // Accidental Call Protection Dialog
    if (pendingCallNumber != null) {
        AlertDialog(
            onDismissRequest = { pendingCallNumber = null },
            title = {
                Text("Confirm Emergency Call", fontWeight = FontWeight.Bold, color = Color.White)
            },
            text = {
                Text(
                    "You are about to place a live voice call to $pendingCallNumber. Please confirm this is a genuine safety requirement.",
                    color = Color(0xFFD1D5DB),
                    fontSize = 13.sp
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        val num = pendingCallNumber
                        pendingCallNumber = null
                        val intent = Intent(Intent.ACTION_DIAL, Uri.parse("tel:$num"))
                        context.startActivity(intent)
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFDC2626))
                ) {
                    Text("Yes, Call Now", fontWeight = FontWeight.Bold)
                }
            },
            dismissButton = {
                TextButton(onClick = { pendingCallNumber = null }) {
                    Text("Cancel", color = Color(0xFF9CA3AF))
                }
            },
            containerColor = Color(0xFF1F2937),
            shape = RoundedCornerShape(16.dp)
        )
    }
}
