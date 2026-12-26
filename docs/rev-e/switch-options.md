# T14 · Keeping CTRL within the PE4259 supply during power loss

**Decision for the fixture** · Compare a local pull-up and open-drain driver against the [existing divider trials](switch.md). The driver removes the direct DC path from the S3 high output to a collapsing analog rail. **T14 remains open.** The proposed values bound a defined range of conditions. Actual pin leakage, charge pump currents, slew and behavior during partial power are unverified. The board and firmware are unchanged.

## Why a divider alone falls short

[PE4259 Tables 1, 2 and 5](https://psemi.com/pdf/datasheets/pe4259ds.pdf#page=2) specify 1.8–3.3 V operating supply, 0.7 and 0.3 times VDD logic thresholds, and absolute DC limits of −0.3 V to VDD + 0.3 V. The 20 µA maximum supply current applies at VDD = CTRL = 3 V. [pSemi AN37 p. 2](https://psemi.com/pdf/app_notes/an37.pdf#page=2) warns that the single-pin supply current can exceed 1 mA during turn-on and turn-off. A steady-state 40 µA pair model cannot bound that transient. The 1.6 kΩ recommendation in AN37 covers a different control mode.

The earlier 2.2 kΩ / 56 kΩ trial bounds high VDD in the static screen. Its nominal unloaded shutdown model reaches the CTRL ceiling about 20 µs after loss of U3 if the S3 stays high. A firmware delay cannot resolve an independent power failure.

## Proposed test circuit

| Node | Fixture connection |
|---|---|
| SW_VDD | 220 Ω from U3, 2.2 kΩ to GND and local capacitance of at least 0.70 µF **effective** at U9.6 and U10.6 together. Recheck U3 load, decoupling and stability. |
| Logic driver | [Nexperia 74LVC1G07GW, Tables 3–7](https://assets.nexperia.com/documents/data-sheet/74LVC1G07.pdf#page=3). Pin 5 on U43 with local bypass, 3 GND, 1 NC. GPIO15 to pin 2 with a defined pull-down. Pin 4 through 180 Ω to the shared CTRL node. |
| CTRL | U9.4 and U10.4, pulled up to **SW_VDD** by 2.2 kΩ and down by 22 kΩ. Limit total capacitance to 1 nF including both inputs, routing and probe. Replace the direct R27/C36 drive in the fixture. |
| RF states | Powered GPIO low sinks CTRL for RF2 through ATT_THRU. High releases CTRL for RF1 via the attenuator. This preserves [command polarity](../../firmware/main/main/radio.cpp). A released output with analog power present defaults to attenuation. A powered driver with input pulled low selects through. Test the change during reset. |

Use the −40 to +85 °C table. At 3.0 V VCC the output-low test limit is 0.55 V at 24 mA. Verify GPIO low ≤0.8 V and high ≥2.0 V at the driver across the actual U43 range. Check input slew ≤10 ns/V, including reset. For example, a 10 kΩ passive release into even 5 pF gives about 63 ns/V at 0.8 V. Do not reuse R26 without checking this. Evaluate a dedicated [Schmitt input stage](https://assets.nexperia.com/documents/data-sheet/74LVC1G17.pdf#page=5) if the GPIO fails that check. The open-drain part's ±2 µA power-off leakage is specified at VCC = 0 and a 5.5 V test input or output. It cannot establish the driver behavior throughout a brownout.

## Calculated DC and transient limits

Run `python3 scripts/switch_options.py` and `uv run pytest tests/test_switch_options.py`. With ngspice installed, add `--ngspice` to the script. The [solver](../../scripts/switch_options.py) first verifies the reference wiring against the design data. It then applies independent ±1% resistance corners, [U3 at 3.234–3.366 V under its specified conditions](https://www.ti.com/lit/ds/symlink/lp5907.pdf#page=5), a **trial** pair load of 0–40 µA and ±50 µA total stray CTRL current. The low output is bracketed by 0 and 0.55 V. Logic margins use simultaneous voltages at each corner.

| State | Cases | SW_VDD | CTRL | Minimum logic margin | Maximum DC load on U3 from this branch |
|---|---:|---:|---:|---:|---:|
| Released | 256 | 2.893–3.050 V | 2.524–2.877 V | 499 mV | 1.60 mA |
| Sinking | 512 | 2.695–2.874 V | 0.191–0.732 V | 100 mV | 2.53 mA |

Peak modeled DC sink current is 1.24 mA. An initially discharged rail could draw up to 15.46 mA from 3.366 V through the minimum feed resistor. Include this in the [startup budget](usb-attach.md). The two bias states have different DC loads and RF supply voltages. Compare gain-step noise and IF performance against the control board.

**Shutdown bound.** Assume nonnegative SW_VDD, a worst falling slope of 0.050 V/µs, capacitance no greater than 1 nF and total parasitic current in either direction no greater than 50 µA. Assume the intended driver can only sink to ground or release the node. Include leakage and any edge injection in that 50 µA budget. The largest parallel resistance of the pull-up and bleed is 2020 Ω. With CTRL initially within the bounds, the first-order model gives

- CTRL − SW_VDD ≤ 2020 Ω × (50 µA + 1 nF × 0.050 V/µs) = **0.202 V**.
- CTRL ≥ −2020 Ω × 50 µA = **−0.101 V**.

At the upper boundary, excess voltage across the resistors forces at least the injected current plus the current needed to follow the falling rail. At the lower boundary both resistors pull upward. Additional discharge through a sink toward ground cannot increase either extreme. With U3 forced to zero, SW_VDD ≤3.3 V and at least 0.70 µF local capacitance, the assumed slew allows 35 mA discharge. After conservative resistor currents, about 16.77 mA remains for all other discharge paths. Verify the actual combined switch current. A hard short, ground displacement or injected charge outside these limits invalidates the bound.

The ngspice ramp starts at 3.3 V in DC equilibrium, driver released, both resistors at +1%, 50 µA injected. It forces SW_VDD down to zero to test the passive response. It contains no switch or driver silicon model.

| Falling slope | CTRL capacitance | Peak CTRL − SW_VDD | Outcome for this ramp |
|---:|---:|---:|---|
| 0.050 V/µs | 1 nF | 0.193 V | Inside absolute limit |
| 0.200 V/µs | 1 nF | 0.468 V | Exceeds limit |
| 0.050 V/µs | 10 nF | 0.984 V | Exceeds limit with the original C36 value |

## Evidence before selection

1. Use a dummy load first. Capture U3, U43, GPIO, drain, SW_VDD, CTRL and rail current at both ICs. Exercise either rail first, held commands, high impedance, droop, abrupt loss, rapid restart and unplug. Verify the upper and lower bounds including probe error and ground bounce. Exclude unsafe stimuli before attaching the switches.
2. Confirm combined pin currents in both states and during charge-pump transients, input slew, actual effective C, peak droop and recovery. If the assumptions fail, reassess the divider and driver or compare a regulated 3 V feed with controlled discharge. Obtain pSemi guidance on allowable CTRL ramp and power sequencing.
3. [PE4259 p. 11](https://psemi.com/pdf/datasheets/pe4259ds.pdf#page=11) requires DC blocking or 0 V DC on all RF ports. Check U10.5 through L14 to FL1.6 with both paths and during switching. The drawing shows no dedicated resistive DC return there. Check IF loss, attenuation, control feedthrough, voice recovery and spurious signals with the actual 21.4 MHz terminations. Respect the [25 kHz switching limit](https://psemi.com/pdf/datasheets/pe4259ds.pdf#page=3).
