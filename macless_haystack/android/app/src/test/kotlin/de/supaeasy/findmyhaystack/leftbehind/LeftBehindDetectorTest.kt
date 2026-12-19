package de.supaeasy.findmyhaystack.leftbehind

import de.supaeasy.findmyhaystack.leftbehind.LeftBehindDetector.Alert
import de.supaeasy.findmyhaystack.leftbehind.LeftBehindDetector.Mode
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Everyday situations, played second by second. */
class LeftBehindDetectorTest {
    private val home = SafePlace("Home", 47.3500, 8.7100, 150.0)
    private val detector = LeftBehindDetector(listOf(home))
    private var now = 1_000_000L
    private var meters = 5_000.0 // distance from home, northwards
    private val alerts = ArrayList<Pair<Long, Alert>>()
    private val found = ArrayList<String>()
    private val modes = ArrayList<Mode>()

    private fun position(accuracy: Double = 20.0) =
        Position(home.latitude + meters / 111_195.0, home.longitude, accuracy, now)

    /** [speed] in m/s. A tag is seen every [seenEvery] seconds if it is near. */
    private fun play(minutes: Double, speed: Double = 0.0, near: Boolean, seenEvery: Int = 10,
                     accuracy: Double = 20.0, positionEvery: Int = 60, tag: String = "zoey") {
        for (second in 1..(minutes * 60).toInt()) {
            now += 1_000
            meters += speed
            // Like Android with a minimum distance: a resting phone reports nothing
            if (second % positionEvery == 0 && speed != 0.0) detector.onPosition(position(accuracy))
            if (near && second % seenEvery == 0) {
                val asked = detector.needsPosition
                detector.onSeen(tag, now)
                // Only now the service asks Android, which first tells where the phone is
                if (!asked) detector.onPosition(position(accuracy))
            }
            if (second % 5 == 0) {
                val outcome = detector.update(now)
                outcome.alerts.forEach { alerts.add(now to it) }
                found.addAll(outcome.foundAgain)
                modes.add(outcome.mode)
            }
        }
    }

    private fun startAt(metersFromHome: Double) {
        meters = metersFromHome
        detector.onPosition(position())
    }

    @Test fun `left in a cafe`() {
        startAt(5_000.0)
        play(20.0, near = true)
        val leaving = now
        val cafe = meters
        play(0.5, speed = 1.4, near = true)
        play(10.0, speed = 1.4, near = false)
        assertEquals(1, alerts.size)
        val (time, alert) = alerts.single()
        assertEquals("zoey", alert.tagId)
        assertTrue("after ${(time - leaving) / 1000} s", time - leaving in 120_000..300_000)
        assertTrue(alert.place.distanceTo(home.latitude + cafe / 111_195.0, home.longitude) < 80)
        assertTrue(Mode.SUSPECT in modes && Mode.CONFIRM in modes)
    }

    @Test fun `taken along on a walk`() {
        startAt(5_000.0)
        play(60.0, speed = 1.4, near = true)
        assertTrue(alerts.isEmpty() && Mode.CONFIRM !in modes)
    }

    @Test fun `bag muffles the signal for almost two minutes while driving`() {
        startAt(5_000.0)
        play(10.0, speed = 14.0, near = true)
        play(1.9, speed = 14.0, near = false)
        play(5.0, speed = 14.0, near = true)
        assertTrue(alerts.isEmpty())
    }

    @Test fun `stays at home`() {
        startAt(20.0)
        play(120.0, near = true)
        play(30.0, speed = 1.4, near = false)
        assertTrue(alerts.isEmpty())
    }

    @Test fun `cat walks away while the phone stays, then the phone leaves`() {
        startAt(5_000.0)
        play(60.0, near = true)
        play(40.0, near = false)
        play(20.0, speed = 1.4, near = false)
        assertTrue(alerts.isEmpty())
    }

    @Test fun `walking past the parked bike`() {
        startAt(5_000.0)
        play(5.0, speed = 1.4, near = false)
        play(1.0, speed = 1.4, near = true)
        play(20.0, speed = 1.4, near = false)
        assertTrue(alerts.isEmpty())
    }

    @Test fun `left on the train right after a ride`() {
        startAt(5_000.0)
        play(3.0, speed = 25.0, near = true)
        play(8.0, speed = 1.4, near = false)
        assertEquals(1, alerts.size)
    }

    @Test fun `alarm only once, taken back when the tag is found, then armed again`() {
        startAt(5_000.0)
        play(10.0, near = true)
        play(30.0, speed = 1.4, near = false)
        assertEquals(1, alerts.size)
        play(8.0, near = true)
        assertEquals(listOf("zoey"), found)
        play(10.0, speed = 1.4, near = false)
        assertEquals(2, alerts.size)
    }

    @Test fun `a position that jumps while the phone rests is no departure`() {
        startAt(5_000.0)
        play(20.0, near = true)
        play(3.0, near = false)
        meters += 160
        detector.onPosition(position(accuracy = 180.0))
        meters -= 160
        play(5.0, near = false)
        assertTrue(alerts.isEmpty())
    }

    @Test fun `bluetooth switched off on the way`() {
        startAt(5_000.0)
        play(10.0, speed = 1.4, near = true)
        detector.reset()
        play(15.0, speed = 1.4, near = false)
        assertTrue(alerts.isEmpty())
    }

    @Test fun `the position is only needed while a tag is around`() {
        play(10.0, speed = 1.4, near = false)
        assertFalse(detector.needsPosition)
        play(10.0, speed = 1.4, near = true)
        assertTrue(detector.needsPosition)
        play(40.0, speed = 1.4, near = false)
        assertFalse(detector.needsPosition)
    }

    @Test fun `a position from long ago does not make a parked bike a companion`() {
        startAt(5_000.0)
        play(1.0, near = true)
        play(31.0, near = false)
        meters += 3_000
        play(1.0, speed = 1.4, near = true)
        play(20.0, speed = 1.4, near = false)
        assertTrue(alerts.isEmpty())
    }

    @Test fun `without any position there is no alarm`() {
        for (minute in 1..40) {
            now += 60_000
            if (minute <= 20) detector.onSeen("zoey", now)
            alerts.addAll(detector.update(now).alerts.map { now to it })
        }
        assertTrue(alerts.isEmpty())
    }

    @Test fun `one of two tags stays behind`() {
        startAt(5_000.0)
        for (minute in 1..10) {
            play(0.5, near = true, tag = "zoey"); play(0.5, near = true, tag = "keys")
        }
        play(15.0, speed = 1.4, near = true, tag = "keys")
        assertEquals(listOf("zoey"), alerts.map { it.second.tagId })
    }
}
