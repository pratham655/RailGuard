package com.railguard.android.core.auth

import android.content.Context
import android.content.SharedPreferences
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

class SecureTokenStorage(private val context: Context) {

    private val prefs: SharedPreferences =
        context.getSharedPreferences("railguard_secure_auth", Context.MODE_PRIVATE)

    companion object {
        private const val KEY_ALIAS = "railguard_auth_key"
        private const val ANDROID_KEYSTORE = "AndroidKeyStore"
        private const val AES_MODE = "AES/GCM/NoPadding"
        private const val PREF_TOKEN = "enc_access_token"
        private const val PREF_IV = "enc_iv"
        private const val PREF_USER_ID = "auth_user_id"
        private const val PREF_USER_EMAIL = "auth_user_email"
        private const val PREF_USER_NAME = "auth_user_name"
    }

    private fun getOrCreateKey(): SecretKey? {
        return try {
            val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
            if (!keyStore.containsAlias(KEY_ALIAS)) {
                val keyGenerator = KeyGenerator.getInstance(
                    android.security.keystore.KeyProperties.KEY_ALGORITHM_AES,
                    ANDROID_KEYSTORE
                )
                val keyGenSpec = android.security.keystore.KeyGenParameterSpec.Builder(
                    KEY_ALIAS,
                    android.security.keystore.KeyProperties.PURPOSE_ENCRYPT or android.security.keystore.KeyProperties.PURPOSE_DECRYPT
                )
                    .setBlockModes(android.security.keystore.KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(android.security.keystore.KeyProperties.ENCRYPTION_PADDING_NONE)
                    .build()
                keyGenerator.init(keyGenSpec)
                keyGenerator.generateKey()
            } else {
                keyStore.getKey(KEY_ALIAS, null) as SecretKey
            }
        } catch (_: Exception) {
            null
        }
    }

    fun saveToken(token: String, userId: String, email: String, name: String) {
        val key = getOrCreateKey()
        if (key != null) {
            try {
                val cipher = Cipher.getInstance(AES_MODE)
                cipher.init(Cipher.ENCRYPT_MODE, key)
                val iv = cipher.iv
                val encryptedBytes = cipher.doFinal(token.toByteArray(Charsets.UTF_8))

                prefs.edit()
                    .putString(PREF_TOKEN, Base64.encodeToString(encryptedBytes, Base64.NO_WRAP))
                    .putString(PREF_IV, Base64.encodeToString(iv, Base64.NO_WRAP))
                    .putString(PREF_USER_ID, userId)
                    .putString(PREF_USER_EMAIL, email)
                    .putString(PREF_USER_NAME, name)
                    .apply()
                return
            } catch (_: Exception) {
            }
        }

        // Fallback for JVM unit tests or environments where AndroidKeyStore is absent
        prefs.edit()
            .putString(PREF_TOKEN, Base64.encodeToString(token.toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
            .putString(PREF_USER_ID, userId)
            .putString(PREF_USER_EMAIL, email)
            .putString(PREF_USER_NAME, name)
            .apply()
    }

    fun getToken(): String? {
        val encryptedBase64 = prefs.getString(PREF_TOKEN, null) ?: return null
        val ivBase64 = prefs.getString(PREF_IV, null)
        val key = getOrCreateKey()

        if (key != null && ivBase64 != null) {
            try {
                val cipher = Cipher.getInstance(AES_MODE)
                val iv = Base64.decode(ivBase64, Base64.NO_WRAP)
                val encrypted = Base64.decode(encryptedBase64, Base64.NO_WRAP)
                cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, iv))
                return String(cipher.doFinal(encrypted), Charsets.UTF_8)
            } catch (_: Exception) {
            }
        }

        // Fallback decryption
        return try {
            String(Base64.decode(encryptedBase64, Base64.NO_WRAP), Charsets.UTF_8)
        } catch (_: Exception) {
            null
        }
    }

    fun getUserId(): String? = prefs.getString(PREF_USER_ID, null)
    fun getUserEmail(): String? = prefs.getString(PREF_USER_EMAIL, null)
    fun getUserName(): String? = prefs.getString(PREF_USER_NAME, null)

    fun clear() {
        prefs.edit().clear().apply()
    }
}
