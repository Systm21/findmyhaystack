package de.supaeasy.findmyhaystack.leftbehind

import de.supaeasy.findmyhaystack.leftbehind.NearbyTracker.Event
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class NearbyTrackerTest {
    private val tracker = NearbyTracker()
    private val gone = NearbyTracker.GONE_MS

    @Test fun `tells once that a tag is near and once that it is gone`() {
        tracker.follow(setOf("scooter"), 0)
        assertEquals(Event("scooter", true), tracker.onSeen("scooter", 1_000))
        assertNull(tracker.onSeen("scooter", 5_000))
        assertEquals(emptyList<Event>(), tracker.update(5_000 + gone - 1))
        assertEquals(listOf(Event("scooter", false)), tracker.update(5_000 + gone))
        assertEquals(emptyList<Event>(), tracker.update(5_000 + 2 * gone))
        assertEquals(Event("scooter", true), tracker.onSeen("scooter", 5_000 + 3 * gone))
    }

    @Test fun `a short gap is not the end`() {
        tracker.follow(setOf("scooter"), 0)
        tracker.onSeen("scooter", 0)
        assertEquals(emptyList<Event>(), tracker.update(gone - 1_000))
        assertNull(tracker.onSeen("scooter", gone - 500))
        assertEquals(emptyList<Event>(), tracker.update(gone + 1_000))
    }

    @Test fun `a tag that does not show up after the start is gone`() {
        tracker.follow(setOf("scooter"), 1_000)
        assertEquals(emptyList<Event>(), tracker.update(gone))
        assertEquals(listOf(Event("scooter", false)), tracker.update(1_000 + gone))
        assertEquals(emptyList<Event>(), tracker.update(1_000 + 2 * gone))
    }

    @Test fun `Bluetooth off ends it at once`() {
        tracker.follow(setOf("scooter", "bag"), 0)
        tracker.onSeen("scooter", 1_000)
        assertEquals(listOf(Event("scooter", false)), tracker.reset())
        assertEquals(emptyList<Event>(), tracker.reset())
        assertEquals(Event("scooter", true), tracker.onSeen("scooter", 2_000))
    }

    @Test fun `a new choice keeps the others and ends the dropped ones`() {
        tracker.follow(setOf("scooter", "bag"), 0)
        tracker.onSeen("scooter", 1_000)
        tracker.onSeen("bag", 1_000)
        assertEquals(listOf(Event("bag", false)), tracker.follow(setOf("scooter"), 2_000))
        assertNull(tracker.onSeen("scooter", 3_000))
        assertNull(tracker.onSeen("bag", 3_000))
    }
}
