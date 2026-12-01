"use client";

import React, { createContext, useContext, useState, useEffect } from "react";

export interface NotificationPreferences {
  sms_alerts: boolean;
  whatsapp_alerts: boolean;
  delay_threshold_minutes: number;
  arrival_wake_up_lead_minutes: number;
}

export interface AccessibilityPreferences {
  wheelchair_assistance_required: boolean;
  high_contrast_ui: boolean;
  large_text: boolean;
}

export interface UserResponse {
  user_id: string;
  email: string;
  display_name: string;
  auth_provider: "local" | "google";
  is_email_verified: boolean;
  preferred_language: string;
  notification_preferences: NotificationPreferences;
  accessibility_preferences: AccessibilityPreferences;
  created_at_utc: string;
}

interface AuthContextType {
  user: UserResponse | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, displayName: string, preferredLanguage?: string) => Promise<void>;
  loginWithGoogle: (idToken: string) => Promise<void>;
  logout: () => Promise<void>;
  updateProfile: (updates: Partial<UserResponse>) => Promise<void>;
  deleteAccount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Restore token and check profile on mount
  useEffect(() => {
    const savedToken = typeof window !== "undefined" ? localStorage.getItem("railguard_token") : null;
    if (savedToken) {
      setToken(savedToken);
      fetchProfile(savedToken).finally(() => setIsLoading(false));
    } else {
      setIsLoading(false);
    }
  }, []);

  const fetchProfile = async (authToken: string) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
        headers: {
          Authorization: `Bearer ${authToken}`,
        },
      });
      if (res.ok) {
        const data = await res.json();
        setUser(data);
      } else {
        // Token expired or invalid
        localStorage.removeItem("railguard_token");
        setToken(null);
        setUser(null);
      }
    } catch {
      // In offline / network glitch mode, retain token without crashing
    }
  };

  const login = async (email: string, password: string) => {
    const res = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({}));
      throw new Error(errorData.detail || "Invalid email or password");
    }

    const data = await res.json();
    setToken(data.access_token);
    setUser(data.user);
    if (typeof window !== "undefined") {
      localStorage.setItem("railguard_token", data.access_token);
    }
  };

  const register = async (email: string, password: string, displayName: string, preferredLanguage = "en") => {
    const res = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email,
        password,
        display_name: displayName,
        preferred_language: preferredLanguage,
      }),
    });

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({}));
      throw new Error(errorData.detail || "Failed to register account");
    }

    const data = await res.json();
    setToken(data.access_token);
    setUser(data.user);
    if (typeof window !== "undefined") {
      localStorage.setItem("railguard_token", data.access_token);
    }
  };

  const loginWithGoogle = async (idToken: string) => {
    const res = await fetch(`${API_BASE_URL}/api/v1/auth/google`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id_token: idToken }),
    });

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({}));
      throw new Error(errorData.detail || "Google authentication failed");
    }

    const data = await res.json();
    setToken(data.access_token);
    setUser(data.user);
    if (typeof window !== "undefined") {
      localStorage.setItem("railguard_token", data.access_token);
    }
  };

  const logout = async () => {
    try {
      if (token) {
        await fetch(`${API_BASE_URL}/api/v1/auth/logout`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
        });
      }
    } catch {
      // Ignore network errors on logout
    } finally {
      setUser(null);
      setToken(null);
      if (typeof window !== "undefined") {
        localStorage.removeItem("railguard_token");
      }
    }
  };

  const updateProfile = async (updates: Partial<UserResponse>) => {
    if (!token) return;
    const res = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(updates),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to update profile");
    }

    const updated = await res.json();
    setUser(updated);
  };

  const deleteAccount = async () => {
    if (!token) return;
    const res = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!res.ok) {
      throw new Error("Failed to delete account");
    }

    await logout();
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!user,
        isLoading,
        login,
        register,
        loginWithGoogle,
        logout,
        updateProfile,
        deleteAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}

export function useOptionalAuth(): AuthContextType | null {
  return useContext(AuthContext) || null;
}
