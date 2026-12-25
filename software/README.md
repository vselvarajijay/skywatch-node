# Software

The receiver commands are for a Raspberry Pi 5 with Raspberry Pi OS. They come from each project's documentation, read on 2026-12-24, and have not been run on a Pi for this project. If they disagree with the linked pages, trust the linked pages.

| File | What it is |
|---|---|
| `board_test.py` | Bring-up test for the sensor board, see [docs/bring-up.md](../docs/bring-up.md) |
| `shutdown_button.py`, `shutdown-button.service` | Shuts the computer down when the button is held |
| `expander.py` | The lights and button, through the board's I2C expander |
| `host.py` | Finds the I2C bus number for each computer |
| `tower_radio.py` | Tunes and records the tower radio on sensor board Rev C, see [docs/tower-radio.md](../docs/tower-radio.md) |
| `radio_board.py` | Records, keys a handheld by hand and loads firmware on the [USB radio board](../hardware/radio-board/README.md) |
| `noise_test.py` | Measures noise for the [test plan](../docs/radio-board-test-plan.md) |
| `config/rtl_airband.conf` | Example tower audio configuration |

## 1. Tell the receivers apart

Both receivers usually leave the factory with the same serial number. Give each a name, so each program always opens the right one.

RTL-SDR Blog V4 receivers need a newer driver than Debian's. Install it first: [rtl-sdr.com/V4](https://www.rtl-sdr.com/V4/).

```
sudo apt install rtl-sdr
```

Plug in **only** the 1090 MHz receiver:

```
rtl_eeprom -d 0 -s adsb1090
```

Unplug it, plug in **only** the tower receiver:

```
rtl_eeprom -d 0 -s tower118
```

Unplug and replug both. `rtl_test` lists the new names.

## 2. ADS-B with readsb

This is readsb's [automatic installation](https://github.com/wiedehopf/adsb-scripts/wiki/Automatic-installation-for-readsb). It runs a script from the internet as root, so read the script first if that matters to you. It removes other ADS-B decoders.

```
sudo bash -c "$(wget -O - https://github.com/wiedehopf/adsb-scripts/raw/master/readsb-install.sh)"
sudo readsb-set-location 50.12344 10.23429
sudo readsb-gain auto
```

Use your own latitude and longitude. Then open `/etc/default/readsb` and, in `RECEIVER_OPTIONS`, change `--device 0` to `--device adsb1090`, so readsb leaves the tower receiver alone:

```
sudo nano /etc/default/readsb
sudo systemctl restart readsb
sudo journalctl --no-pager -u readsb
```

Reboot if this is the Pi's first RTL-SDR program. The map is at `http://<address of the Pi>/tar1090`.

## 3. Tower audio with RTLSDR-Airband

From the project's [installation](https://github.com/rtl-airband/RTLSDR-Airband/wiki/Installation) and [running](https://github.com/rtl-airband/RTLSDR-Airband/wiki/Running) pages:

```
sudo apt-get install build-essential cmake pkg-config libmp3lame-dev libshout3-dev 'libconfig++-dev' libfftw3-dev librtlsdr-dev
git clone https://github.com/rtl-airband/RTLSDR-Airband.git
cd RTLSDR-Airband
mkdir build
cd build
cmake ../
make
sudo make install
```

Install the example configuration from this repository, and set your own frequencies in it:

```
sudo mkdir -p /var/lib/skywatch/audio
sudo cp software/config/rtl_airband.conf /usr/local/etc/rtl_airband.conf
sudo nano /usr/local/etc/rtl_airband.conf
```

Try it in the foreground. It shows the signal level of each channel, and stops with Ctrl+C:

```
sudo /usr/local/bin/rtl_airband -f
```

Then start it at boot, from the `RTLSDR-Airband` folder:

```
sudo cp init.d/rtl_airband.service /etc/systemd/system
sudo systemctl daemon-reload
sudo systemctl enable --now rtl_airband
journalctl -u rtl_airband
```

Recordings appear in `/var/lib/skywatch/audio`. Nothing deletes old ones, so watch the disk space.

The example configuration was checked with RTLSDR-Airband 7.0.1: it loads, then stops because no receiver is attached. It has not been used to receive anything.
