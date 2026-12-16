# TwinLab Android app

Native Kotlin + Jetpack Compose client for the TwinLab backend:
asset dashboard, per-asset live detail + 3D digital twin, and FCM push alerts
(replacing the old Twilio/WhatsApp channel).

Package `com.omnitex.twinlab` · minSdk 24 · targetSdk 35.

## First-time setup (Arham)

1. **Open `D:\TwinLab\android` in Android Studio.** These source files were
   authored outside the IDE. On first open, Android Studio will:
   - generate the Gradle wrapper JAR + `gradlew`/`gradlew.bat` (this repo only
     ships `gradle/wrapper/gradle-wrapper.properties`),
   - download Gradle 8.9, AGP 8.7.2, and SDK platform 35 if missing,
   - run the first sync.
   If sync fails on "SDK 35 not found", accept the prompt to install it.

2. **Run unit tests** (pure logic — no device needed):
   ```
   gradlew :app:testDebugUnitTest
   ```
   Covers `HealthStatusTest`, `WsMessageParsingTest`, `TwinMappingTest`.

3. **Run the app** on a device/emulator on the **same Wi-Fi as the backend**.
   First launch shows the Settings screen — enter `http://<laptop-LAN-IP>:8000`
   (not `localhost`).

   - Backend must be started with `uvicorn main:app --host 0.0.0.0 --port 8000`.
   - Find `<laptop-LAN-IP>` with `ipconfig | Select-String IPv4` (the Wi-Fi
     adapter's address, e.g. `192.168.1.7`).
   - One-time, in an **admin** PowerShell, open the port to the phone:
     ```
     New-NetFirewallRule -DisplayName "TwinLab 8000" -Direction Inbound `
       -LocalPort 8000 -Protocol TCP -Action Allow -Profile Private
     ```
   - Sanity check from the phone's browser:
     `http://<laptop-LAN-IP>:8000/health` → `{"status":"ok"}`.

## Firebase (push notifications)

Live — a Firebase project backs this app and push notifications are confirmed
working end to end (alert → `backend/push.py` → FCM → notification on device).

Setup, for a fresh environment (new machine, new Firebase project, etc.):

1. console.firebase.google.com → new project (Spark/free).
2. Add Android app, package `com.omnitex.twinlab` → download
   `google-services.json` → drop it in `android/app/` (gitignored).
3. Uncomment the `com.google.gms.google-services` line in **both**
   `build.gradle.kts` (root) and `app/build.gradle.kts`. Sync.
4. Project Settings → Service Accounts → generate a private key → save it as
   `backend/fcm-service-account.json` (gitignored) → `FCM_CREDENTIALS_FILE` in
   `backend/.env` already points at that filename.

If `google-services.json` or the service-account key is ever missing, the app
and backend both degrade gracefully — `FirebaseMessaging.getInstance()` calls
are wrapped in `runCatching`, and `push.py` no-ops without credentials.

## Layout

```
app/src/main/java/com/omnitex/twinlab/
  MainActivity.kt          nav host + Settings-URL gate + FCM deep-link
  TwinLabApp.kt            Application + AppContainer (manual DI)
  data/                    Models, TwinLabApi (Ktor REST), DeviceSocket (Ktor WS),
                           SettingsRepository (DataStore)
  domain/                  Health.healthStatus(), TwinMapping.stateFrom()
  push/                    TwinLabMessagingService, Notifications
  ui/                      Nav, settings/, assets/, detail/ (+ TwinView), alerts/, common/
app/src/main/assets/twin_rig.glb   3D model for the digital twin
app/src/test/                       JVM unit tests
```
