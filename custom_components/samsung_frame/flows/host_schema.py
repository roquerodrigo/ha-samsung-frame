"""Form schema of the address of the TV."""

import probatio
from homeassistant.const import CONF_HOST
from homeassistant.helpers import selector


def build_host_schema(default_host: str | None = None) -> probatio.Schema:
    """Return the host form, optionally with a host filled in."""
    return probatio.Schema(
        {
            probatio.Required(
                CONF_HOST,
                default=probatio.UNDEFINED if default_host is None else default_host,
            ): selector.TextSelector(),
        },
    )
