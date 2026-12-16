package de.supaeasy.findmyhaystack.leftbehind

/**
 * Knows which tags are near the phone, for other apps. Knows nothing about Android; the service
 * feeds it with sightings and passes the events on.
 *
 * A tag is near at its first sighting and gone once it was not heard for a while. After a start
 * nothing is known: a tag that does not show up then is reported as gone too, because the app may
 * have been stopped while the tag was near.
 */
class NearbyTracker {
    data class Event(val tagId: String, val near: Boolean)

    private class State(var lastSeen: Long, var near: Boolean? = null)

    private val states = LinkedHashMap<String, State>()

    /** The tags other apps want to know about. */
    fun follow(tagIds: Set<String>, now: Long): List<Event> {
        val dropped = states.filter { (id, state) -> id !in tagIds && state.near == true }.keys.map { Event(it, false) }
        states.keys.retainAll(tagIds)
        for (id in tagIds) states.getOrPut(id) { State(now) }
        return dropped
    }

    fun onSeen(tagId: String, now: Long): Event? {
        val state = states[tagId] ?: return null
        state.lastSeen = now
        if (state.near == true) return null
        state.near = true
        return Event(tagId, true)
    }

    fun update(now: Long): List<Event> = leave { it.near != false && now - it.lastSeen >= GONE_MS }

    /** Bluetooth or the watch went off: nobody can say that a tag is near. */
    fun reset(): List<Event> = leave { it.near == true }

    private fun leave(which: (State) -> Boolean): List<Event> =
        states.filterValues(which).map { (id, state) ->
            state.near = false
            Event(id, false)
        }

    companion object {
        /** A body or a bag can cover the signal for a moment. */
        const val GONE_MS = 2 * 60_000L
    }
}
