package de.supaeasy.findmyhaystack.leftbehind

import android.content.Context
import android.util.AtomicFile
import java.io.File
import java.io.IOException
import org.json.JSONException

/** The configuration on disk, so the watch goes on after a restart without the app. */
object WatchStore {
    private var cached: WatchConfig? = null

    private fun file(context: Context) = AtomicFile(File(context.filesDir, "left_behind.json"))

    @Synchronized
    fun load(context: Context): WatchConfig {
        cached?.let { return it }
        val config = try {
            WatchConfig.fromJson(String(file(context).readFully()))
        } catch (_: IOException) {
            WatchConfig()
        } catch (_: JSONException) {
            WatchConfig()
        }
        cached = config
        return config
    }

    @Synchronized
    fun update(context: Context, change: (WatchConfig) -> WatchConfig) {
        val config = change(load(context))
        val file = file(context)
        val stream = file.startWrite()
        try {
            stream.write(config.toJson().toByteArray())
            file.finishWrite(stream)
        } catch (e: IOException) {
            file.failWrite(stream)
            throw e
        }
        cached = config
    }
}
