package io.skywatch

import java.nio.BufferUnderflowException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Locale

/** Read all messages in one packet. Skips what is damaged or unknown. */
fun decode(packet: ByteArray): List<Message> = buildList {
    var at = 0
    while (at + 2 <= packet.size) {
        val size = packet[at + 1].toInt() and 0xFF
        if (at + 2 + size > packet.size) break
        val payload = ByteBuffer.wrap(packet, at + 2, size).slice().order(ByteOrder.LITTLE_ENDIAN)
        try {
            read(packet[at].toInt() and 0xFF, payload)?.let(::add)
        } catch (_: BufferUnderflowException) {
            // too short
        }
        at += 2 + size
    }
}

private fun ByteBuffer.u8() = get().toInt() and 0xFF
private fun ByteBuffer.u16() = short.toInt() and 0xFFFF
private fun ByteBuffer.u32() = int.toLong() and 0xFFFFFFFF
private fun ByteBuffer.raw(size: Int) = ByteArray(size).also(::get)
private fun ByteBuffer.degrees() = int / 1e7
private fun ByteBuffer.age() = u16().let { if (it == 0xFFFF) null else it / 10.0 }
private fun ByteBuffer.quiet() = u16().let { if (it == 0xFFFF) null else it }

private fun text(bytes: ByteArray) =
    String(bytes, Charsets.US_ASCII).substringBefore('\u0000').trim()

/** A later firmware may send values that this version has no name for. */
private inline fun <reified T : Enum<T>> named(value: Int): T =
    enumValues<T>().getOrElse(value) { enumValues<T>()[0] }

private inline fun <reified T : Enum<T>> named(bits: Int, all: Array<T> = enumValues()): Set<T> =
    all.filterTo(mutableSetOf()) { bits shr it.ordinal and 1 == 1 }

private class AircraftId(b: ByteBuffer) {
    val address = String.format(Locale.ROOT, "%06X", b.int)
    val source = if (b.u8() == 1) "978" else "1090"
    val kind = b.u8()
    val id = listOfNotNull(source, kind.takeIf { it != 0 }, address).joinToString(":")
}

private fun read(type: Int, b: ByteBuffer): Message? = when (type) {
    0x01 -> Hello(b.u8(), "${b.u8()}.${b.u8()}.${b.u8()}", b.u8().toChar().toString())
    0x02 -> Status(
        b.u32(), named(b.u8()), named(b.u8()), named(b.u8()), b.quiet(), b.quiet(), b.u16(),
        b.u16(), b.u32(),
    )
    0x10 -> readAircraft(b)
    0x11 -> AircraftGone(AircraftId(b).id)
    0x20 -> readDrone(b)
    0x21 -> DroneGone(b.u16())
    0x30 -> readAudio(b)
    0x31 -> Voice(b.u32(), named(b.u8()), b.u8(), b.u8(), named(b.u8()))
    0x40 -> Result(b.u8(), ResultCode.entries.getOrElse(b.u8()) { ResultCode.UNKNOWN })
    else -> null // from a later version
}

private fun readAircraft(b: ByteBuffer): Aircraft {
    val id = AircraftId(b)
    val known = b.u16()
    fun <T> ifKnown(bit: Int, value: T): T? = value.takeIf { known shr bit and 1 == 1 }
    val flags = named<AircraftFlag>(b.u16(), enumValues())
    // Arguments with names are still read in the order they are written in.
    return Aircraft(
        id = id.id,
        address = id.address,
        source = id.source,
        addressKind = id.kind,
        flags = flags,
        latitude = ifKnown(0, b.degrees()),
        longitude = ifKnown(0, b.degrees()),
        baroAltitudeFeet = ifKnown(1, b.int),
        gnssAltitudeFeet = ifKnown(2, b.int),
        directionDegrees = ifKnown(3, b.u16()),
        speedKnots = ifKnown(4, b.u16()),
        verticalRateFeetPerMinute = ifKnown(5, b.short.toInt()),
        squawk = ifKnown(7, String.format(Locale.ROOT, "%04d", b.u16())),
        category = b.u8(),
        integrity = ifKnown(8, b.u8()),
        signalDbm = b.get().toInt(),
        seenAgeSeconds = b.age(),
        positionAgeSeconds = b.age(),
        callsign = ifKnown(6, text(b.raw(8))),
    )
}

private fun readDrone(b: ByteBuffer): Drone {
    val track = b.u16()
    val idKind = named<DroneIdKind>(b.u8())
    val craftKind = b.u8()
    val rawId = b.raw(20)
    val links = named<DroneLink>(b.u8(), enumValues())
    val known = b.u16()
    fun <T> ifKnown(bit: Int, value: T): T? = value.takeIf { known shr bit and 1 == 1 }
    val isText = idKind == DroneIdKind.SERIAL || idKind == DroneIdKind.REGISTRATION
    val id = if (isText) text(rawId) else rawId.joinToString("") { String.format(Locale.ROOT, "%02x", it) }
    return Drone(
        track = track,
        id = ifKnown(0, id),
        idKind = idKind,
        craftKind = craftKind,
        links = links,
        status = named(b.u8()),
        latitude = ifKnown(1, b.degrees()),
        longitude = ifKnown(1, b.degrees()),
        altitudeMeters = ifKnown(2, b.int / 10.0),
        heightMeters = ifKnown(3, b.int / 10.0),
        heightAboveGround = known shr 9 and 1 == 1,
        directionDegrees = ifKnown(5, b.u16()),
        speedMetersPerSecond = ifKnown(4, b.u16() / 100.0),
        verticalSpeedMetersPerSecond = ifKnown(6, b.short / 100.0),
        operatorKind = named(b.u8()),
        operatorLatitude = ifKnown(7, b.degrees()),
        operatorLongitude = ifKnown(7, b.degrees()),
        operatorAltitudeMeters = ifKnown(8, b.int / 10.0),
        signalDbm = b.get().toInt(),
        seenAgeSeconds = b.age(),
        positionAgeSeconds = b.age(),
    )
}

private val STEPS = intArrayOf(
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73,
    80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494,
    544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499,
    2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487,
    12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
)
private val INDEX_CHANGE = intArrayOf(-1, -1, -1, -1, 2, 4, 6, 8)

/** IMA ADPCM. */
private fun readAudio(b: ByteBuffer): Audio {
    val sequence = b.u16()
    var predictor = b.short.toInt()
    var index = minOf(b.u8(), 88)
    val data = b.raw(80)
    val samples = ShortArray(160) { i ->
        val code = data[i / 2].toInt() shr (if (i % 2 == 1) 4 else 0) and 0xF
        val step = STEPS[index]
        var change = step shr 3
        if (code and 4 != 0) change += step
        if (code and 2 != 0) change += step shr 1
        if (code and 1 != 0) change += step shr 2
        predictor = (predictor + if (code and 8 != 0) -change else change).coerceIn(-32768, 32767)
        index = (index + INDEX_CHANGE[code and 7]).coerceIn(0, 88)
        predictor.toShort()
    }
    return Audio(sequence, samples)
}
