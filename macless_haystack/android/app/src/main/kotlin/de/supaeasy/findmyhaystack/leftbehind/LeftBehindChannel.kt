package de.supaeasy.findmyhaystack.leftbehind

import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import org.json.JSONArray

/** The connection between the Flutter part of the app and the watch. */
class LeftBehindChannel(private val activity: Activity, messenger: BinaryMessenger) : MethodChannel.MethodCallHandler {
    private val channel = MethodChannel(messenger, "findmyhaystack/left_behind").also { it.setMethodCallHandler(this) }
    private var openedTag: String? = null
    private var permissionSteps = ArrayDeque<List<String>>()
    private var permissionResult: MethodChannel.Result? = null

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "state" -> {
                // The app is open now, which Android may have waited for
                if (!LeftBehindService.isRunning || LeftBehindService.needsApp) LeftBehindService.sync(activity)
                result.success(state())
            }
            "setTags" -> {
                val tags = JSONArray(call.arguments as String).objects().map(WatchedTag::fromJson)
                store(result) { it.copy(tags = tags) }
            }
            "setPlaces" -> {
                val places = JSONArray(call.arguments as String).objects().map(SafePlace::fromJson)
                store(result) { it.copy(places = places) }
            }
            // One question after the other, so the user sees what each one is for
            "requestPermissions" -> request(result,
                WatchPermissions.notifications(), WatchPermissions.bluetooth(), WatchPermissions.location)
            "requestBackgroundLocation" -> request(result, WatchPermissions.backgroundLocation())
            "openAppSettings" -> open(result, Intent(
                Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", activity.packageName, null)))
            "openBatterySettings" -> open(result, Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            "takeOpenedTag" -> {
                result.success(openedTag)
                openedTag = null
            }
            else -> result.notImplemented()
        }
    }

    private fun store(result: MethodChannel.Result, change: (WatchConfig) -> WatchConfig) {
        WatchStore.update(activity, change)
        LeftBehindService.sync(activity)
        result.success(state())
    }

    private fun open(result: MethodChannel.Result, intent: Intent) {
        activity.startActivity(intent)
        result.success(null)
    }

    private fun state(): Map<String, Any?> = mapOf(
        "supported" to activity.packageManager.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH_LE),
        "running" to (LeftBehindService.isRunning && !LeftBehindService.needsApp),
        "bluetooth" to WatchPermissions.has(activity, WatchPermissions.bluetooth()),
        "location" to WatchPermissions.hasLocation(activity),
        "backgroundLocation" to WatchPermissions.has(activity, WatchPermissions.backgroundLocation()),
        "notifications" to WatchPermissions.has(activity, WatchPermissions.notifications()),
        "battery" to WatchPermissions.ignoresBatteryOptimization(activity),
        "places" to JSONArray(WatchStore.load(activity).places.map { it.toJson() }).toString(),
        "lastSeen" to HashMap(LeftBehindService.lastSeen))

    private fun request(result: MethodChannel.Result, vararg steps: List<String>) {
        permissionResult?.success(state()) // a second request replaces the first
        permissionResult = result
        permissionSteps = ArrayDeque(steps.toList())
        nextPermissionStep()
    }

    private fun nextPermissionStep() {
        while (permissionSteps.isNotEmpty()) {
            val step = permissionSteps.removeFirst()
            if (!WatchPermissions.has(activity, step)) {
                activity.requestPermissions(step.toTypedArray(), REQUEST_CODE)
                return
            }
        }
        LeftBehindService.sync(activity)
        permissionResult?.success(state())
        permissionResult = null
    }

    /** Returns true if the answer belongs to the watch. */
    fun onPermissionResult(requestCode: Int): Boolean {
        if (requestCode != REQUEST_CODE) return false
        nextPermissionStep()
        return true
    }

    /** The user tapped a notification; the app shows that tag. */
    fun onIntent(intent: Intent?) {
        openedTag = intent?.getStringExtra(LeftBehindService.EXTRA_TAG) ?: return
        intent.removeExtra(LeftBehindService.EXTRA_TAG)
        channel.invokeMethod("openTag", null)
    }

    fun dispose() = channel.setMethodCallHandler(null)

    private companion object {
        const val REQUEST_CODE = 4711
    }
}
