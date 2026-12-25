package io.skywatch

import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeoutOrNull

/** Carries packets between the app and a receiver. */
interface Connection {
    suspend fun send(packet: ByteArray)

    /** Called once, before anything is sent. The callbacks may come on any thread. */
    fun listen(onPacket: (ByteArray) -> Unit, onClose: (Throwable?) -> Unit)
    fun close()
}

/** A contact and when its last message arrived. */
data class Received<T>(val contact: T, val atMillis: Long)

/** How old the position is now, in seconds. Null if there never was one. */
@JvmName("aircraftPositionAge")
fun Received<Aircraft>.positionAge(nowMillis: Long = System.currentTimeMillis()): Double? =
    contact.positionAgeSeconds?.let { it + (nowMillis - atMillis) / 1000.0 }

@JvmName("dronePositionAge")
fun Received<Drone>.positionAge(nowMillis: Long = System.currentTimeMillis()): Double? =
    contact.positionAgeSeconds?.let { it + (nowMillis - atMillis) / 1000.0 }

/** What is known right now. */
data class Snapshot(
    val connected: Boolean = true,
    val hello: Hello? = null,
    val status: Status? = null,
    val voice: Voice? = null,
    val aircraft: Map<String, Received<Aircraft>> = emptyMap(),
    val drones: Map<Int, Received<Drone>> = emptyMap(),
)

class CommandException(val code: ResultCode) : IOException("The receiver refused the command: $code")

class SkywatchClient private constructor(private val connection: Connection) {
    private val _state = MutableStateFlow(Snapshot())
    private val _audio =
        MutableSharedFlow<Audio>(extraBufferCapacity = 50, onBufferOverflow = BufferOverflow.DROP_OLDEST)

    val state: StateFlow<Snapshot> = _state.asStateFlow()

    /** Subscribe to [Subscription.AUDIO] to get any. */
    val audio: SharedFlow<Audio> = _audio.asSharedFlow()

    private class Waiting(val command: Int, val answer: CompletableDeferred<Message>)

    private val oneCommandAtATime = Mutex()
    @Volatile private var waiting: Waiting? = null

    /** Replaces what was asked for before. */
    suspend fun subscribe(what: Set<Subscription>) = command(Commands.subscribe(what))

    /** 118 to 137 MHz. Changes the channel for everyone connected to this receiver. */
    suspend fun tune(hz: Long) = command(Commands.tune(hz))
    suspend fun voiceOff() = command(Commands.tune(0))

    /** Up to 16 channels. */
    suspend fun scan(hz: List<Long>) = command(Commands.scan(hz))
    suspend fun setSquelch(snrDb: Int) = command(Commands.setSquelch(snrDb))
    suspend fun setGain(gain: Gain) = command(Commands.setGain(gain))

    fun close() {
        closed(null)
        connection.close()
    }

    private suspend fun command(packet: ByteArray) {
        val answer = ask(packet)
        if (answer is Result && answer.code != ResultCode.OK) throw CommandException(answer.code)
    }

    private suspend fun ask(packet: ByteArray): Message = oneCommandAtATime.withLock {
        val entry = Waiting(packet[0].toInt() and 0xFF, CompletableDeferred())
        waiting = entry
        try {
            if (!state.value.connected) throw IOException("Not connected")
            withTimeoutOrNull(ANSWER_MILLIS) {
                connection.send(packet)
                entry.answer.await()
            } ?: throw IOException("The receiver did not answer")
        } finally {
            waiting = null
        }
    }

    private fun answer(command: Int, message: Message) {
        waiting?.takeIf { it.command == command }?.answer?.complete(message)
    }

    private fun receive(packet: ByteArray) {
        val now = System.currentTimeMillis()
        val messages = decode(packet)
        val (sound, news) = messages.partition { it is Audio }
        sound.forEach { _audio.tryEmit(it as Audio) }
        if (news.isNotEmpty()) _state.update { news.fold(it) { state, message -> state.with(message, now) } }
        for (message in news) {
            if (message is Hello) answer(0x80, message)
            if (message is Result) answer(message.command, message)
        }
    }

    private fun closed(error: Throwable?) {
        _state.update { it.copy(connected = false) }
        waiting?.answer?.completeExceptionally(error ?: IOException("Disconnected"))
    }

    companion object {
        private const val ANSWER_MILLIS = 5000L

        /** Say hello and subscribe. */
        suspend fun start(
            connection: Connection,
            subscription: Set<Subscription> =
                setOf(Subscription.AIRCRAFT, Subscription.DRONES, Subscription.VOICE),
        ): SkywatchClient {
            val client = SkywatchClient(connection)
            connection.listen(client::receive, client::closed)
            try {
                val hello = client.ask(Commands.getHello())
                if (hello is Hello && hello.protocol > PROTOCOL_VERSION)
                    throw IOException("The receiver speaks protocol ${hello.protocol}. Update this app.")
                client.subscribe(subscription)
            } catch (error: Throwable) {
                client.close()
                throw error
            }
            return client
        }
    }
}

private const val FORGET_MILLIS = 90_000L

private fun Snapshot.with(message: Message, now: Long): Snapshot = when (message) {
    is Hello -> copy(hello = message)
    is Voice -> copy(voice = message)
    is Aircraft -> copy(aircraft = aircraft + (message.id to Received(message, now)))
    is AircraftGone -> copy(aircraft = aircraft - message.id)
    is Drone -> copy(drones = drones + (message.track to Received(message, now)))
    is DroneGone -> copy(drones = drones - message.track)
    // Also forget old contacts, in case a "gone" message was lost.
    is Status -> copy(
        status = message,
        aircraft = aircraft.filterValues { now - it.atMillis < FORGET_MILLIS },
        drones = drones.filterValues { now - it.atMillis < FORGET_MILLIS },
    )
    is Audio, is Result -> this
}
