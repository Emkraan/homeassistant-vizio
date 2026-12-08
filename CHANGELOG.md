# Changelog

## 2026.12.0-beta

First release.

- A TV that is off, or has dropped off the network, reads `off` on the media player and remote instead of `unavailable`, and the config entry always loads. Core's integration leaves the entry in setup retry and every entity unavailable in that case.
- A 5 second TCP probe notices power-on and power-off within seconds; the full state poll (30 seconds) only runs while the TV answers.
- New diagnostic binary sensor `Reachable`, the one place a real network fault shows, since an off TV and an unreachable one look the same.
- Same domain (`vizio`), device identifier and unique IDs as the core integration, so an existing entry, its entity IDs, areas and automations carry over untouched.
- Media player (power, volume, mute, inputs, bundled app launch, sound mode, channel up and down, play and pause), remote (power and any SmartCast key), config flow with PIN pairing, reauth and reconfigure.
- Vendors the vizaio 0.7.1 client (MIT) so the integration has no runtime dependency to break on a Home Assistant update.
- Not carried over from core yet: the `update_setting` and `send_text` services, the app include and exclude filter, and zeroconf discovery.

Brand icon: the official VIZIO site icon at its published size (196 px, not upscaled); the site publishes no larger square mark.
