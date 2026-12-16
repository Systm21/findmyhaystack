package de.supaeasy.findmyhaystack.leftbehind

import org.json.JSONArray
import org.json.JSONObject

/** A tag to watch and what it sends by Bluetooth. Only public identifiers, no private keys. */
data class WatchedTag(
    val id: String,
    val name: String,
    /** Bytes 6..27 of every Apple advertisement key (hex); the first six are in the Bluetooth address. */
    val appleKeys: Set<String>,
    /** Google ephemeral identifiers (hex): one for a static tag, those of the next weeks for a rolling one. */
    val googleIds: Set<String>,
    /** Until when [googleIds] are known (unix time in ms), null if they do not change. */
    val googleIdsUntil: Long?,
    /** Tell the user when the tag stays behind. */
    val alert: Boolean = true,
    /** Tell other apps when the tag is near or gone. */
    val share: Boolean = false,
) {
    /** False if a rolling Google-only tag outlived its known identifiers: the app must fetch new ones. */
    fun isRecognizable(now: Long) =
        appleKeys.isNotEmpty() || googleIds.isNotEmpty() && (googleIdsUntil == null || now < googleIdsUntil)

    fun toJson(): JSONObject = JSONObject()
        .put("id", id).put("name", name)
        .put("appleKeys", JSONArray(appleKeys)).put("googleIds", JSONArray(googleIds))
        .put("googleIdsUntil", googleIdsUntil ?: JSONObject.NULL)
        .put("alert", alert).put("share", share)

    companion object {
        fun fromJson(json: JSONObject) = WatchedTag(
            json.getString("id"), json.getString("name"),
            json.optJSONArray("appleKeys").strings(), json.optJSONArray("googleIds").strings(),
            if (json.isNull("googleIdsUntil")) null else json.getLong("googleIdsUntil"),
            json.optBoolean("alert", true), json.optBoolean("share", false))
    }
}

/** A place where tags may stay behind, such as home. */
data class SafePlace(val name: String, val latitude: Double, val longitude: Double, val radius: Double) {
    fun toJson(): JSONObject = JSONObject()
        .put("name", name).put("latitude", latitude).put("longitude", longitude).put("radius", radius)

    companion object {
        const val DEFAULT_RADIUS = 150.0

        fun fromJson(json: JSONObject) = SafePlace(
            json.getString("name"), json.getDouble("latitude"), json.getDouble("longitude"),
            json.optDouble("radius", DEFAULT_RADIUS))
    }
}

data class WatchConfig(val tags: List<WatchedTag> = emptyList(), val places: List<SafePlace> = emptyList()) {
    fun toJson(): String = JSONObject()
        .put("tags", JSONArray(tags.map { it.toJson() }))
        .put("places", JSONArray(places.map { it.toJson() })).toString()

    companion object {
        fun fromJson(text: String): WatchConfig {
            val json = JSONObject(text)
            return WatchConfig(
                json.optJSONArray("tags").objects().map(WatchedTag::fromJson),
                json.optJSONArray("places").objects().map(SafePlace::fromJson))
        }
    }
}

private fun JSONArray?.strings(): Set<String> =
    if (this == null) emptySet() else (0 until length()).mapTo(HashSet()) { getString(it) }

internal fun JSONArray?.objects(): List<JSONObject> =
    if (this == null) emptyList() else (0 until length()).map { getJSONObject(it) }
