# Mitsubishi Electric IR AC remote

A Home Assistant helper integration that wraps a Tuya / MOES Zigbee IR blaster
(exposed as a `text` entity) and presents it as a `climate` entity for a
Mitsubishi Electric split-system air conditioner.

When the climate entity's HVAC mode, temperature, fan or swing is changed,
the integration encodes the corresponding 144-bit Mitsubishi IR frame, wraps
it in the Tuya/MOES base64 IR format, and forwards it to the configured text
entity via the `text.set_value` service.

## Requirements

- Home Assistant 2025.1.0 or newer.
- A Tuya / MOES IR blaster integrated into Home Assistant (typically via
  ZHA, Zigbee2MQTT or the Tuya integration) that exposes a `text` entity
  capable of transmitting base64-encoded IR codes.

## Installation

### HACS (recommended)

1. In HACS, open the kebab menu of the *Integrations* page and choose
   **Custom repositories**.
2. Add `https://git.fastersetup.it/personal/ha-mitsubishi_electric_ir`
   as an *Integration*.
3. Install the integration from HACS, then restart Home Assistant.

### Manual

1. Copy `custom_components/mitsubishi_electric_ir/` into
   `<config>/custom_components/` on your Home Assistant instance.
2. Restart Home Assistant.

## Configuration

Add the integration via **Settings → Devices & services → Add integration →
Mitsubishi Electric IR AC remote**.

You will be asked for:

- **Name** — the friendly name for the climate entity.
- **IR send entity** — the text entity provided by the IR blaster that accepts
  the base64 IR payload.

A `climate` entity is created. Changing any of its controls causes a single
IR frame to be sent through the wrapped text entity.

## Supported features

- HVAC modes: `off`, `cool`.
- Target temperature: 16–31 °C, 1 °C step.
- Fan modes: `auto`, `level_1`–`level_4`.
- Swing modes: `tilt_1`–`tilt_4`, `swing`.

State is assumed (the IR link is one-way) and restored across restarts.

## Limitations

The protocol was reverse-engineered from a single remote and only the COOL
mode has been observed end-to-end; HEAT, DRY, FAN and AUTO modes are not
exposed. The power-off byte is inferred and unverified.

## Issues

Please open issues at
<https://git.fastersetup.it/personal/ha-mitsubishi_electric_ir/issues>.
