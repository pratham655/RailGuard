package com.railguard.android.data.model

data class PassengerProfile(
    val userId: String,
    val email: String,
    val displayName: String,
    val preferredLanguage: String = "en",
    val isEmailVerified: Boolean = false,
    val authProvider: String = "local"
)

sealed class AuthState {
    object Guest : AuthState()
    object Loading : AuthState()
    data class Authenticated(val profile: PassengerProfile, val accessToken: String) : AuthState()
    data class Error(val message: String) : AuthState()
}
