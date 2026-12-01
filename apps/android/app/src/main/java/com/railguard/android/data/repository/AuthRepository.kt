package com.railguard.android.data.repository

import com.railguard.android.core.auth.SecureTokenStorage
import com.railguard.android.data.model.AuthState
import com.railguard.android.data.model.PassengerProfile
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class AuthRepository(private val tokenStorage: SecureTokenStorage) {

    private val _authState = MutableStateFlow<AuthState>(AuthState.Guest)
    val authState: StateFlow<AuthState> = _authState.asStateFlow()

    init {
        checkStoredSession()
    }

    private fun checkStoredSession() {
        val token = tokenStorage.getToken()
        val userId = tokenStorage.getUserId()
        val email = tokenStorage.getUserEmail()
        val name = tokenStorage.getUserName()

        if (token != null && userId != null && email != null) {
            _authState.value = AuthState.Authenticated(
                profile = PassengerProfile(
                    userId = userId,
                    email = email,
                    displayName = name ?: email.substringBefore("@")
                ),
                accessToken = token
            )
        } else {
            _authState.value = AuthState.Guest
        }
    }

    fun setAuthenticated(profile: PassengerProfile, token: String) {
        tokenStorage.saveToken(
            token = token,
            userId = profile.userId,
            email = profile.email,
            name = profile.displayName
        )
        _authState.value = AuthState.Authenticated(profile, token)
    }

    fun signOut() {
        tokenStorage.clear()
        _authState.value = AuthState.Guest
    }

    fun isGuest(): Boolean = _authState.value is AuthState.Guest
}
