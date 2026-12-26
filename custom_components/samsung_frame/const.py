"""Constants for samsung_frame."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "samsung_frame"
MANUFACTURER = "Samsung"

DEFAULT_SCAN_INTERVAL_SECONDS = 30
MIN_SCAN_INTERVAL_SECONDS = 10
