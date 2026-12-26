# CTC Heat Pump

Home Assistant custom integration for CTC heat pumps over Modbus TCP.

This integration is built around CTC EcoZenith / Eco-series style BMS registers
and uses local polling over Modbus TCP. It does not depend on Home Assistant's
YAML Modbus integration and does not require external Python packages.

## Features

- UI setup flow
- Local Modbus TCP polling using FC3 read holding registers
- FC6 single-register writes for writable CTC parameters
- Temperature, COP, status, DHW, brine, return/supply and power sensors
- GSi/CTC GS DHW controls and five-point HC1 heating-curve controls
- Number controls for heating curve and heater limits
- SmartGrid mode select on register `1100`
- User-selected CTC product family recorded in the Home Assistant device info

## Power and energy measurements

The GSi / CTC GS register table identifies register `62331` as heat-pump 1
power in kW with a `0.1` factor, and registers `62168` and `62361` as
immersion-heater power readings. The integration also exposes the cumulative
immersion-heater energy counter (`62191` low word, `62329` high word) and
compressor 1 energy counter (`62341` low word, `62342` high word) in kWh.
Energy counters are combined from their 16-bit words and reported as
total-increasing Home Assistant energy sensors.

Compressor speed is available from BMS register `62193` in RPS with a `0.1`
factor. This is rotational speed, not electrical frequency in Hz.

## Default Connection

| Field | Default |
| --- | --- |
| Host | `192.168.0.222` |
| Port | `502` |
| Slave ID | `1` |
| Scan interval | `30` seconds |

Select **CTC GSi 612** (or the broader **GSi / CTC GS** family) during setup
for a GSi 612. The selection is stored in the integration and shown in Home
Assistant's device info; it can be changed later in the integration options.

## BMS remote steering

Remote steering is optional and disabled by default on the heat pump. If you
do not use remote steering, leave it disabled and its channel assignments
empty; the integration's other sensors and controls do not depend on it.

The current **SmartGrid mode** select is the exception: it writes BMS register
`1100`, whose bits represent virtual digital inputs `DI0` through `DI7`. To use
the select, enable remote steering on the heat pump and assign **SmartGrid A**
to `BMS D|6` and **SmartGrid B** to `BMS D|7`. The integration uses these
channel masks:

| Virtual input | Register `1100` value |
| --- | ---: |
| DI0 (`BMS D|0`) | 1 |
| DI1 (`BMS D|1`) | 2 |
| DI2 (`BMS D|2`) | 4 |
| DI3 (`BMS D|3`) | 8 |
| DI4 (`BMS D|4`) | 16 |
| DI5 (`BMS D|5`) | 32 |
| DI6 (`BMS D|6`) | 64 |
| DI7 (`BMS D|7`) | 128 |

These values are `2` to the channel number; simultaneous inputs are represented
by combining their masks (for example, DI6 + DI7 = `64 + 128 = 192`). The
current select uses `0` for Normal, `64` for SmartGrid A, `128` for SmartGrid B,
and `192` for both.

For another remote-steering control, first find the control in the heat-pump
UI, assign it to a `BMS D|n` channel, and note the assignment. Check the CTC
BMS code list for register `1100` ("Virtual digital in Bits") and the register
tables for the control's writable values and model support. The channel mask
above tells you which bit corresponds to that assignment; it does not by itself
define what the control does when the bit is on or off. Verify that behavior
and any allowed values on the specific heat-pump model before using it in an
automation. The integration currently exposes only the SmartGrid A/B controls;
other remote-steering functions are not yet implemented. See
[`bms-codes/remote-steering.md`](bms-codes/remote-steering.md) for the collected
UI control list.

## Curated model-specific registers

The full CTC BMS guide contains far more codes than the integration should
create as Home Assistant entities. `registers.py` remains the curated source of
entity definitions: each sensor or control there is a deliberate choice of
address, data type, scaling, units, and (for controls) write range. Do not
turn the full extracted PDF table into entities automatically.

`model_support.py` provides the compatibility allowlist used both to create
entities and to decide which addresses the coordinator polls. Add a register
key to `GSI_COMPATIBLE_REGISTERS` only after confirming the code's model range
in the manual or on a device. For example:

```python
GSI_COMPATIBLE_REGISTERS = frozenset({"some_curated_sensor"})
