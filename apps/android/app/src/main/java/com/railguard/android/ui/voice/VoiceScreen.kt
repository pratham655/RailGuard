package com.railguard.android.ui.voice

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.railguard.android.data.repository.VoiceRepository
import kotlinx.coroutines.launch
import java.io.File

@Composable
fun VoiceScreen(
    onBack: () -> Unit,
    languageCode: String = "en"
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val voiceRepo = remember { VoiceRepository(context) }

    var isListening by remember { mutableStateOf(false) }
    var isProcessing by remember { mutableStateOf(false) }
    var isSpeaking by remember { mutableStateOf(false) }
    var recognizedText by remember { mutableStateOf("") }
    var typedInput by remember { mutableStateOf("") }
    var resolvedProviderLabel by remember { mutableStateOf<String?>(null) }
    var assistantResponse by remember { mutableStateOf<String?>(null) }
    var statusBanner by remember { mutableStateOf<String?>(null) }
    var lastAudioFile by remember { mutableStateOf<File?>(null) }
    var pendingCallNumber by remember { mutableStateOf<String?>(null) }

    fun handleResultAudio(file: File?) {
        lastAudioFile = file
        if (file != null) {
            isSpeaking = true
            voiceRepo.playAudioFile(
                file = file,
                onCompletion = { isSpeaking = false },
                onError = {
                    isSpeaking = false
                    statusBanner = "Audio playback failed — read written answer below."
                }
            )
        }
    }

    fun startVoiceCapture() {
        voiceRepo.stopPlayback()
        isSpeaking = false
        statusBanner = null
        val started = voiceRepo.startRecording()
        if (started) {
            isListening = true
        } else {
            isListening = false
            statusBanner = "Unable to start microphone recorder. Use the typed query box below."
        }
    }

    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            startVoiceCapture()
        } else {
            statusBanner = "Microphone permission declined. You can type your railway question below instead."
        }
    }

    // Lifecycle safety: stop mic capture & speaker output immediately when leaving screen
    DisposableEffect(Unit) {
        onDispose {
            voiceRepo.releaseAll()
            lastAudioFile?.delete()
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFFF8FAFC))
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            TextButton(onClick = {
                voiceRepo.releaseAll()
                onBack()
            }) {
                Text("← Back", color = Color(0xFF0284C7), fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            }
            Text(
                text = "Voice Agent",
                fontSize = 17.sp,
                fontWeight = FontWeight.Bold,
                color = Color(0xFF0F172A)
            )
            Surface(
                color = Color(0xFFE0F2FE),
                shape = RoundedCornerShape(8.dp)
            ) {
                Text(
                    text = "AI Voice",
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFF0369A1),
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                )
            }
        }

        Spacer(modifier = Modifier.height(14.dp))

        Card(
            colors = CardDefaults.cardColors(containerColor = Color.White),
            shape = RoundedCornerShape(16.dp),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = "OpenRouter Multilingual Voice Assistance",
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFF0F172A),
                    fontSize = 15.sp
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "AI-generated voice grounded on verified railway records across 12 Indian languages. Never fabricates live delays when offline.",
                    color = Color(0xFF64748B),
                    fontSize = 12.sp
                )
            }
        }

        if (statusBanner != null) {
            Spacer(modifier = Modifier.height(12.dp))
            Card(
                colors = CardDefaults.cardColors(containerColor = Color(0xFFFFFBEB)),
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = statusBanner!!,
                    color = Color(0xFF92400E),
                    fontSize = 12.sp,
                    modifier = Modifier.padding(12.dp)
                )
            }
        }

        Spacer(modifier = Modifier.height(22.dp))

        Column(
            modifier = Modifier.fillMaxWidth(),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Surface(
                    onClick = {
                        if (isProcessing) return@Surface
                        if (!isListening) {
                            val hasPerm = ContextCompat.checkSelfPermission(
                                context,
                                Manifest.permission.RECORD_AUDIO
                            ) == PackageManager.PERMISSION_GRANTED
                            if (hasPerm) {
                                startVoiceCapture()
                            } else {
                                permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
                            }
                        } else {
                            isListening = false
                            isProcessing = true
                            scope.launch {
                                try {
                                    val bytes = voiceRepo.stopRecordingAndReadBytes()
                                    if (bytes == null || bytes.isEmpty()) {
                                        statusBanner = "No audio recorded. Please speak clearly or type below."
                                    } else {
                                        val res = voiceRepo.transcribeAndReply(bytes, languageCode)
                                        recognizedText = res.transcript
                                        resolvedProviderLabel = res.providerLabel
                                        assistantResponse = res.replyText
                                        if (res.voiceErrorNote != null) {
                                            statusBanner = res.voiceErrorNote
                                        }
                                        handleResultAudio(res.spokenAudioFile)
                                    }
                                } catch (e: Exception) {
                                    statusBanner = e.message ?: "Transcription failed — use typed fallback below."
                                } finally {
                                    isProcessing = false
                                }
                            }
                        }
                    },
                    shape = CircleShape,
                    color = if (isListening) Color(0xFFE11D48) else Color(0xFF0284C7),
                    shadowElevation = 6.dp,
                    modifier = Modifier.size(92.dp)
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Text(
                            text = when {
                                isProcessing -> "Wait..."
                                isListening -> "Stop"
                                else -> "Speak"
                            },
                            color = Color.White,
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp
                        )
                    }
                }

                if (isListening) {
                    OutlinedButton(
                        onClick = {
                            voiceRepo.stopRecording(deleteFile = true)
                            isListening = false
                            statusBanner = "Recording cancelled."
                        },
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Cancel", color = Color(0xFF475569), fontSize = 12.sp)
                    }
                }

                if (isSpeaking) {
                    Button(
                        onClick = {
                            voiceRepo.stopPlayback()
                            isSpeaking = false
                        },
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFE11D48)),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Stop Audio", color = Color.White, fontSize = 12.sp)
                    }
                } else if (lastAudioFile != null && !isListening && !isProcessing) {
                    OutlinedButton(
                        onClick = { handleResultAudio(lastAudioFile) },
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Replay", color = Color(0xFF0284C7), fontSize = 12.sp)
                    }
                }
            }

            Spacer(modifier = Modifier.height(12.dp))
            Text(
                text = when {
                    isListening -> "Recording voice... Tap Stop to transcribe"
                    isProcessing -> "Transcribing & verifying railway records..."
                    isSpeaking -> "Speaking AI-generated audio reply..."
                    else -> "Tap Speak or type your question below"
                },
                color = if (isListening) Color(0xFFE11D48) else Color(0xFF64748B),
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium
            )

            if (recognizedText.isNotEmpty()) {
                Spacer(modifier = Modifier.height(18.dp))
                Card(
                    colors = CardDefaults.cardColors(containerColor = Color.White),
                    shape = RoundedCornerShape(14.dp),
                    elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text("RECOGNIZED QUERY:", fontSize = 10.sp, color = Color(0xFF64748B), fontWeight = FontWeight.Bold)
                        Text("\"$recognizedText\"", fontSize = 14.sp, color = Color(0xFF0F172A), fontWeight = FontWeight.SemiBold)

                        if (resolvedProviderLabel != null) {
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(
                                "SOURCE: $resolvedProviderLabel • AI-Generated Voice",
                                fontSize = 10.sp,
                                color = Color(0xFF0284C7),
                                fontWeight = FontWeight.Bold
                            )
                        }

                        if (assistantResponse != null) {
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(assistantResponse!!, fontSize = 13.sp, color = Color(0xFF334155))
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(20.dp))

        // Typed Fallback Query Form
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = typedInput,
                onValueChange = { typedInput = it },
                placeholder = { Text("Type query fallback (e.g. Train 12951 delay)", fontSize = 12.sp) },
                singleLine = true,
                modifier = Modifier.weight(1f)
            )
            Button(
                onClick = {
                    val query = typedInput.trim()
                    if (query.isEmpty() || isProcessing) return@Button
                    typedInput = ""
                    isProcessing = true
                    statusBanner = null
                    scope.launch {
                        try {
                            val res = voiceRepo.processTextQuery(query, languageCode)
                            recognizedText = res.transcript
                            resolvedProviderLabel = res.providerLabel
                            assistantResponse = res.replyText
                            if (res.voiceErrorNote != null) statusBanner = res.voiceErrorNote
                            handleResultAudio(res.spokenAudioFile)
                        } finally {
                            isProcessing = false
                        }
                    }
                },
                enabled = typedInput.isNotBlank() && !isProcessing,
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0D9488)),
                shape = RoundedCornerShape(10.dp)
            ) {
                Text("Ask", color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Bold)
            }
        }

        Spacer(modifier = Modifier.height(16.dp))

        Text(
            text = "SAFETY QUICK ACTIONS:",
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
                    voiceRepo.stopPlayback()
                    isSpeaking = false
                    recognizedText = "Emergency! Call 112 police immediately"
                    resolvedProviderLabel = "Deterministic Safety Router"
                    assistantResponse = "CRITICAL SAFETY: Routing to National Emergency Police (112) and RailMadad (139)."
                    pendingCallNumber = "112"
                },
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFE11D48)),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.weight(1f)
            ) {
                Text("112 Help", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color.White)
            }

            Button(
                onClick = {
                    voiceRepo.stopPlayback()
                    isSpeaking = false
                    recognizedText = "Someone is occupying my reserved seat"
                    resolvedProviderLabel = "Deterministic Safety Router"
                    assistantResponse = "SAFETY ADVICE: Do not physically confront occupants. Show your ticket to Coach TTE or dial 139."
                },
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFD97706)),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.weight(1f)
            ) {
                Text("Seat Dispute", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color.White)
            }
        }
    }

    if (pendingCallNumber != null) {
        AlertDialog(
            onDismissRequest = { pendingCallNumber = null },
            containerColor = Color.White,
            title = {
                Text("Confirm Emergency Call", fontWeight = FontWeight.Bold, color = Color(0xFF0F172A))
            },
            text = {
                Text(
                    "You are about to open your phone dialer to call $pendingCallNumber. Please confirm.",
                    color = Color(0xFF475569),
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
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFE11D48))
                ) {
                    Text("Yes, Call Now", fontWeight = FontWeight.Bold, color = Color.White)
                }
            },
            dismissButton = {
                TextButton(onClick = { pendingCallNumber = null }) {
                    Text("Cancel", color = Color(0xFF64748B))
                }
            }
        )
    }
}
