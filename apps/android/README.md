# RailGuard Android Application

Native Android implementation of RailGuard using Kotlin and Jetpack Compose.

## 🛠️ Technology Stack
- **Language**: Kotlin 2.1
- **UI Toolkit**: Jetpack Compose (BOM 2025.02) + Material 3
- **Local Persistence**: Room Database (with `JourneyDao` & `JourneyEntity`)
- **Safety Alarms**: `AlarmManager.setAlarmClock()` + `BootReceiver`
- **Background Tasks**: AndroidX WorkManager
- **Architecture**: MVI / MVVM with Kotlin Coroutines & Flow
- **Push Messaging**: Firebase Cloud Messaging (FCM)
- **Target OS**: Android 8.0 (API 26) through Android 15 (API 35)

---

## 🚀 Android Studio Setup Guide

### 1. Requirements
- **Android Studio**: Ladybug (2024.2+) or Meerkat (2024.3+)
- **JDK**: Java 17+ (embedded within Android Studio or OpenJDK 17)
- **Android SDK**: Build-Tools 35.0.0, SDK Platform 35

### 2. Opening the Project
1. Launch Android Studio.
2. Click **Open** and select the folder:
   ```text
   RailGuard/apps/android
   ```
3. Wait for Gradle sync to complete. Gradle will download plugins and dependencies defined in `gradle/libs.versions.toml`.

### 3. Permissions Setup
On Android 13+ (API 33) and Android 14+ (API 34):
- **Exact Alarms**: The app requests `SCHEDULE_EXACT_ALARM` and `USE_EXACT_ALARM`. For testing destination alarms on emulator/device, verify in `Settings > Apps > RailGuard > Alarms & Reminders` that permission is granted.
- **Notifications**: Notification permission (`POST_NOTIFICATIONS`) must be accepted when prompted on first launch to receive heads-up wake-up alerts.
- **Location**: Background location is optional and only requested when station geofencing is enabled.

### 4. Running the App
- Connect an Android device with USB debugging enabled, or launch an Android Virtual Device (AVD) running API 34/35.
- Select `app` in the run configuration dropdown and click **Run** (Shift + F10).
