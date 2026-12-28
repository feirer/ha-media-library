"""Config flow for WatchDB."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult, section
from homeassistant.helpers.selector import (
    BooleanSelector,
    CountrySelector,
    EntityFilterSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    LanguageSelector,
    LanguageSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)

from .const import (
    CONF_ANDROID_LINKS,
    CONF_DEFAULT_TV,
    CONF_LANGUAGE,
    CONF_LG_APPS,
    CONF_MOVIE_NIGHT,
    CONF_NOTIFY,
    CONF_NOTIFY_SEASONS,
    CONF_NOTIFY_TIME,
    CONF_PRICES_ENABLED,
    CONF_PRICES_KEY,
    CONF_REGION,
    CONF_SERVICES,
    CONF_TMDB_API_KEY,
    CONF_TV_LIBRARY,
    CONF_TV_USER,
    CONF_TVS,
    CONF_VOD_DAYS,
    CONF_VOD_ENABLED,
    CONF_VOD_TOKEN,
    CONF_VOD_URL,
    DEFAULT_LANGUAGE,
    DEFAULT_NOTIFY_TIME,
    DEFAULT_REGION,
    DEFAULT_SERVICES,
    DEFAULT_VOD_DAYS,
    DOMAIN,
    LANGUAGES,
    TV_PLATFORMS,
)
from .api import tvs
from .prices import PriceAuthError, PriceClient, PriceCountryError, PriceError
from .services import lg_sources, service_info, service_label
from .tmdb import TmdbAuthError, TmdbClient, TmdbError
from .vod_tracker import VodTracker, VodTrackerAuthError, VodTrackerError

_KEY = {vol.Required(CONF_TMDB_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
_LANGUAGE = LanguageSelector(LanguageSelectorConfig(languages=LANGUAGES, native_name=True))
_TV_FILTER = [EntityFilterSelectorConfig(integration=p, domain="media_player") for p in TV_PLATFORMS]


class MediaLibraryConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup of WatchDB."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Offer the settings that can change later."""
        return MediaLibraryOptionsFlow()

    async def _check_key(self, api_key: str) -> dict[str, str]:
        """Ask TMDB whether it accepts the key and return the error to show, if any."""
        try:
            await TmdbClient(self.hass, api_key=api_key, region=DEFAULT_REGION, services=[]).async_check_key()
        except TmdbAuthError:
            return {CONF_TMDB_API_KEY: "invalid_auth"}
        except TmdbError:
            return {"base": "cannot_connect"}
        return {}

    async def async_step_user(self, user_input: dict[str, str] | None = None) -> FlowResult:
        """Ask for a personal TMDB v3 API key."""
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id("primary")
            self._abort_if_unique_id_configured()
            if not (errors := await self._check_key(user_input[CONF_TMDB_API_KEY])):
                return self.async_create_entry(title="WatchDB", data=user_input)

        config = self.hass.config
        language = config.language.split("-")[0]
        schema = vol.Schema(
            {
                **_KEY,
                vol.Required(CONF_REGION, default=config.country or DEFAULT_REGION): CountrySelector(),
                vol.Required(CONF_LANGUAGE, default=language if language in LANGUAGES else "en"): _LANGUAGE,
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )

    async def async_step_reconfigure(self, user_input: dict[str, str] | None = None) -> FlowResult:
        """Replace the API key."""
        errors = {}
        if user_input is not None and not (errors := await self._check_key(user_input[CONF_TMDB_API_KEY])):
            return self.async_update_reload_and_abort(self._get_reconfigure_entry(), data_updates=user_input)
        return self.async_show_form(step_id="reconfigure", data_schema=vol.Schema(_KEY), errors=errors)


class MediaLibraryOptionsFlow(config_entries.OptionsFlow):
    """Change the settings, one group at a time."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Offer the groups."""
        return self.async_show_menu(step_id="init", menu_options=["region", "services", "tvs", "notifications", "prices", "vod_tracker"])

    @property
    def _settings(self) -> dict[str, Any]:
        return {**self.config_entry.data, **self.config_entry.options}

    def _step(self, step_id: str, fields: dict[Any, Any], user_input: dict[str, Any] | None) -> FlowResult:
        """Show a group with its current values, or store it and keep the other groups."""
        if user_input is None:
            return self.async_show_form(
                step_id=step_id, data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), self._settings)
            )
        # A cleared field is missing from the input and must not keep its old value.
        others = {key: value for key, value in self.config_entry.options.items() if key not in fields}
        return self.async_create_entry(data={**others, **user_input})

    async def async_step_region(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Country and language."""
        return self._step("region", {
            vol.Required(CONF_REGION, default=DEFAULT_REGION): CountrySelector(),
            vol.Required(CONF_LANGUAGE, default=DEFAULT_LANGUAGE): _LANGUAGE,
        }, user_input)

    async def async_step_services(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Streaming services of the chosen country."""
        chosen = self._settings.get(CONF_SERVICES) or list(DEFAULT_SERVICES)
        loaded = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        try:
            available = await loaded["tmdb"].async_providers() if loaded and user_input is None else []
        except TmdbError:
            available = []
        # Chosen services stay in the list, even if TMDB is unreachable or the country has changed.
        names = dict.fromkeys([*available, *chosen, *DEFAULT_SERVICES])
        return self._step("services", {
            vol.Required(CONF_SERVICES, default=chosen): SelectSelector(SelectSelectorConfig(
                options=[SelectOptionDict(value=name, label=service_label(name)) for name in names],
                multiple=True, custom_value=True, mode=SelectSelectorMode.DROPDOWN,
            )),
        }, user_input)

    async def async_step_tvs(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """TVs, the names of the apps on them, and TV mode."""
        settings = self._settings
        infos = [service_info(self.hass, settings, name) for name in settings.get(CONF_SERVICES) or DEFAULT_SERVICES]
        apps = SelectSelector(SelectSelectorConfig(
            options=lg_sources(self.hass), custom_value=True, mode=SelectSelectorMode.DROPDOWN
        ))
        users = SelectSelector(SelectSelectorConfig(
            options=[
                SelectOptionDict(value=user.id, label=user.name or user.id)
                for user in await self.hass.auth.async_get_users()
                if user.is_active and not user.system_generated
            ],
            mode=SelectSelectorMode.DROPDOWN,
        ))

        def per_service(field: str, selector: Any) -> section:
            return section(vol.Schema({
                vol.Optional(info["name"], description={"suggested_value": info[field]}): selector for info in infos
            }), {"collapsed": True})

        scenes = EntitySelector(EntitySelectorConfig(domain=["scene", "script"]))
        movie_night = section(
            vol.Schema({vol.Optional(tv["entity_id"]): scenes for tv in tvs(self.hass, settings)}), {"collapsed": True}
        )

        return self._step("tvs", {
            vol.Optional(CONF_TVS): EntitySelector(EntitySelectorConfig(filter=_TV_FILTER, multiple=True)),
            vol.Optional(CONF_DEFAULT_TV): EntitySelector(EntitySelectorConfig(filter=_TV_FILTER)),
            vol.Optional(CONF_TV_USER): users,
            vol.Optional(CONF_TV_LIBRARY): users,
            vol.Required(CONF_MOVIE_NIGHT): movie_night,
            vol.Required(CONF_LG_APPS): per_service("app", apps),
            vol.Required(CONF_ANDROID_LINKS): per_service("link", TextSelector()),
        }, user_input)

    async def async_step_notifications(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """When to tell people about their saved titles."""
        return self._step("notifications", {
            vol.Required(CONF_NOTIFY, default=True): BooleanSelector(),
            vol.Required(CONF_NOTIFY_SEASONS, default=True): BooleanSelector(),
            vol.Required(CONF_NOTIFY_TIME, default=DEFAULT_NOTIFY_TIME): TimeSelector(),
        }, user_input)

    async def async_step_prices(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Key for the prices of titles none of the services have."""
        saved = self.config_entry.options
        errors = {}
        if user_input is not None:
            # The saved key is never sent to the browser, so an empty field means it stays.
            key = user_input.pop(CONF_PRICES_KEY, "").strip() or saved.get(CONF_PRICES_KEY)
            if user_input[CONF_PRICES_ENABLED]:
                errors = await self._check_prices(key)
            if not errors:
                return self.async_create_entry(data={**saved, **user_input, **({CONF_PRICES_KEY: key} if key else {})})
        schema = vol.Schema({
            vol.Required(CONF_PRICES_ENABLED, default=saved.get(CONF_PRICES_ENABLED, False)): BooleanSelector(),
            vol.Optional(CONF_PRICES_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        })
        return self.async_show_form(
            step_id="prices", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )

    async def _check_prices(self, key: str | None) -> dict[str, str]:
        """Try the key and return the error to show, if any."""
        if not key:
            return {CONF_PRICES_KEY: "key_required"}
        try:
            await PriceClient(self.hass, key=key, region=self._settings.get(CONF_REGION, DEFAULT_REGION)).async_check()
        except PriceAuthError:
            return {CONF_PRICES_KEY: "prices_invalid_auth"}
        except PriceCountryError:
            return {"base": "prices_country"}
        except PriceError:
            return {"base": "prices_cannot_connect"}
        return {}

    async def async_step_vod_tracker(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Address and token of a VOD Tracker server."""
        saved = self.config_entry.options
        errors = {}
        if user_input is not None:
            # The saved token is never sent to the browser, so an empty field means it stays.
            token = user_input.pop(CONF_VOD_TOKEN, "").strip() or saved.get(CONF_VOD_TOKEN)
            user_input[CONF_VOD_DAYS] = int(user_input[CONF_VOD_DAYS])
            if user_input[CONF_VOD_ENABLED]:
                errors = await self._check_vod_tracker(user_input, token)
            if not errors:
                return self.async_create_entry(data={
                    **{key: value for key, value in saved.items() if key != CONF_VOD_URL},
                    **user_input, **({CONF_VOD_TOKEN: token} if token else {}),
                })
        schema = vol.Schema({
            vol.Required(CONF_VOD_ENABLED, default=False): BooleanSelector(),
            vol.Optional(CONF_VOD_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
            vol.Optional(CONF_VOD_TOKEN): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            vol.Required(CONF_VOD_DAYS, default=DEFAULT_VOD_DAYS): NumberSelector(
                NumberSelectorConfig(min=1, max=365, step=1, mode=NumberSelectorMode.BOX)
            ),
        })
        shown = {key: value for key, value in saved.items() if key != CONF_VOD_TOKEN} | (user_input or {})
        return self.async_show_form(
            step_id="vod_tracker", data_schema=self.add_suggested_values_to_schema(schema, shown), errors=errors
        )

    async def _check_vod_tracker(self, user_input: dict[str, Any], token: str | None) -> dict[str, str]:
        """Try the address and token and return the error to show, if any."""
        # The token is part of every request, so it must not travel unencrypted.
        if not (url := user_input.get(CONF_VOD_URL, "")).startswith("https://"):
            return {CONF_VOD_URL: "https_required"}
        if not token:
            return {CONF_VOD_TOKEN: "token_required"}
        try:
            await VodTracker(self.hass, url=url, token=token, days=user_input[CONF_VOD_DAYS]).async_check()
        except VodTrackerAuthError:
            return {CONF_VOD_TOKEN: "vod_invalid_auth"}
        except VodTrackerError:
            return {"base": "vod_cannot_connect"}
        return {}
