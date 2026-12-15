package de.supaeasy.findmyhaystack.leftbehind

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.Looper
import android.util.Log

/** Follows the position of the phone, sparingly or closely. */
@SuppressLint("MissingPermission") // checked by the service before it starts
class PhonePosition(context: Context, private val looper: Looper, private val onPosition: (Position) -> Unit) {
    private val manager = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
    private var close: Boolean? = null

    val isOn: Boolean
        get() = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) manager.isLocationEnabled
        else manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER) ||
            manager.isProviderEnabled(LocationManager.GPS_PROVIDER)

    private val listener = object : LocationListener {
        override fun onLocationChanged(location: Location) = onPosition(Position(
            location.latitude, location.longitude,
            if (location.hasAccuracy()) location.accuracy.toDouble() else 100.0,
            location.elapsedRealtimeNanos / 1_000_000))

        // Abstract before Android 11
        override fun onProviderEnabled(provider: String) = Unit
        override fun onProviderDisabled(provider: String) = Unit

        @Deprecated("Deprecated in Java")
        override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) = Unit
    }

    /** [closely]: a tag is missing, so find out soon whether the phone moves away. */
    fun follow(closely: Boolean) {
        if (close == closely) return
        stop()
        close = closely
        for (provider in providers(closely)) {
            try {
                manager.requestLocationUpdates(
                    provider, if (closely) 10_000L else 60_000L, if (closely) 10f else 40f, listener, looper)
            } catch (e: RuntimeException) {
                Log.w("LeftBehind", "No positions from $provider", e)
            }
        }
    }

    private fun providers(closely: Boolean): List<String> {
        val known = manager.allProviders
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && LocationManager.FUSED_PROVIDER in known) {
            return listOf(LocationManager.FUSED_PROVIDER)
        }
        return listOfNotNull(LocationManager.NETWORK_PROVIDER, LocationManager.PASSIVE_PROVIDER,
            LocationManager.GPS_PROVIDER.takeIf { closely }).filter { it in known }
    }

    fun stop() {
        if (close == null) return
        manager.removeUpdates(listener)
        close = null
    }
}
