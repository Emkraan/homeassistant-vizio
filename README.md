<div align="center">

<img src="https://raw.githubusercontent.com/Emkraan/homeassistant-vizio/main/.github/homeassistant-vizio.png" width="160" alt="VIZIO">

# VIZIO SmartCast for Home Assistant

A TV that is off reads off, not unavailable.

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Release](https://img.shields.io/github/v/release/Emkraan/homeassistant-vizio?include_prereleases)](https://github.com/Emkraan/homeassistant-vizio/releases)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)

⚠️ 🚨 **This is an unofficial integration and is not affiliated with or endorsed by VIZIO.** 🚨 ⚠️

</div>

## Contents

- [Why](#why)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Entities](#entities)
- [Automations](#automations)
- [Troubleshooting](#troubleshooting)
- [How it works](#how-it-works)
- [License](#license)

## Why

A VIZIO TV that is switched off drops off the network. The integration built into Home Assistant treats that as a failure: the config entry sits in setup retry, every entity is unavailable, and Home Assistant shows a repair-style "offline" state for a TV that is simply off. This integration models off as a state, so the entry always loads and the entities always have a real value.

## Features

- The media player and remote read `off` when the TV is off or unreachable. Nothing goes unavailable.
- A 5 second TCP probe notices power-on and power-off within seconds, instead of waiting for the next 30 second poll.
- A diagnostic `Reachable` sensor shows whether the TV is answering on its SmartCast port.
- Drop-in for the core integration: same domain, device identifier and unique IDs, so your entity IDs, areas and automations carry over.
- Vendors the `vizaio` client, so there is no package to break on a Home Assistant update.

## Requirements

| Requirement | Value |
|---|---|
| Home Assistant | 2025.1.0 or newer |
| Device | VIZIO SmartCast TV or soundbar on the local network |
| Network | Home Assistant can reach the device on port 7345 or 9000 |

## Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Emkraan&repository=homeassistant-vizio&category=integration)

1. Add this repository to HACS as a custom repository (category Integration) and download it.
2. Restart Home Assistant.

Because this integration uses the same domain as the one built into Home Assistant, the custom copy replaces it after the restart. An existing VIZIO entry keeps working with no changes.

## Configuration

Add the integration from Settings, Devices and services. Turn the TV on, enter its IP address, and enter the PIN the TV shows. Use Reconfigure on the entry to change the address later.

## Entities

| Platform | Entity | Notes |
|---|---|---|
| media_player | the TV or soundbar | Power, volume, mute, input, app launch, sound mode, channel up and down, play and pause. State is `on` or `off`. The attribute `reachable` shows whether the device answered. |
| remote | the TV or soundbar | Power and any SmartCast key through `remote.send_command`. |
| binary_sensor | Reachable | Diagnostic. On while the device accepts connections. |

Not carried over from the core integration yet: the `update_setting` and `send_text` services, the app include and exclude filter, and zeroconf discovery.

## Automations

Switch to HDMI-2 once the TV is up, without polling or fixed delays:

```yaml
triggers:
  - trigger: state
    entity_id: media_player.tv_living_room
    to: "on"
actions:
  - action: media_player.select_source
    target:
      entity_id: media_player.tv_living_room
    data:
      source: HDMI-2
```

React to the TV answering before it reports on:

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.tv_living_room_reachable
    to: "on"
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| The TV reads off while it is on | The TV is not reachable from Home Assistant | Check the `Reachable` sensor, the address, and that no firewall blocks port 7345 |
| Commands raise "did not accept the command" | The TV is off or standby | Turn it on first; the TV only accepts commands while it is on |
| Asked to pair again | The stored token was rejected | Follow the reauthentication prompt and enter the PIN |

Debug logging:

```yaml
logger:
  logs:
    custom_components.vizio: debug
```

## How it works

Home Assistant polls the TV every 30 seconds through the SmartCast local API. A separate loop opens a TCP connection to the TV every 5 seconds and refreshes immediately when the answer changes. An unreachable TV, or one that answers the probe but not the API, becomes a `reachable=False, is_on=False` snapshot, never a coordinator error. Only a rejected token raises, and it starts the reauthentication flow.

## License

Apache License 2.0. The vendored client in `custom_components/vizio/vizaio/` is [vizaio](https://github.com/raman325/vizaio) 0.7.1 by Raman Gupta, under the MIT License. See [LICENSE](LICENSE), [NOTICE](NOTICE) and the vendored client's own notice in `custom_components/vizio/vizaio/LICENSE`.
