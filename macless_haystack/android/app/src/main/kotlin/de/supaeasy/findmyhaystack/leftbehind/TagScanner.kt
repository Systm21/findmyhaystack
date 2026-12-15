package de.supaeasy.findmyhaystack.leftbehind

import android.annotation.SuppressLint
import android.bluetooth.BluetoothManager
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.Handler
import android.os.ParcelUuid
import android.os.SystemClock
import android.util.Log

/** Listens for the tags. All calls and [onTag] run on the thread of [handler]. */
@SuppressLint("MissingPermission") // checked by the service before it starts
class TagScanner(private val context: Context, private val handler: Handler, private val onTag: (String) -> Unit) {
    @Volatile
    var matcher = TagMatcher(emptyList())

    /** The last start failed; the service shows it and tries again. */
    var failed = false
        private set

    private var mode: Int? = null
    private var startedAt = -PAUSE_MS

    private val adapter get() = (context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
    val isBluetoothOn get() = adapter?.isEnabled == true

    private val callback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult) {
            val record = result.scanRecord ?: return
            val tag = matcher.matchApple(record.getManufacturerSpecificData(APPLE))
                ?: matcher.matchGoogle(record.getServiceData(FIND_HUB)) ?: return
            handler.post { onTag(tag) }
        }

        override fun onScanFailed(errorCode: Int) {
            Log.w(TAG, "Bluetooth scan failed: $errorCode")
            handler.post {
                failed = true
                mode = null
            }
        }
    }

    /** Scans with [wanted] (ScanSettings.SCAN_MODE_…). Call it regularly, it also renews old scans. */
    fun ensure(wanted: Int) {
        val now = SystemClock.elapsedRealtime()
        val age = now - startedAt
        if (mode == wanted && age < RENEW_MS) return
        // Android ignores apps that start more than five scans in 30 seconds
        if (age < PAUSE_MS) return
        stop()
        startedAt = now
        try {
            val scanner = adapter?.bluetoothLeScanner ?: return
            scanner.startScan(FILTERS, ScanSettings.Builder().setScanMode(wanted).build(), callback)
            mode = wanted
            failed = false
        } catch (e: RuntimeException) { // Bluetooth went off in this moment, or a permission was taken away
            Log.w(TAG, "Bluetooth scan not started", e)
            failed = true
        }
    }

    fun stop() {
        if (mode == null) return
        mode = null
        try {
            adapter?.bluetoothLeScanner?.stopScan(callback)
        } catch (e: RuntimeException) {
            Log.w(TAG, "Bluetooth scan not stopped", e)
        }
    }

    private companion object {
        const val TAG = "LeftBehind"
        const val APPLE = 0x004C
        val FIND_HUB: ParcelUuid = ParcelUuid.fromString("0000FEAA-0000-1000-8000-00805F9B34FB")
        const val RENEW_MS = 15 * 60_000L // Android turns scans down after 30 minutes
        const val PAUSE_MS = 7_000L

        // With the screen off Android only delivers results of filtered scans
        val FILTERS: List<ScanFilter> = listOf(
            ScanFilter.Builder().setManufacturerData(APPLE, byteArrayOf(0x12, 0x19), byteArrayOf(-1, -1)).build(),
            // 40 and 41: the mask leaves out the last bit
            ScanFilter.Builder().setServiceData(FIND_HUB, byteArrayOf(0x40), byteArrayOf(-2)).build())
    }
}
