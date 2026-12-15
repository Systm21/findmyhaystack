package de.supaeasy.findmyhaystack.leftbehind

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TagMatcherTest {
    private val key = (0 until 28).joinToString("") { "%02x".format(it + 0xA0) }
    private val eid = "232a011c6bc63a05fe20be8b336d4a0b9f670c45"
    private val tag = WatchedTag("zoey", "Zoey", setOf(key.substring(12)), setOf(eid), null)
    private val matcher = TagMatcher(listOf(tag))

    private fun bytes(hex: String) = hex.chunked(2).map { it.toInt(16).toByte() }.toByteArray()

    @Test fun `recognizes the frames of the firmware`() {
        assertEquals("zoey", matcher.matchApple(bytes("1219" + "10" + key.substring(12) + "02" + "00")))
        assertEquals("zoey", matcher.matchGoogle(bytes("41" + eid + "00")))
        assertEquals("zoey", matcher.matchGoogle(bytes("40$eid")))
    }

    @Test fun `ignores others and broken frames`() {
        assertNull(matcher.matchApple(bytes("1219" + "10" + "00".repeat(22) + "0200")))
        assertNull(matcher.matchApple(bytes("1002" + "10" + key.substring(12) + "0200")))
        assertNull(matcher.matchApple(bytes("12191000")))
        assertNull(matcher.matchApple(null))
        assertNull(matcher.matchGoogle(bytes("41" + "00".repeat(20))))
        assertNull(matcher.matchGoogle(bytes("10$eid")))
        assertNull(matcher.matchGoogle(ByteArray(0)))
    }

    @Test fun `config survives being stored`() {
        val config = WatchConfig(
            listOf(tag, WatchedTag("velo", "Velo \"rot\"", emptySet(), setOf(eid), 1_800_000_000_000)),
            listOf(SafePlace("Zuhause", 47.35, 8.71, 150.0)))
        assertEquals(config, WatchConfig.fromJson(config.toJson()))
        assertEquals(WatchConfig(), WatchConfig.fromJson("{}"))
    }

    @Test fun `rolling google tags need fresh identifiers`() {
        val velo = WatchedTag("velo", "Velo", emptySet(), setOf(eid), 5_000)
        assertTrue(velo.isRecognizable(4_999))
        assertFalse(velo.isRecognizable(5_000))
        assertTrue(velo.copy(appleKeys = setOf("aa")).isRecognizable(9_999))
    }
}
