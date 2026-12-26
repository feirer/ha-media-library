"""Config flow for Media Library."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    BooleanSelector,
    CountrySelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_NOTIFY,
    CONF_REGION,
    CONF_SERVICES,
    CONF_TMDB_API_KEY,
    CONF_TVS,
    DEFAULT_REGION,
    DOMAIN,
    SERVICES,
)


class MediaLibraryConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup of Media Library."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Offer the settings that can change later."""
        return MediaLibraryOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, str] | None = None
    ) -> FlowResult:
        """Ask for a personal TMDB v3 API key."""
        if user_input is not None:
            await self.async_set_unique_id("primary")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Media Library", data=user_input)

        schema = vol.Schema(
            {
                vol.Required(CONF_TMDB_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Optional(CONF_REGION, default=DEFAULT_REGION): CountrySelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)


class MediaLibraryOptionsFlow(config_entries.OptionsFlow):
    """Change country, services and TVs."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Show and store the settings."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        settings = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Required(CONF_REGION, default=settings.get(CONF_REGION, DEFAULT_REGION)): CountrySelector(),
                vol.Required(CONF_SERVICES, default=settings.get(CONF_SERVICES) or list(SERVICES)): SelectSelector(
                    SelectSelectorConfig(options=list(SERVICES), multiple=True)
                ),
                vol.Optional(CONF_TVS, default=settings.get(CONF_TVS, [])): EntitySelector(
                    EntitySelectorConfig(integration="webostv", domain="media_player", multiple=True)
                ),
                vol.Required(CONF_NOTIFY, default=settings.get(CONF_NOTIFY, True)): BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
