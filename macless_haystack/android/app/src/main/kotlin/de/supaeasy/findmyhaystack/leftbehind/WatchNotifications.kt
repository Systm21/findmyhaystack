package de.supaeasy.findmyhaystack.leftbehind

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.text.format.DateUtils
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import de.supaeasy.findmyhaystack.MainActivity
import de.supaeasy.findmyhaystack.R
import java.util.Locale

@SuppressLint("MissingPermission") // without the permission Android just does not show anything
class WatchNotifications(private val context: Context) {
    private val manager = NotificationManagerCompat.from(context)

    init {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val system = context.getSystemService(NotificationManager::class.java)
            system.createNotificationChannel(
                NotificationChannel(ALERTS, "Tag left behind", NotificationManager.IMPORTANCE_HIGH).apply {
                    description = "When you move away from a tag"
                    enableVibration(true)
                })
            system.createNotificationChannel(
                NotificationChannel(STATUS, "Watching tags", NotificationManager.IMPORTANCE_LOW).apply {
                    description = "Shown while the app listens for your tags"
                    setShowBadge(false)
                })
        }
    }

    /** The permanent notification Android requires; [problem] explains why the watch cannot work right now. */
    fun status(tags: List<WatchedTag>, problem: String?): Notification {
        val purpose = if (tags.any { it.alert } || tags.isEmpty()) "You are told when you leave one behind"
        else "Other apps are told when one is nearby"
        return NotificationCompat.Builder(context, STATUS)
            .setSmallIcon(R.drawable.ic_stat_tag)
            .setContentTitle(problem ?: "Watching ${tags.size} ${if (tags.size == 1) "tag" else "tags"}")
            .setContentText(if (problem == null) purpose else "Tags may not be noticed")
            .setContentIntent(openApp(null))
            .setOngoing(true).setSilent(true).setShowWhen(false)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .build()
    }

    fun updateStatus(tags: List<WatchedTag>, problem: String?) = manager.notify(STATUS_ID, status(tags, problem))

    fun showLeftBehind(tag: WatchedTag, place: Position, seenAt: Long) {
        val coordinates = String.format(Locale.US, "%.6f,%.6f", place.latitude, place.longitude)
        val map = PendingIntent.getActivity(
            context, tag.id.hashCode(),
            Intent(Intent.ACTION_VIEW, Uri.parse("geo:$coordinates?q=$coordinates(${Uri.encode(tag.name)})")), FLAGS)
        val time = DateUtils.formatDateTime(context, seenAt, DateUtils.FORMAT_SHOW_TIME)
        manager.notify(tag.id, ALERT_ID, NotificationCompat.Builder(context, ALERTS)
            .setSmallIcon(R.drawable.ic_stat_tag)
            .setContentTitle("${tag.name} left behind")
            .setContentText("Last with you at $time")
            .setContentIntent(openApp(tag.id))
            .addAction(0, "Show place", map)
            .addAction(0, "Never here", neverHere(tag, place))
            .setAutoCancel(true)
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .build())
    }

    fun cancelLeftBehind(tagId: String) = manager.cancel(tagId, ALERT_ID)

    private fun neverHere(tag: WatchedTag, place: Position): PendingIntent {
        val intent = Intent(context, LeftBehindService::class.java).setAction(LeftBehindService.ACTION_ADD_PLACE)
            .setData(tagUri(tag.id))
            .putExtra(LeftBehindService.EXTRA_TAG, tag.id)
            .putExtra(LeftBehindService.EXTRA_LATITUDE, place.latitude)
            .putExtra(LeftBehindService.EXTRA_LONGITUDE, place.longitude)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
            PendingIntent.getForegroundService(context, 0, intent, FLAGS)
        else PendingIntent.getService(context, 0, intent, FLAGS)
    }

    private fun openApp(tagId: String?): PendingIntent = PendingIntent.getActivity(
        context, 0,
        Intent(context, MainActivity::class.java).setAction(Intent.ACTION_MAIN)
            .setData(tagId?.let(::tagUri)).putExtra(LeftBehindService.EXTRA_TAG, tagId)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP), FLAGS)

    /** Makes the intents of different tags different for Android. */
    private fun tagUri(tagId: String): Uri = Uri.fromParts("tag", tagId, null)

    companion object {
        const val STATUS_ID = 1
        private const val ALERT_ID = 2
        private const val ALERTS = "left_behind"
        private const val STATUS = "watching"
        private const val FLAGS = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    }
}
