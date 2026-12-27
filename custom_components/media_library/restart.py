"""Tell when an update waits for a restart: until then Home Assistant keeps running the old code."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import async_get_integration

from .const import DOMAIN

ISSUE_ID = "restart_required"


def _installed_version() -> str | None:
    """Return the version on disk, or None while the files are being replaced."""
    try:
        return json.loads((Path(__file__).parent / "manifest.json").read_text())["version"]
    except (OSError, ValueError, KeyError):
        return None


async def async_waiting_version(hass: HomeAssistant) -> str | None:
    """Return the installed version if another one is running, and keep the repair issue in step."""
    installed = await hass.async_add_executor_job(_installed_version)
    if installed is None:
        return None
    if installed == str((await async_get_integration(hass, DOMAIN)).version):
        ir.async_delete_issue(hass, DOMAIN, ISSUE_ID)
        return None
    ir.async_create_issue(
        hass, DOMAIN, ISSUE_ID, is_fixable=True, severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_ID, translation_placeholders={"version": installed},
    )
    return installed
