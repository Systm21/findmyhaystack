package de.supaeasy.findmyhaystack.leftbehind

import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/** Where the phone was at [time] (monotonic ms); [accuracy] in meters. */
data class Position(val latitude: Double, val longitude: Double, val accuracy: Double, val time: Long) {
    fun distanceTo(latitude: Double, longitude: Double): Double {
        val dLat = Math.toRadians(latitude - this.latitude)
        val dLon = Math.toRadians(longitude - this.longitude)
        val a = sin(dLat / 2).pow(2) +
            cos(Math.toRadians(this.latitude)) * cos(Math.toRadians(latitude)) * sin(dLon / 2).pow(2)
        return 2 * 6_371_000.0 * asin(min(1.0, sqrt(a)))
    }

    fun distanceTo(other: Position) = distanceTo(other.latitude, other.longitude)
}

/**
 * Decides when a tag has been left behind. Knows nothing about Android; the service feeds it with
 * sightings and positions and asks with [update].
 *
 * A tag is left behind if
 *  - it was with the phone before: near it for a while or moved along with it. A parked bike one
 *    walks past does not count;
 *  - it has not been seen for a while, also not in a final thorough search;
 *  - the phone has moved away from the place where it last saw the tag. If the phone stays and the
 *    tag disappears, someone took the tag, or its battery is empty;
 *  - that place is not a safe place.
 */
class LeftBehindDetector(var places: List<SafePlace> = emptyList()) {

    enum class Mode {
        /** Everything is there: save power. */
        CALM,
        /** A tag is missing: find out soon whether the phone moves away. */
        SUSPECT,
        /** The phone has moved away: search thoroughly before raising the alarm. */
        CONFIRM,
    }

    data class Alert(val tagId: String, val place: Position, val lastSeen: Long)

    data class Outcome(val mode: Mode, val alerts: List<Alert>, val foundAgain: List<String>)

    private class Encounter(val firstSeen: Long, var start: Position?) {
        var lastSeen = firstSeen
        /** The phone has moved this far while the tag was with it. */
        var travelled = 0.0
        var confirmSince: Long? = null

        val isCompanion get() = lastSeen - firstSeen >= COMPANION_MS || travelled >= AWAY_METERS
    }

    private val encounters = HashMap<String, Encounter>()
    private val alerted = HashSet<String>()
    private val foundAgain = ArrayList<String>()
    private val positions = ArrayDeque<Position>()

    /** Without a tag around, nobody needs to know where the phone is. */
    val needsPosition get() = encounters.isNotEmpty()

    fun onSeen(tagId: String, now: Long) {
        if (alerted.remove(tagId)) foundAgain.add(tagId)
        val known = encounters[tagId]
        if (known == null || now - known.lastSeen > FORGET_MS) {
            encounters[tagId] = Encounter(now, positions.lastOrNull())
            return
        }
        known.lastSeen = now
        known.confirmSince = null
        val here = positions.lastOrNull()
        val start = known.start ?: here.also { known.start = it } // the first position comes after the first sighting
        if (start != null && here != null && here.time >= known.firstSeen) {
            val uncertainty = start.accuracy + here.accuracy
            known.travelled = max(known.travelled, start.distanceTo(here) - uncertainty)
        }
    }

    fun onPosition(position: Position) {
        if (position.accuracy > USELESS_ACCURACY) return
        positions.lastOrNull()?.let { if (position.time <= it.time) return } // several sources can overtake each other
        positions.addLast(position)
        while (positions.size > 1 && position.time - positions.first().time > FORGET_MS) {
            // Keep one older position: it is where a resting phone still is
            if (position.time - positions[1].time <= FORGET_MS) break
            positions.removeFirst()
        }
    }

    /** Bluetooth or the watch was off, so nothing is known about what happened meanwhile. */
    fun reset() {
        encounters.clear()
        positions.clear()
    }

    /** Tags that are no longer watched. */
    fun retain(tagIds: Set<String>) {
        encounters.keys.retainAll(tagIds)
        alerted.retainAll(tagIds)
    }

    fun update(now: Long): Outcome {
        var mode = Mode.CALM
        val alerts = ArrayList<Alert>()
        val iterator = encounters.entries.iterator()
        while (iterator.hasNext()) {
            val (tagId, encounter) = iterator.next()
            val missing = now - encounter.lastSeen
            if (missing < MISSING_MS) continue
            if (missing > FORGET_MS || !encounter.isCompanion) {
                // Gone without the phone moving away, or it never was with the phone
                if (missing > FORGET_MS) iterator.remove()
                continue
            }
            val place = positionAt(encounter.lastSeen)
            if (place != null && isSafe(place)) continue
            val here = positions.lastOrNull()
            val away = place != null && here != null && here.time > encounter.lastSeen &&
                here.distanceTo(place) >= AWAY_METERS + min(here.accuracy + place.accuracy, MAX_UNCERTAINTY)
            if (!away) {
                encounter.confirmSince = null
                mode = maxOf(mode, Mode.SUSPECT)
                continue
            }
            val since = encounter.confirmSince ?: now.also { encounter.confirmSince = it }
            if (now - since < CONFIRM_MS) {
                mode = Mode.CONFIRM
                continue
            }
            alerts.add(Alert(tagId, place, encounter.lastSeen))
            alerted.add(tagId)
            iterator.remove()
        }
        if (!needsPosition) positions.clear() // outdated when the next tag shows up
        return Outcome(mode, alerts, ArrayList(foundAgain).also { foundAgain.clear() })
    }

    /** The position closest in time; a phone that reports nothing new has not moved. */
    private fun positionAt(time: Long): Position? {
        val before = positions.lastOrNull { it.time <= time }
        val after = positions.firstOrNull { it.time > time }
        if (before == null || after == null) return before ?: after
        // While resting the last position is old but right, so prefer it unless the next one is very close in time
        return if (after.time - time < abs(time - before.time) && after.time - time <= CLOSE_IN_TIME_MS) after else before
    }

    private fun isSafe(place: Position) =
        places.any { place.distanceTo(it.latitude, it.longitude) <= it.radius + min(place.accuracy, MAX_UNCERTAINTY) }

    companion object {
        const val MISSING_MS = 90_000L
        const val CONFIRM_MS = 30_000L
        const val COMPANION_MS = 5 * 60_000L
        const val FORGET_MS = 30 * 60_000L
        const val CLOSE_IN_TIME_MS = 20_000L
        const val AWAY_METERS = 120.0
        const val MAX_UNCERTAINTY = 100.0
        const val USELESS_ACCURACY = 500.0
    }
}
