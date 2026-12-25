# Tower radio on Rev C

For sensor board Rev C on a Raspberry Pi 5. **Rev C is not ready to order**: an RF engineer has to [review it](../hardware/sensor-board-rev-c/rf-review.md) first. `tower_radio.py` passes its tests against a simulated I2C bus. It has not been run on real hardware, and neither has the audio setup below.

The program tunes one channel, records it to a WAV file and stops. It is for checking a new board. It cannot scan, skip silence or run as a service yet. It only receives. The board has no transmitter.

## 1. Turn on I2C and the audio input

```
sudo raspi-config nonint do_i2c 0
sudo apt install -y python3-smbus2 alsa-utils
```

Add this line to `/boot/firmware/config.txt` and restart:

```
dtoverlay=adau7002-simple,card-name=skywatch
```

This is Raspberry Pi's [ready-made driver setup](https://github.com/raspberrypi/linux/blob/rpi-6.12.y/arch/arm/boot/dts/overlays/adau7002-simple-overlay.dts) for a microphone chip that has no controls of its own. We use it because it makes the Pi supply the audio clocks and record two channels, which is what the Si4732 needs. The board has no ADAU7002.

`arecord -l` should now list a card named `skywatch`.

## 2. Record

Connect a 118-137 MHz antenna to the ANT connector. From the repository folder:

```
python3 software/tower_radio.py 118.300 --seconds 60 --output tower.wav
aplay -D plughw:0 tower.wav
```

Give the carrier frequency in MHz. For 8.33 kHz channels, the name on the chart is not always the frequency: channel 118.005 is on 118.000 MHz.

The program starts at high gain. When a signal is strong, such as a handheld radio nearby, it drops to low gain, and it goes back half a second after the signal fades. It judges only the tuned channel. If a strong transmitter on another channel drowns yours, add `--gain low`. `--gain high` turns the automatic change off.

At the end it prints the signal level and signal-to-noise ratio that the receiver chip reports. It then puts the receiver back in reset and turns the oscillator off.

| Failure | Look at |
|---|---|
| Remote I/O error | I2C enabled? Board fully seated? `i2cdetect -y 1` should show 41, 60 and 76. 11 shows only while the receiver is out of reset. |
| The receiver did not answer | 3.3 V on TP5? Is the Si5351A's 32.768 kHz clock running? |
| arecord stopped | Is the overlay line in `config.txt`, and has the Pi restarted? |
| Only noise | Follow the signal along TP1 to TP4 with the table in the [review pack](../hardware/sensor-board-rev-c/rf-review.md#measuring-a-prototype) |
| Strong voices sound distorted | Try `--gain low`. If that is clear, the threshold for automatic gain needs adjusting: STRONG in `tower_radio.py`. |
| Weak voices vanish while others talk | Expected at low gain. Try `--gain high`. |

Rules on receiving and recording air traffic radio differ by country. Check yours first.
