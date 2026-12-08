"""Constants for the VIZIO SmartCast integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "vizio"

CONF_DEVICE_TYPE = "device_type"
CONF_VOLUME_STEP = "volume_step"

DEFAULT_NAME = "VIZIO SmartCast"
DEFAULT_PORTS = (7345, 9000)
DEFAULT_VOLUME_STEP = 1
REQUEST_TIMEOUT = 8

# A powered-off TV drops off the network completely. The TCP probe is the cheap, fast
# signal for that: it runs on its own short interval so power-on and power-off are seen
# within seconds, and the full state poll only runs while the TV answers.
POLL_INTERVAL = timedelta(seconds=30)
PROBE_INTERVAL = 5
PROBE_TIMEOUT = 2.0

VIZIO_AUDIO_SETTINGS = "audio"
VIZIO_VOLUME = "volume"
VIZIO_MUTE = "mute"
VIZIO_MUTE_ON = "on"
VIZIO_SOUND_MODE = "eq"
