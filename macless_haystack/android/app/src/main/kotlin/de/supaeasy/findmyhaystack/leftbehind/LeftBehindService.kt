package de.supaeasy.findmyhaystack.leftbehind

import android.app.Service
import android.bluetooth.BluetoothAdapter
import android.bluetooth.le.ScanSettings
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.location.LocationManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.PowerManager
import android.os.SystemClock
import android.util.Log
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import de.supaeasy.findmyhaystack.leftbehind.LeftBehindDetector.Mode
import java.util.concurrent.ConcurrentHashMap

/**
 * Listens for the watched tags in the background. Tells the user when one stays behind, and other
 * apps when one is near or gone.
 */
class LeftBehindService : Service() {
    // Everything below happens on this thread, except for the callbacks of Service
    private val thread = HandlerThread("left-behind").apply { start() }
    private val handler = Handler(thread.looper)
    private val detector = LeftBehindDetector()
    private val nearby = NearbyTracker()
    private var config = WatchConfig()
    private var shownStatus: Pair<Int, String?>? = null
    private var blind = false

    private lateinit var notifications: WatchNotifications
    private lateinit var scanner: TagScanner
    private lateinit var position: PhonePosition
    private lateinit var wakeLock: PowerManager.WakeLock

    private val systemChanges = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            handler.post(::check)
        }
    }

    private val ticker = object : Runnable {
        override fun run() {
            check()
            handler.postDelayed(this, TICK_MS)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        notifications = WatchNotifications(this)
        scanner = TagScanner(this, handler, ::onTag)
        position = PhonePosition(this, thread.looper) {
            detector.onPosition(it)
            check()
        }
        wakeLock = (getSystemService(POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "FindMyHaystack:left-behind")
            .apply { setReferenceCounted(false) }
        ContextCompat.registerReceiver(this, systemChanges, IntentFilter().apply {
            addAction(BluetoothAdapter.ACTION_STATE_CHANGED)
            addAction(LocationManager.MODE_CHANGED_ACTION)
            addAction(LocationManager.PROVIDERS_CHANGED_ACTION)
        }, ContextCompat.RECEIVER_EXPORTED)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_ADD_PLACE) addPlace(intent)
        val config = WatchStore.load(this)
        val started = goForeground(config)
        if (!started || config.tags.isEmpty() || !WatchPermissions.canWatch(this)) {
            stopSelf()
            return START_NOT_STICKY
        }
        isRunning = true
        handler.post {
            // Still with the old names
            tellApps(nearby.follow(config.tags.filter { it.share }.mapTo(HashSet()) { it.id }, SystemClock.elapsedRealtime()))
            this.config = config
            shownStatus = null
            scanner.matcher = TagMatcher(config.tags)
            detector.places = config.places
            detector.retain(config.tags.filter { it.alert }.mapTo(HashSet()) { it.id })
            handler.removeCallbacks(ticker)
            ticker.run()
        }
        return START_STICKY
    }

    /** Android wants to see the notification after every start, also before stopping again. */
    private fun goForeground(config: WatchConfig): Boolean {
        // Without "Location all the time" Android refuses the location after a restart until the app
        // was open. The service then runs without it and says so in its notification.
        for (withLocation in listOf(true, false)) {
            val types = when {
                Build.VERSION.SDK_INT < Build.VERSION_CODES.Q -> 0
                withLocation -> ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION or
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE
                else -> ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE
            }
            try {
                ServiceCompat.startForeground(this, WatchNotifications.STATUS_ID,
                    notifications.status(config.tags, if (withLocation) null else NEEDS_APP), types)
                needsApp = !withLocation
                return true
            } catch (e: RuntimeException) {
                Log.w(TAG, "The watch cannot start ${if (withLocation) "with" else "without"} location: ${e.message}")
            }
        }
        return false
    }

    override fun onDestroy() {
        isRunning = false
        unregisterReceiver(systemChanges)
        handler.removeCallbacksAndMessages(null)
        handler.post {
            tellApps(nearby.reset())
            scanner.stop()
            position.stop()
            if (wakeLock.isHeld) wakeLock.release()
            thread.quitSafely()
        }
        super.onDestroy()
    }

    private fun onTag(tagId: String) {
        val now = SystemClock.elapsedRealtime()
        if (config.tags.any { it.id == tagId && it.alert }) detector.onSeen(tagId, now)
        nearby.onSeen(tagId, now)?.let { tellApps(listOf(it)) }
        lastSeen[tagId] = System.currentTimeMillis()
        check()
    }

    /** Runs on every event; the timer alone would pause while the phone sleeps. */
    private fun check() {
        showStatus()
        if (needsApp || !scanner.isBluetoothOn || !position.isOn) {
            // Nothing is known about the tags now, so start afresh later
            if (!blind) detector.reset()
            tellApps(nearby.reset())
            blind = true
            scanner.stop()
            position.stop()
            if (wakeLock.isHeld) wakeLock.release()
            return
        }
        blind = false

        val now = SystemClock.elapsedRealtime()
        tellApps(nearby.update(now))
        val outcome = detector.update(now)
        outcome.foundAgain.forEach(notifications::cancelLeftBehind)
        for (alert in outcome.alerts) {
            val tag = config.tags.firstOrNull { it.id == alert.tagId } ?: continue
            Log.i(TAG, "A tag was left behind")
            notifications.showLeftBehind(tag, alert.place, System.currentTimeMillis() - (now - alert.lastSeen))
        }
        // Other apps only want to know whether the tag is near, not where
        if (config.tags.any { it.alert }) position.follow(closely = outcome.mode != Mode.CALM) else position.stop()
        if (outcome.mode == Mode.CONFIRM) {
            scanner.ensure(ScanSettings.SCAN_MODE_LOW_LATENCY)
            wakeLock.acquire(WAKE_MS)
        } else {
            scanner.ensure(ScanSettings.SCAN_MODE_LOW_POWER)
            if (wakeLock.isHeld) wakeLock.release()
        }
    }

    /** For automation apps such as MacroDroid or Tasker. Any app can receive this, so it only carries the name. */
    private fun tellApps(events: List<NearbyTracker.Event>) {
        for (event in events) {
            val tag = config.tags.firstOrNull { it.id == event.tagId } ?: continue
            Log.i(TAG, if (event.near) "A shared tag is near" else "A shared tag is gone")
            sendBroadcast(Intent(if (event.near) ACTION_TAG_NEARBY else ACTION_TAG_GONE).putExtra(EXTRA_NAME, tag.name))
        }
    }

    private fun showStatus() {
        val outdated = config.tags.filterNot { it.isRecognizable(System.currentTimeMillis()) }
        val problem = when {
            needsApp -> NEEDS_APP
            !scanner.isBluetoothOn -> "Bluetooth is off"
            !position.isOn -> "Location is off"
            scanner.failed -> "Bluetooth does not respond"
            outdated.isNotEmpty() -> "Open the app to update ${outdated.joinToString { it.name }}"
            else -> null
        }
        val status = config.tags.size to problem
        if (status == shownStatus) return
        shownStatus = status
        notifications.updateStatus(config.tags, status.second)
    }

    /** "Never here" in the notification. */
    private fun addPlace(intent: Intent) {
        val latitude = intent.getDoubleExtra(EXTRA_LATITUDE, Double.NaN)
        val longitude = intent.getDoubleExtra(EXTRA_LONGITUDE, Double.NaN)
        if (latitude.isNaN() || longitude.isNaN()) return
        WatchStore.update(this) { config ->
            val names = config.places.mapTo(HashSet()) { it.name }
            val name = generateSequence(1) { it + 1 }.map { "Place $it" }.first { it !in names }
            config.copy(places = config.places + SafePlace(name, latitude, longitude, SafePlace.DEFAULT_RADIUS))
        }
        intent.getStringExtra(EXTRA_TAG)?.let(notifications::cancelLeftBehind)
    }

    companion object {
        private const val TAG = "LeftBehind"
        private const val TICK_MS = 10_000L
        private const val WAKE_MS = 45_000L
        private const val NEEDS_APP = "Open the app to go on watching"

        const val ACTION_ADD_PLACE = "de.supaeasy.findmyhaystack.ADD_SAFE_PLACE"
        const val EXTRA_TAG = "leftBehindTag"
        const val EXTRA_LATITUDE = "latitude"
        const val EXTRA_LONGITUDE = "longitude"

        @Volatile
        var isRunning = false
            private set

        // Part of the README: other apps depend on these names
        const val ACTION_TAG_NEARBY = "de.supaeasy.findmyhaystack.TAG_NEARBY"
        const val ACTION_TAG_GONE = "de.supaeasy.findmyhaystack.TAG_GONE"
        const val EXTRA_NAME = "name"

        /** Runs, but may only watch again once the app was open. */
        @Volatile
        var needsApp = false
            private set

        /** When each tag was last near the phone (unix time), since the app process started. */
        val lastSeen = ConcurrentHashMap<String, Long>()

        /** Starts, updates or stops the watch according to the stored configuration. */
        fun sync(context: Context) {
            val intent = Intent(context, LeftBehindService::class.java)
            if (WatchStore.load(context).tags.isEmpty() || !WatchPermissions.canWatch(context)) {
                context.stopService(intent)
                return
            }
            try {
                ContextCompat.startForegroundService(context, intent)
            } catch (e: IllegalStateException) { // Android 12+: not from the background
                Log.w(TAG, "The watch cannot start now", e)
            }
        }
    }
}

/** Goes on after a restart of the phone or an update of the app. */
class WatchRestarter : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            LeftBehindService.sync(context)
        }
    }
}
