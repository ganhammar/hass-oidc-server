"""Config flow for OIDC Provider integration."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback

from .const import (
    CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
    CONF_ALLOW_DYNAMIC_REGISTRATION,
    CONF_EMAIL_VERIFIED_MAPPED_USERS,
    CONF_REQUIRE_PKCE,
    CONF_USER_EMAIL_MAP,
    DEFAULT_ALLOW_CLIENT_METADATA_DOCUMENTS,
    DEFAULT_ALLOW_DYNAMIC_REGISTRATION,
    DEFAULT_EMAIL_VERIFIED_MAPPED_USERS,
    DEFAULT_REQUIRE_PKCE,
    DEFAULT_USER_EMAIL_MAP,
    DOMAIN,
    PANEL_CLIENTS_PATH,
    PANEL_SESSIONS_PATH,
)
from .http import _parse_user_email_map


class OIDCProviderConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for OIDC Provider."""

    VERSION = 1
    # Entries from minor version 3 on record the dynamic registration and client
    # metadata document choices in their options; async_migrate_entry brings
    # older entries up to it.
    MINOR_VERSION = 3

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            return self.async_create_entry(
                title="OIDC Provider",
                data={},
                options={
                    CONF_ALLOW_CLIENT_METADATA_DOCUMENTS: user_input.get(
                        CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
                        DEFAULT_ALLOW_CLIENT_METADATA_DOCUMENTS,
                    ),
                    CONF_ALLOW_DYNAMIC_REGISTRATION: user_input.get(
                        CONF_ALLOW_DYNAMIC_REGISTRATION, DEFAULT_ALLOW_DYNAMIC_REGISTRATION
                    ),
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
                        default=DEFAULT_ALLOW_CLIENT_METADATA_DOCUMENTS,
                    ): bool,
                    vol.Optional(
                        CONF_ALLOW_DYNAMIC_REGISTRATION,
                        default=DEFAULT_ALLOW_DYNAMIC_REGISTRATION,
                    ): bool,
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return OIDCProviderOptionsFlow()


class OIDCProviderOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for OIDC Provider."""

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            raw_map = user_input.get(CONF_USER_EMAIL_MAP)
            if raw_map is not None:
                try:
                    _parse_user_email_map(raw_map)
                except ValueError:
                    errors[CONF_USER_EMAIL_MAP] = "invalid_user_email_map"
            if not errors:
                return self.async_create_entry(title="", data=user_input)

        # Get current options, defaulting to empty dict if None
        options = self.config_entry.options or {}

        return self.async_show_form(
            step_id="init",
            errors=errors,
            description_placeholders={
                "clients_url": PANEL_CLIENTS_PATH,
                "sessions_url": PANEL_SESSIONS_PATH,
            },
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_REQUIRE_PKCE,
                        default=options.get(CONF_REQUIRE_PKCE, DEFAULT_REQUIRE_PKCE),
                    ): bool,
                    vol.Optional(
                        CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
                        default=options.get(
                            CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
                            DEFAULT_ALLOW_CLIENT_METADATA_DOCUMENTS,
                        ),
                    ): bool,
                    vol.Optional(
                        CONF_ALLOW_DYNAMIC_REGISTRATION,
                        default=options.get(
                            CONF_ALLOW_DYNAMIC_REGISTRATION, DEFAULT_ALLOW_DYNAMIC_REGISTRATION
                        ),
                    ): bool,
                    vol.Optional(
                        CONF_USER_EMAIL_MAP,
                        default=options.get(CONF_USER_EMAIL_MAP, DEFAULT_USER_EMAIL_MAP),
                    ): str,
                    vol.Optional(
                        CONF_EMAIL_VERIFIED_MAPPED_USERS,
                        default=options.get(
                            CONF_EMAIL_VERIFIED_MAPPED_USERS,
                            DEFAULT_EMAIL_VERIFIED_MAPPED_USERS,
                        ),
                    ): bool,
                }
            ),
        )
