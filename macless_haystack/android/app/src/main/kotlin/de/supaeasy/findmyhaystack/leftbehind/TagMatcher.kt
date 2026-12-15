package de.supaeasy.findmyhaystack.leftbehind

/** Tells which watched tag a Bluetooth advertisement comes from. */
class TagMatcher(tags: List<WatchedTag>) {
    private val apple = HashMap<String, String>()
    private val google = HashMap<String, String>()

    init {
        for (tag in tags) {
            tag.appleKeys.forEach { apple[it.lowercase()] = tag.id }
            tag.googleIds.forEach { google[it.lowercase()] = tag.id }
        }
    }

    /** [data] is the manufacturer data of Apple (0x004C): 12 19 <status> <key bytes 6..27> … */
    fun matchApple(data: ByteArray?): String? {
        if (data == null || data.size < 25 || data[0] != 0x12.toByte() || data[1] != 0x19.toByte()) return null
        return apple[hex(data, 3, 22)]
    }

    /** [data] is the service data of 0xFEAA: 40 or 41 (Find Hub frame) <20 byte identifier> … */
    fun matchGoogle(data: ByteArray?): String? {
        if (data == null || data.size < 21 || (data[0] != 0x40.toByte() && data[0] != 0x41.toByte())) return null
        return google[hex(data, 1, 20)]
    }

    private fun hex(data: ByteArray, from: Int, length: Int): String {
        val out = CharArray(length * 2)
        for (i in 0 until length) {
            val value = data[from + i].toInt() and 0xFF
            out[i * 2] = DIGITS[value shr 4]
            out[i * 2 + 1] = DIGITS[value and 15]
        }
        return String(out)
    }

    private companion object {
        const val DIGITS = "0123456789abcdef"
    }
}
