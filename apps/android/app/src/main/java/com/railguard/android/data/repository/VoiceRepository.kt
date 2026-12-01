package com.railguard.android.data.repository

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.os.Build
import android.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.File
import java.io.FileOutputStream
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

data class VoiceTurnResult(
    val transcript: String,
    val replyText: String,
    val providerLabel: String,
    val spokenAudioFile: File? = null,
    val voiceErrorNote: String? = null
)

/**
 * Manages microphone capture, audio focus, OpenRouter backend voice endpoints,
 * and spoken playback lifecycle without logging sensitive passenger audio.
 */
class VoiceRepository(
    private val context: Context,
    private val baseUrl: String = "http://10.0.2.2:8000"
) {
    private val audioManager = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private var recorder: MediaRecorder? = null
    private var recordingFile: File? = null
    private var mediaPlayer: MediaPlayer? = null
    private var focusRequest: AudioFocusRequest? = null

    fun startRecording(): Boolean {
        stopRecording(deleteFile = true)
        stopPlayback()

        val tempFile = File.createTempFile("railguard_voice_", ".m4a", context.cacheDir)
        recordingFile = tempFile

        return try {
            val rec = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                MediaRecorder(context)
            } else {
                @Suppress("DEPRECATION")
                MediaRecorder()
            }
            rec.apply {
                setAudioSource(MediaRecorder.AudioSource.MIC)
                setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
                setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
                setAudioSamplingRate(16000)
                setAudioEncodingBitRate(64000)
                setOutputFile(tempFile.absolutePath)
                prepare()
                start()
            }
            recorder = rec
            true
        } catch (_: Exception) {
            stopRecording(deleteFile = true)
            false
        }
    }

    fun stopRecordingAndReadBytes(): ByteArray? {
        val currentFile = recordingFile
        try {
            recorder?.apply {
                stop()
                release()
            }
        } catch (_: Exception) {
            // Recorder may not have captured enough frames
        } finally {
            recorder = null
        }

        if (currentFile == null || !currentFile.exists()) return null
        return try {
            currentFile.readBytes()
        } catch (_: Exception) {
            null
        } finally {
            currentFile.delete()
            recordingFile = null
        }
    }

    fun stopRecording(deleteFile: Boolean = true) {
        try {
            recorder?.apply {
                stop()
                release()
            }
        } catch (_: Exception) {
            // Safe cleanup if recorder never started or already stopped
        } finally {
            recorder = null
            if (deleteFile) {
                recordingFile?.delete()
                recordingFile = null
            }
        }
    }

    suspend fun transcribeAndReply(
        audioBytes: ByteArray,
        languageCode: String = "en"
    ): VoiceTurnResult = withContext(Dispatchers.IO) {
        val transcript = transcribeAudioBytes(audioBytes, "m4a", languageCode)
        val (reply, providerLabel) = requestGroundedReply(transcript, languageCode)
        val (spokenFile, note) = synthesizeSpeechToFile(reply, languageCode)
        VoiceTurnResult(
            transcript = transcript,
            replyText = reply,
            providerLabel = providerLabel,
            spokenAudioFile = spokenFile,
            voiceErrorNote = note
        )
    }

    suspend fun processTextQuery(
        queryText: String,
        languageCode: String = "en"
    ): VoiceTurnResult = withContext(Dispatchers.IO) {
        val (reply, providerLabel) = requestGroundedReply(queryText, languageCode)
        val (spokenFile, note) = synthesizeSpeechToFile(reply, languageCode)
        VoiceTurnResult(
            transcript = queryText,
            replyText = reply,
            providerLabel = providerLabel,
            spokenAudioFile = spokenFile,
            voiceErrorNote = note
        )
    }

    fun playAudioFile(
        file: File,
        onCompletion: () -> Unit,
        onError: () -> Unit
    ) {
        stopPlayback()
        requestAudioFocus()
        try {
            val player = MediaPlayer().apply {
                setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                        .build()
                )
                setDataSource(file.absolutePath)
                setOnCompletionListener {
                    abandonAudioFocus()
                    onCompletion()
                }
                setOnErrorListener { _, _, _ ->
                    abandonAudioFocus()
                    onError()
                    true
                }
                prepare()
                start()
            }
            mediaPlayer = player
        } catch (_: Exception) {
            abandonAudioFocus()
            onError()
        }
    }

    fun stopPlayback() {
        try {
            mediaPlayer?.apply {
                if (isPlaying) stop()
                release()
            }
        } catch (_: Exception) {
            // Safe stop
        } finally {
            mediaPlayer = null
            abandonAudioFocus()
        }
    }

    fun releaseAll() {
        stopRecording(deleteFile = true)
        stopPlayback()
    }

    private fun requestAudioFocus() {
        val attrs = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
            .build()
        val req = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
            .setAudioAttributes(attrs)
            .build()
        focusRequest = req
        audioManager.requestAudioFocus(req)
    }

    private fun abandonAudioFocus() {
        focusRequest?.let { audioManager.abandonAudioFocusRequest(it) }
        focusRequest = null
    }

    private fun transcribeAudioBytes(
        audioBytes: ByteArray,
        format: String,
        languageCode: String
    ): String {
        val url = URL("$baseUrl/api/v1/voice/transcribe/base64")
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = 15000
            readTimeout = 20000
            doOutput = true
            setRequestProperty("Content-Type", "application/json")
        }

        val payload = JSONObject().apply {
            put("audio_base64", Base64.encodeToString(audioBytes, Base64.NO_WRAP))
            put("audio_format", format)
            put("language_code", languageCode)
        }

        OutputStreamWriter(conn.outputStream).use { it.write(payload.toString()) }

        val code = conn.responseCode
        val stream = if (code in 200..299) conn.inputStream else conn.errorStream
        val body = stream?.let { BufferedReader(InputStreamReader(it)).readText() } ?: "{}"
        conn.disconnect()

        val json = JSONObject(body)
        if (code !in 200..299) {
            throw IllegalStateException(json.optString("detail", "Speech recognition unavailable"))
        }
        return json.getString("text")
    }

    private fun requestGroundedReply(
        message: String,
        languageCode: String
    ): Pair<String, String> {
        return try {
            val url = URL("$baseUrl/api/v1/assistant/chat")
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15000
                readTimeout = 25000
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
            }

            val payload = JSONObject().apply {
                put("message", message)
                put("language_code", languageCode)
                put("history", JSONArray())
            }
            OutputStreamWriter(conn.outputStream).use { it.write(payload.toString()) }

            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val body = stream?.let { BufferedReader(InputStreamReader(it)).readText() } ?: "{}"
            conn.disconnect()

            if (code in 200..299) {
                val json = JSONObject(body)
                val reply = json.getString("response")
                val usedLlm = json.optBoolean("used_external_llm", false)
                val model = json.optString("model_used", "grounded")
                val label = if (usedLlm) "OpenRouter ($model)" else "Grounded Railway Records"
                reply to label
            } else {
                fallbackOfflineReply()
            }
        } catch (_: Exception) {
            fallbackOfflineReply()
        }
    }

    private fun synthesizeSpeechToFile(
        text: String,
        languageCode: String
    ): Pair<File?, String?> {
        return try {
            val url = URL("$baseUrl/api/v1/voice/speak")
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15000
                readTimeout = 25000
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
            }

            val payload = JSONObject().apply {
                put("text", text)
                put("language_code", languageCode)
                put("response_format", "wav")
            }
            OutputStreamWriter(conn.outputStream).use { it.write(payload.toString()) }

            val code = conn.responseCode
            if (code in 200..299) {
                val contentType = (conn.getHeaderField("Content-Type") ?: "").lowercase()
                val headerFmt = (conn.getHeaderField("X-Audio-Format") ?: "").lowercase()
                val ext = when {
                    headerFmt == "wav" || contentType.contains("wav") -> ".wav"
                    headerFmt == "mp3" || contentType.contains("mpeg") || contentType.contains("mp3") -> ".mp3"
                    headerFmt == "opus" || contentType.contains("opus") -> ".opus"
                    else -> ".wav"
                }
                val outFile = File.createTempFile("railguard_tts_", ext, context.cacheDir)
                conn.inputStream.use { input ->
                    FileOutputStream(outFile).use { output ->
                        input.copyTo(output)
                    }
                }
                val langNote = conn.getHeaderField("X-Language-Support-Note")
                conn.disconnect()
                outFile to langNote
            } else {
                val errBody = conn.errorStream?.let { BufferedReader(InputStreamReader(it)).readText() }
                conn.disconnect()
                val detail = try {
                    JSONObject(errBody ?: "{}").optString("detail", "")
                } catch (_: Exception) {
                    ""
                }
                null to (detail.ifBlank { "Voice synthesis unavailable — displaying written reply." })
            }
        } catch (_: Exception) {
            null to "Offline: showing written response."
        }
    }

    private fun fallbackOfflineReply(): Pair<String, String> =
        "Voice backend unavailable offline. Verified official railway helplines: 139 (RailMadad) and 112 (Emergency Police)." to "Offline Safety Fallback"
}
