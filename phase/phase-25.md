# Phase 25 — Android: fix list-scroll crash (SceneView view reuse)

## Goal
First on-device test of the Phase 21/22 Android work (realme RMX3830, Android 15) crashed the app when the
machine list was scrolled. Fix it at the root, re-run the same scroll test, and fix the two cosmetic problems
seen in the same session (black thumbnails, single-line truncated names).

## Structure & steps
Evidence (2026-12-17): two crashes, both on list scroll.
1. native `SIGSEGV` in `libgltfio-jni.so`, 55 ms after a row's SurfaceView disconnected.
2. `IllegalStateException: Calling method on destroyed View` at `SceneView.setScene` (Scene.kt:238, in the `update` block), via `setContentWithReuse`.

Root cause (from SceneView 2.2.1 `Scene.kt`): `Scene` passes `onReset = {}` to `AndroidView`, which makes it reusable.
In a LazyColumn a scrolled-off row is deactivated, so `rememberView/rememberScene/...` destroy their Filament objects,
but Compose keeps the old `SceneView` and reuses it; `factory` is not re-run and `update` touches the destroyed `View`.

Steps:
1. `ui/twin/NonReusableScene.kt`: copy of `Scene` without `onReset`.
2. `ui/twin/Twin3D.kt`: call it instead of `Scene`.
3. Rebuild, install, repeat the scroll test (>= 15 up/down cycles) + open/close detail + Alerts + Settings.
4. Only then: black thumbnails and name truncation (separate commits).

## Start commands
```powershell
$jdk = 'C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot'
$env:JAVA_HOME = $jdk; $env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"; $env:Path = "$jdk\bin;$env:Path"
cd D:\TwinLab\android
.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug --console=plain --no-daemon
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" install -r app\build\outputs\apk\debug\app-debug.apk
```
(Needs a `android/app/google-services.json`; a gitignored placeholder is enough for everything except push.)

## Expected outcome
- 15+ scroll cycles on the phone with no crash (`adb shell pidof com.omnitex.twinlab` still returns a pid; crash buffer empty).
- Unit tests still 10/10.

---
## Status: crash fixed and verified on device; memory growth found and NOT fixed (phase stays open)

Tested on a realme RMX3830 (Android 15), 2026-12-17.

**Crash fix (shipped in the working tree, uncommitted):** `NonReusableScene.kt` (SceneView's `Scene` minus `onReset`) used by `Twin3D`.
Stock `Scene` + no cleanup crashed on scroll cycle 1 (`Calling method on destroyed Renderer`); with the copy, 30 scroll
cycles while a machine's status flipped 10 times, 8 list->detail->list trips and 3 Alerts/Settings round trips ran on one process, crash buffer empty.
Unit tests 10/10.

**Phase 22's asset cleanup removed (second, separate crash).** `modelNode.destroy()` + `modelLoader.destroyModel(asset)` in
`onDispose` crashes natively in `libgltfio-jni.so` (SIGSEGV, fault addr 0x2a8, same pc every time). Variants tried, all crashed:

| Variant | Crashed at |
|---|---|
| original (node.destroy + destroyModel, posted) | scroll cycle 3 |
| destroyModel only, asset captured up front | cycle 1 |
| destroyModel after the SceneView is released / after the swap commit | cycle 6 |

Three failed fixes -> stopped. Needs a symbolized native trace (Filament release symbols) before another attempt.

**NOT fixed: native memory grows on every screen change.** Native heap 68 MB at launch -> 1.18 GB after ~25 screen changes
(each list rebuild adds ~25-60 MB; Graphics 205 -> 296 MB; 17 compositor layers for the app). Scrolling alone does not grow it
(30 cycles = +0.4 MB). This matches the `Watermark Pressure` low-memory kill seen earlier. Cause not isolated; suspects are the
never-freed glTF assets / Filament objects created each time the list screen is rebuilt. Next step: a controlled experiment
(skip the ModelNode and re-measure per list rebuild) to split "assets" from "views/engine".

**Other findings:** LTE round trip to api.omnitex.app was 2.4-4.6 s (Ktor timeouts 5 s connect / 8 s request) -> first load needs retries;
over Wi-Fi it loads. Black thumbnails seen after the first crash did not reappear. Android list names are still single-line (Phase 23 fixed web only).
Test aids: `adb reverse tcp:8000 tcp:8000` + app Backend URL `http://127.0.0.1:8000` gives a deterministic link (restore the default afterwards).
