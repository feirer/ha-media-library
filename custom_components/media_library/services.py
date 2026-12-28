"""Names of streaming services and how to open them on a TV."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_ANDROID_LINKS, CONF_LG_APPS, KNOWN_SERVICES, TITLE_LINKS


def service_label(name: str) -> str:
    """Return the name people know instead of TMDB's."""
    return KNOWN_SERVICES.get(name, {}).get("label", name)


def lg_sources(hass: HomeAssistant) -> list[str]:
    """Return the apps and inputs the LG TVs report; empty while they are off."""
    sources: set[str] = set()
    for entry in er.async_get(hass).entities.values():
        if entry.platform == "webostv" and (state := hass.states.get(entry.entity_id)):
            sources.update(state.attributes.get("source_list") or [])
    return sorted(sources, key=str.casefold)


def service_info(hass: HomeAssistant, settings: dict[str, Any], name: str) -> dict[str, str | bool | None]:
    """Return what the page needs to show a service and to open it."""
    known, label = KNOWN_SERVICES.get(name, {}), service_label(name)
    same_name = next((s for s in lg_sources(hass) if s.casefold() in (name.casefold(), label.casefold())), None)
    return {
        "name": name,
        "label": label,
        "app": settings.get(CONF_LG_APPS, {}).get(name) or known.get("lg") or same_name,
        "link": settings.get(CONF_ANDROID_LINKS, {}).get(name) or known.get("link"),
        "titles": name in TITLE_LINKS,
    }
