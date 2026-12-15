package de.supaeasy.findmyhaystack.leftbehind

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.PowerManager

/** What Android wants the user to allow for the watch. */
object WatchPermissions {
    fun bluetooth(): List<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S)
            listOf(Manifest.permission.BLUETOOTH_SCAN) else emptyList()

    fun notifications(): List<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
            listOf(Manifest.permission.POST_NOTIFICATIONS) else emptyList()

    val location = listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)

    /** Needed to go on after a restart of the phone; has to be asked for after [location]. */
    fun backgroundLocation(): List<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q)
            listOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION) else emptyList()

    fun has(context: Context, permissions: List<String>) =
        permissions.all { context.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }

    fun hasLocation(context: Context) = has(context, listOf(Manifest.permission.ACCESS_FINE_LOCATION))

    fun canWatch(context: Context) = has(context, bluetooth()) && hasLocation(context)

    fun ignoresBatteryOptimization(context: Context) =
        (context.getSystemService(Context.POWER_SERVICE) as PowerManager)
            .isIgnoringBatteryOptimizations(context.packageName)
}
