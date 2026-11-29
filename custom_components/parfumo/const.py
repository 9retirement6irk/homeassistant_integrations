"""Constants for the Parfumo integration."""

DOMAIN = "parfumo"
VERSION = "0.1.1"
USER_AGENT = f"HomeAssistant-Parfumo/{VERSION} (+https://github.com/9retirement6irk/homeassistant_integrations)"
MIN_INTERVAL = 2.0  # seconds between requests to Parfumo
CACHE_SECONDS = 24 * 3600
IMAGE_SUBDIR = ("www", "parfumo")
NOT_FOUND = "not found - paste the Parfumo page link here and look it up again"
