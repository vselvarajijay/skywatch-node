# Skywatch for Python

```python
from skywatch import Aircraft, Receiver

with Receiver("/dev/ttyACM0") as receiver:  # without a port: the simulated receiver
    for message in receiver:
        if isinstance(message, Aircraft):
            print(message.callsign, message.baro_altitude_feet)
```

It also has commands. Run them from the repository with `uv run --project sdk/python`:

```
skywatch --port /dev/ttyACM0 watch                 # print what it hears, as JSON lines
skywatch --port /dev/ttyACM0 record 120.5 out.wav  # record an airband channel
skywatch --port /dev/ttyACM0 serve                 # pass it on over WebSocket
```

`serve` accepts apps on this computer only. With `--host 0.0.0.0`, anyone on the network can connect and change the channel.
