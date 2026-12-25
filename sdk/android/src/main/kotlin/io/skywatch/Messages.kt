// The receiver's messages. docs/protocol.md describes them. A null means that the value is not known.
package io.skywatch

const val PROTOCOL_VERSION = 1

sealed interface Message

enum class Health { OFF, STARTING, WORKING, FAULT }

data class Hello(
    val protocol: Int,
    val firmware: String,
    /** 'S' for the simulated receiver. */
    val hardwareRevision: String,
) : Message

data class Status(
    val uptimeSeconds: Long,
    val aircraft: Health,
    val drones: Health,
    val voice: Health,
    /** Since any aircraft was heard. Null if never. */
    val aircraftQuietSeconds: Int?,
    val dronesQuietSeconds: Int?,
    val aircraftCount: Int,
    val droneCount: Int,
    /** Messages this client missed because its link was too slow. */
    val dropped: Long,
) : Message

enum class AircraftFlag {
    AIRBORNE, DIRECTION_IS_HEADING, MAGNETIC_NORTH, IDENT, ALERT, TCAS_ADVISORY, MILITARY,
    GROUND_VEHICLE, REBROADCAST, EMERGENCY,
}

data class Aircraft(
    /** The same for all messages about one contact. */
    val id: String,
    val address: String,
    /** "1090" or "978", in MHz. */
    val source: String,
    val addressKind: Int,
    val callsign: String?,
    val squawk: String?,
    val category: Int,
    val latitude: Double?,
    val longitude: Double?,
    val baroAltitudeFeet: Int?,
    val gnssAltitudeFeet: Int?,
    val directionDegrees: Int?,
    val speedKnots: Int?,
    val verticalRateFeetPerMinute: Int?,
    val integrity: Int?,
    val signalDbm: Int,
    /** When this message was sent. Add the time since it arrived. */
    val seenAgeSeconds: Double?,
    val positionAgeSeconds: Double?,
    val flags: Set<AircraftFlag>,
) : Message

data class AircraftGone(val id: String) : Message

enum class DroneIdKind { NONE, SERIAL, REGISTRATION, UTM, SESSION }
enum class DroneLink { BLUETOOTH4, BLUETOOTH5, WIFI_BEACON, WIFI_NAN }
enum class DroneStatus { UNDECLARED, GROUND, AIRBORNE, EMERGENCY, REMOTE_ID_FAILURE }
enum class OperatorKind { TAKEOFF, LIVE, FIXED }

data class Drone(
    /** The receiver's number for this drone. */
    val track: Int,
    /** Text for a serial number or registration, hexadecimal otherwise. */
    val id: String?,
    val idKind: DroneIdKind,
    val craftKind: Int,
    val links: Set<DroneLink>,
    val status: DroneStatus,
    val latitude: Double?,
    val longitude: Double?,
    val altitudeMeters: Double?,
    val heightMeters: Double?,
    /** Otherwise the height is above the takeoff point. */
    val heightAboveGround: Boolean,
    val directionDegrees: Int?,
    val speedMetersPerSecond: Double?,
    val verticalSpeedMetersPerSecond: Double?,
    val operatorKind: OperatorKind,
    /** Where a person stands. Hide it unless the user asks for it. */
    val operatorLatitude: Double?,
    val operatorLongitude: Double?,
    val operatorAltitudeMeters: Double?,
    val signalDbm: Int,
    val seenAgeSeconds: Double?,
    val positionAgeSeconds: Double?,
) : Message

data class DroneGone(val track: Int) : Message

/** 20 ms of sound, 8000 samples a second. */
class Audio(
    /** One more each time, up to 65535. A gap means lost sound. */
    val sequence: Int,
    val samples: ShortArray,
) : Message

enum class VoiceState { OFF, QUIET, RECEIVING, SCANNING }
enum class Gain { AUTO, HIGH, LOW }

data class Voice(
    /** 0 when off. */
    val frequencyHz: Long,
    val state: VoiceState,
    val levelDbuv: Int,
    val snrDb: Int,
    val gain: Gain,
) : Message

enum class ResultCode { OK, UNKNOWN_COMMAND, BAD_LENGTH, OUT_OF_RANGE, NOT_ALLOWED, UNKNOWN }

data class Result(val command: Int, val code: ResultCode) : Message

enum class Subscription { AIRCRAFT, DRONES, VOICE, AUDIO }

/** Builds commands. Most apps use [SkywatchClient] instead. */
object Commands {
    fun getHello() = command(0x80)
    fun subscribe(what: Set<Subscription>) = command(0x81, what.sumOf { 1 shl it.ordinal })
    fun tune(hz: Long) = command(0x82, words = listOf(hz))
    fun scan(hz: List<Long>) = command(0x83, hz.size, words = hz)
    fun setSquelch(snrDb: Int) = command(0x84, snrDb)
    fun setGain(gain: Gain) = command(0x85, gain.ordinal)

    private fun command(type: Int, vararg bytes: Int, words: List<Long> = emptyList()): ByteArray {
        val payload = bytes.map { it.toByte() } + words.flatMap { w -> List(4) { (w shr 8 * it).toByte() } }
        require(payload.size <= 255) { "command too long" }
        return byteArrayOf(type.toByte(), payload.size.toByte()) + payload
    }
}
