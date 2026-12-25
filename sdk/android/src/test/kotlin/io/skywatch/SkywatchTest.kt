package io.skywatch

import java.io.File
import java.io.IOException
import kotlinx.coroutines.test.runTest
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

// Android's own JSONArray cannot be looped over.
private fun JSONArray.items() = List(length()) { get(it) }

private val file = JSONObject(File("../test-vectors.json").readText())
private val vectors = file.getJSONArray("messages").items().map { it as JSONObject }

@OptIn(ExperimentalStdlibApi::class)
private fun JSONObject.message() = getString("message").hexToByteArray()

private fun vector(name: String) = vectors.first { it.getString("name") == name }.message()

/** The names in the file: camelCase, and "tcasAdvisory" for TCAS_ADVISORY. */
private fun camel(name: String) =
    name.lowercase().replace(Regex("_(.)")) { it.groupValues[1].uppercase() }

/** Everything as text, so that numbers compare whatever their type. */
private fun show(value: Any?): String = when (value) {
    null, JSONObject.NULL -> "null"
    is Number -> value.toDouble().toString()
    is Enum<*> -> camel(value.name)
    is JSONArray -> value.items().joinToString(",", transform = ::show)
    is Iterable<*> -> value.joinToString(",", transform = ::show)
    is ShortArray -> value.joinToString(",", transform = ::show)
    else -> value.toString()
}

class SkywatchTest {
    @Test
    fun decodesEveryMessage() {
        for (vector in vectors) {
            val message = decode(vector.message()).single()
            val expected = vector.getJSONObject("expected")
            val fields = message.javaClass.declaredFields.filter { !it.isSynthetic }.onEach { it.isAccessible = true }
            assertEquals(vector.getString("type"), message.javaClass.simpleName.replaceFirstChar(Char::lowercase))
            assertEquals(
                vector.getString("name"),
                expected.keys().asSequence().toSet().associateWith { show(expected[it]) }.toSortedMap(),
                fields.associate { it.name to show(it[message]) }.toSortedMap(),
            )
        }
    }

    @Test
    fun buildsTheCommandsTheFirmwareExpects() {
        val built = listOf(
            Commands.getHello(),
            Commands.subscribe(Subscription.entries.toSet()),
            Commands.tune(120_500_000),
            Commands.scan(listOf(118_000_000, 121_500_000)),
            Commands.setSquelch(10),
            Commands.setGain(Gain.LOW),
        )
        file.getJSONArray("commands").items().forEachIndexed { i, expected ->
            assertArrayEquals((expected as JSONObject).message(), built[i])
        }
    }

    @Test
    fun skipsDamagedAndUnknownMessages() {
        val packet = byteArrayOf(0x7F, 1, 0, 0x01, 2, 1, 0) + vector("hello") + byteArrayOf(1, 9, 1)
        assertEquals(1, decode(packet).size)
        for (vector in vectors.map { it.message() })
            for (cut in vector.indices) assertTrue(decode(vector.copyOf(cut)).isEmpty())
    }

    private class FakeReceiver(var code: Byte = 0, val protocol: Byte = 1) : Connection {
        lateinit var packet: (ByteArray) -> Unit
        lateinit var drop: (Throwable?) -> Unit
        var silent = false
        override fun listen(onPacket: (ByteArray) -> Unit, onClose: (Throwable?) -> Unit) {
            packet = onPacket
            drop = onClose
        }

        override suspend fun send(packet: ByteArray) {
            if (silent) return drop(IOException("out of range"))
            this.packet(
                if (packet[0] == 0x80.toByte()) byteArrayOf(1, 5, protocol, 0, 1, 0, 0x42)
                else byteArrayOf(0x40, 2, packet[0], code),
            )
        }

        override fun close() {}
    }

    @Test
    fun followsContacts() = runTest {
        val receiver = FakeReceiver()
        val client = SkywatchClient.start(receiver)
        assertEquals("B", client.state.value.hello?.hardwareRevision)
        receiver.packet(vector("aircraft with everything") + vector("drone with everything"))
        val aircraft = client.state.value.aircraft.getValue("1090:3C65AC")
        assertEquals(4.2, aircraft.positionAge(aircraft.atMillis + 3000)!!, 1e-9)
        assertEquals("1581F4FEST01", client.state.value.drones[7]?.contact?.id)
        receiver.packet(vector("aircraft gone") + vector("drone gone"))
        assertTrue(client.state.value.run { this.aircraft.isEmpty() && this.drones.isEmpty() })
        receiver.packet(vector("aircraft with nothing known"))
        assertNull(client.state.value.aircraft.values.single().positionAge())
    }

    @Test
    fun refusedCommandsAndLostConnectionsThrow() = runTest {
        val receiver = FakeReceiver()
        val client = SkywatchClient.start(receiver)
        receiver.code = 3
        assertEquals(ResultCode.OUT_OF_RANGE, runCatching { client.tune(1) }.exceptionOrNull().let { (it as CommandException).code })
        receiver.silent = true
        assertEquals("out of range", runCatching { client.voiceOff() }.exceptionOrNull()?.message)
        assertEquals("Not connected", runCatching { client.voiceOff() }.exceptionOrNull()?.message)
        val newer = runCatching { SkywatchClient.start(FakeReceiver(protocol = 2)) }.exceptionOrNull()
        assertTrue(newer!!.message!!.contains("Update this app"))
    }
}
