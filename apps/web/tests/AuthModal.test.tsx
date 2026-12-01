import { describe, it, expect, vi } from "vitest";
import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { AuthModal } from "@/components/AuthModal";
import { UserProfileModal } from "@/components/UserProfileModal";
import { AuthProvider } from "@/lib/auth";

describe("AuthModal Component", () => {
  it("renders sign in form, google option, and guest browsing disclaimer", () => {
    render(
      <AuthProvider>
        <AuthModal isOpen={true} onClose={() => {}} defaultMode="login" />
      </AuthProvider>
    );

    // Title and guest notice
    expect(screen.getByText(/Sign In to RailGuard/i)).toBeDefined();
    expect(screen.getByText(/Guest Browsing:/i)).toBeDefined();
    expect(screen.getByText(/Continue with Google/i)).toBeDefined();

    // Inputs
    expect(screen.getByPlaceholderText(/name@example.in/i)).toBeDefined();
    expect(screen.getByPlaceholderText(/••••••••/i)).toBeDefined();

    // Switch to Register tab
    const registerTab = screen.getByRole("button", { name: /Create Account/i });
    fireEvent.click(registerTab);

    // Now passenger display name input should be present
    expect(screen.getByPlaceholderText(/Ramesh Kumar/i)).toBeDefined();
    expect(screen.getByText(/Preferred Language/i)).toBeDefined();
  });

  it("switches to forgot password mode", () => {
    render(
      <AuthProvider>
        <AuthModal isOpen={true} onClose={() => {}} defaultMode="login" />
      </AuthProvider>
    );

    const forgotBtn = screen.getByText(/Forgot password\?/i);
    fireEvent.click(forgotBtn);

    expect(screen.getByText(/Reset Password/i)).toBeDefined();
    expect(screen.getByRole("button", { name: /Send Reset Instructions/i })).toBeDefined();
  });
});
