"""Config flow for Media Library."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import CountrySelector

from .const import CONF_REGION, CONF_TMDB_API_KEY, DEFAULT_REGION, DOMAIN


class MediaLibraryConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup of Media Library."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, str] | None = None
    ) -> FlowResult:
        """Ask for a personal TMDB v3 API key."""
        if user_input is not None:
            await self.async_set_unique_id("primary")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Media Library", data=user_input)

        schema = vol.Schema(
            {vol.Required(CONF_TMDB_API_KEY): str, vol.Optional(CONF_REGION, default=DEFAULT_REGION): CountrySelector()}
        )
        return self.async_show_form(step_id="user", data_schema=schema)
