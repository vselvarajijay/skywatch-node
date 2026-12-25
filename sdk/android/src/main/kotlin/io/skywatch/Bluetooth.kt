package io.skywatch

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.Build
import android.os.ParcelUuid
import java.io.IOException
import java.util.UUID
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeoutOrNull

private val SERVICE = UUID.fromString("5b1c0001-7a0e-4c5b-9e0d-3f6b2a9d4e10")
private val EVENTS = UUID.fromString("5b1c0002-7a0e-4c5b-9e0d-3f6b2a9d4e10")
private val COMMANDS = UUID.fromString("5b1c0003-7a0e-4c5b-9e0d-3f6b2a9d4e10")
private val NOTIFICATIONS = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
private const val STEP_MILLIS = 15_000L

data class Found(val device: BluetoothDevice, val name: String, val signalDbm: Int)

/** Look for receivers nearby for as long as the flow is collected. Ask for the permissions first. */
@SuppressLint("MissingPermission")
fun findReceivers(context: Context): Flow<Found> = callbackFlow {
    val scanner = context.getSystemService(BluetoothManager::class.java)?.adapter?.bluetoothLeScanner
        ?: throw IOException("Bluetooth is off")
    val callback = object : ScanCallback() {
        override fun onScanResult(type: Int, result: ScanResult) {
            trySend(Found(result.device, result.scanRecord?.deviceName ?: "Skywatch", result.rssi))
        }

        override fun onScanFailed(error: Int) {
            close(IOException("The Bluetooth search failed: $error"))
        }
    }
    val filter = ScanFilter.Builder().setServiceUuid(ParcelUuid(SERVICE)).build()
    val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
    scanner.startScan(listOf(filter), settings, callback)
    awaitClose { scanner.stopScan(callback) }
}

/** Connect to a receiver that [findReceivers] found. Give the result to [SkywatchClient.start]. */
suspend fun connectBluetooth(context: Context, device: BluetoothDevice): Connection =
    GattConnection().apply {
        try {
            open(context, device)
        } catch (error: Throwable) {
            close()
            throw error
        }
    }

@SuppressLint("MissingPermission")
private class GattConnection : BluetoothGattCallback(), Connection {
    private lateinit var gatt: BluetoothGatt
    private lateinit var commands: BluetoothGattCharacteristic
    private val oneStepAtATime = Mutex()
    @Volatile private var step: CompletableDeferred<Unit>? = null
    @Volatile private var onPacket: (ByteArray) -> Unit = {}
    @Volatile private var onClose: (Throwable?) -> Unit = {}

    suspend fun open(context: Context, device: BluetoothDevice) {
        run("connect") {
            gatt = device.connectGatt(context, false, this, BluetoothDevice.TRANSPORT_LE)
            true
        }
        run("set the packet size") { gatt.requestMtu(247) }
        run("read the services") { gatt.discoverServices() }
        val service = gatt.getService(SERVICE) ?: throw IOException("This is not a Skywatch receiver")
        val events = service.getCharacteristic(EVENTS)
        commands = service.getCharacteristic(COMMANDS)
        gatt.setCharacteristicNotification(events, true)
        run("subscribe") { write(events.getDescriptor(NOTIFICATIONS)) }
        gatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
    }

    /** Android does one thing at a time and reports the end of each in a callback. */
    private suspend fun run(what: String, start: () -> Boolean) = oneStepAtATime.withLock {
        val done = CompletableDeferred<Unit>()
        step = done
        try {
            if (!start()) throw IOException("Bluetooth could not $what")
            withTimeoutOrNull(STEP_MILLIS) { done.await() } ?: throw IOException("Bluetooth did not $what in time")
        } finally {
            step = null
        }
    }

    private fun finished(status: Int) {
        if (status == BluetoothGatt.GATT_SUCCESS) step?.complete(Unit)
        else step?.completeExceptionally(IOException("Bluetooth error $status"))
    }

    override suspend fun send(packet: ByteArray) = run("send") {
        if (Build.VERSION.SDK_INT >= 33) {
            val type = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
            gatt.writeCharacteristic(commands, packet, type) == 0
        } else {
            @Suppress("DEPRECATION")
            commands.value = packet
            @Suppress("DEPRECATION")
            gatt.writeCharacteristic(commands)
        }
    }

    private fun write(descriptor: BluetoothGattDescriptor): Boolean {
        val on = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
        if (Build.VERSION.SDK_INT >= 33) return gatt.writeDescriptor(descriptor, on) == 0
        @Suppress("DEPRECATION")
        descriptor.value = on
        @Suppress("DEPRECATION")
        return gatt.writeDescriptor(descriptor)
    }

    override fun listen(onPacket: (ByteArray) -> Unit, onClose: (Throwable?) -> Unit) {
        this.onPacket = onPacket
        this.onClose = onClose
    }

    override fun close() {
        if (!::gatt.isInitialized) return
        gatt.disconnect()
        gatt.close()
    }

    override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, state: Int) {
        if (state == BluetoothProfile.STATE_CONNECTED) return finished(status)
        val error = IOException("The connection ended: $status")
        step?.completeExceptionally(error)
        onClose(error)
    }

    override fun onMtuChanged(gatt: BluetoothGatt, mtu: Int, status: Int) = finished(status)
    override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) = finished(status)
    override fun onDescriptorWrite(gatt: BluetoothGatt, d: BluetoothGattDescriptor, status: Int) =
        finished(status)
    override fun onCharacteristicWrite(gatt: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) =
        finished(status)

    override fun onCharacteristicChanged(
        gatt: BluetoothGatt, characteristic: BluetoothGattCharacteristic, value: ByteArray,
    ) = onPacket(value)

    @Deprecated("Android 12 and older call this one")
    override fun onCharacteristicChanged(gatt: BluetoothGatt, c: BluetoothGattCharacteristic) {
        @Suppress("DEPRECATION")
        if (Build.VERSION.SDK_INT < 33) onPacket(c.value)
    }
}
