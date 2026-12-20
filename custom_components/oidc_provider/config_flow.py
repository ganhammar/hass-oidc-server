"""Config flow for OIDC Provider integration."""

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
    CONF_ALLOW_DYNAMIC_REGISTRATION,
    CONF_CLIENT_EMAIL_OVERRIDES,
    CONF_EMAIL_VERIFIED_MAPPED_USERS,
    CONF_MANAGE_USER_EMAILS,
    CONF_REQUIRE_PKCE,
    CONF_USER_EMAIL_MAP,
    DEFAULT_ALLOW_CLIENT_METADATA_DOCUMENTS,
    DEFAULT_ALLOW_DYNAMIC_REGISTRATION,
    DEFAULT_CLIENT_EMAIL_OVERRIDES,
    DEFAULT_EMAIL_VERIFIED_MAPPED_USERS,
    DEFAULT_MANAGE_USER_EMAILS,
    DEFAULT_REQUIRE_PKCE,
    DEFAULT_USER_EMAIL_MAP,
    DOMAIN,
    PANEL_CLIENTS_PATH,
    PANEL_SESSIONS_PATH,
)
from .http import (
    _dedupe_emails,
    _looks_like_email,
    _parse_client_email_overrides,
    _parse_user_email_map,
)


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

    def __init__(self) -> None:
        """Initialize the options flow."""
        self._working_options: dict[str, Any] = {}

    async def _user_select_options(self) -> list[dict[str, str]]:
        """Build SelectSelector options for non-system Home Assistant users."""
        auth = getattr(self.hass, "auth", None) if self.hass else None
        if auth is None or not hasattr(auth, "async_get_users"):
            return []
        try:
            users = await auth.async_get_users()
        except TypeError:
            return []
        if not isinstance(users, (list, tuple, set)):
            return []
        options: list[dict[str, str]] = []
        for user in users:
            if getattr(user, "system_generated", False):
                continue
            uid = str(getattr(user, "id", "") or "").strip()
            if not uid:
                continue
            uname = ""
            for cred in getattr(user, "credentials", []) or []:
                if getattr(cred, "auth_provider_type", "") == "homeassistant":
                    cred_data = getattr(cred, "data", None) or {}
                    uname = str(cred_data.get("username", "") or "").strip()
                    if uname:
                        break
            display = str(getattr(user, "name", "") or uid).strip()
            label = (
                f"{display} ({uname})"
                if uname and uname.lower() != display.lower()
                else display
            )
            options.append({"value": uid, "label": label})
        options.sort(key=lambda opt: opt["label"].lower())
        return options

    def _client_select_options(self) -> list[dict[str, str]]:
        """Build SelectSelector options for registered OIDC clients."""
        data = getattr(self.hass, "data", None) if self.hass else None
        if not isinstance(data, dict):
            return []
        clients = data.get(DOMAIN, {}).get("clients", {})
        if not isinstance(clients, dict):
            return []
        name_counts: dict[str, int] = {}
        for cid, client in clients.items():
            if isinstance(client, dict):
                name = str(client.get("client_name") or cid).strip()
                name_counts[name] = name_counts.get(name, 0) + 1
        options = [
            {
                "value": str(cid),
                "label": (
                    f"{name} ({str(cid)[:8]})"
                    if name_counts.get(name, 0) > 1
                    else name
                ),
            }
            for cid, client in clients.items()
            if isinstance(client, dict)
            for name in (str(client.get("client_name") or cid).strip(),)
        ]
        options.sort(key=lambda opt: opt["label"].lower())
        return options

    async def _user_label_map(
        self, user_options: list[dict[str, str]] | None = None
    ) -> dict[str, str]:
        """Map Home Assistant user IDs and usernames (lowercased) to readable labels."""
        label_map: dict[str, str] = {}
        opts = user_options if user_options is not None else await self._user_select_options()
        for opt in opts:
            label_map[opt["value"].lower()] = opt["label"]
        auth = getattr(self.hass, "auth", None) if self.hass else None
        if auth is not None and hasattr(auth, "async_get_users"):
            try:
                users = await auth.async_get_users()
            except TypeError:
                users = []
            if isinstance(users, (list, tuple, set)):
                for user in users:
                    if getattr(user, "system_generated", False):
                        continue
                    uid = str(getattr(user, "id", "") or "").strip()
                    display = str(getattr(user, "name", "") or uid).strip()
                    uname = ""
                    for cred in getattr(user, "credentials", []) or []:
                        if getattr(cred, "auth_provider_type", "") == "homeassistant":
                            cred_data = getattr(cred, "data", None) or {}
                            uname = str(cred_data.get("username", "") or "").strip()
                            if uname:
                                break
                    label = (
                        f"{display} ({uname})"
                        if uname and uname.lower() != display.lower()
                        else display
                    )
                    if uid:
                        label_map[uid.lower()] = label
                    if uname:
                        label_map[uname.lower()] = label
        return label_map

    def _client_label_map(
        self, client_options: list[dict[str, str]] | None = None
    ) -> dict[str, str]:
        """Map OIDC client IDs to human-readable client names."""
        opts = client_options if client_options is not None else self._client_select_options()
        return {opt["value"]: opt["label"] for opt in opts}

    def _format_mappings_summary(
        self,
        user_labels: dict[str, str] | None = None,
        client_labels: dict[str, str] | None = None,
    ) -> str:
        """Render a human-readable summary of current email mappings and overrides."""
        try:
            user_map = _parse_user_email_map(self._working_options.get(CONF_USER_EMAIL_MAP))
        except ValueError:
            user_map = {}
        try:
            overrides = _parse_client_email_overrides(
                self._working_options.get(CONF_CLIENT_EMAIL_OVERRIDES)
            )
        except ValueError:
            overrides = {}

        u_labels = user_labels or {}
        c_labels = client_labels or {}

        lines: list[str] = []
        if user_map:
            lines.append("**User emails:**")
            for ukey, emails in user_map.items():
                display_user = u_labels.get(ukey.lower(), ukey)
                lines.append(f"- **{display_user}**: {', '.join(emails)}")
        else:
            lines.append("No user email mappings configured.")

        if overrides:
            lines.append("")
            lines.append("**Per-client overrides:**")
            for cid, users in overrides.items():
                display_client = c_labels.get(cid, cid)
                pairs = ", ".join(
                    f"**{u_labels.get(u.lower(), u)}** → {e}" for u, e in users.items()
                )
                lines.append(f"- **{display_client}**: {pairs}")
        return "\n".join(lines)

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        errors: dict[str, str] = {}
        options = dict(self.config_entry.options or {})

        if user_input is not None:
            raw_map = user_input.get(CONF_USER_EMAIL_MAP)
            if raw_map is not None:
                try:
                    _parse_user_email_map(raw_map)
                except ValueError:
                    errors[CONF_USER_EMAIL_MAP] = "invalid_user_email_map"
            raw_overrides = user_input.get(CONF_CLIENT_EMAIL_OVERRIDES)
            if raw_overrides is not None:
                try:
                    _parse_client_email_overrides(raw_overrides)
                except ValueError:
                    errors[CONF_CLIENT_EMAIL_OVERRIDES] = "invalid_client_email_overrides"

            if not errors:
                manage_emails = bool(user_input.get(CONF_MANAGE_USER_EMAILS, False))
                merged = {
                    **options,
                    **{k: v for k, v in user_input.items() if k != CONF_MANAGE_USER_EMAILS},
                }
                self._working_options = merged
                if manage_emails:
                    return await self.async_step_email_menu()
                return self.async_create_entry(title="", data=merged)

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
                        CONF_EMAIL_VERIFIED_MAPPED_USERS,
                        default=options.get(
                            CONF_EMAIL_VERIFIED_MAPPED_USERS,
                            DEFAULT_EMAIL_VERIFIED_MAPPED_USERS,
                        ),
                    ): bool,
                    vol.Optional(
                        CONF_MANAGE_USER_EMAILS,
                        default=DEFAULT_MANAGE_USER_EMAILS,
                    ): bool,
                }
            ),
        )

    async def async_step_email_menu(self, user_input=None):
        """Show the user email mapping & per-client override menu."""
        if not self._working_options:
            self._working_options = dict(self.config_entry.options or {})
        user_labels = await self._user_label_map()
        client_labels = self._client_label_map()
        return self.async_show_menu(
            step_id="email_menu",
            menu_options=[
                "add_edit_user_email",
                "remove_user_email",
                "manage_client_email",
                "save_options",
            ],
            description_placeholders={
                "current_mappings": self._format_mappings_summary(
                    user_labels=user_labels,
                    client_labels=client_labels,
                )
            },
        )

    async def async_step_add_edit_user_email(self, user_input=None):
        """Add or update a user's primary and additional email addresses."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_key = str(user_input.get("user") or "").strip().lower()
            primary = str(user_input.get("primary_email") or "").strip()
            additional = [
                str(e).strip()
                for e in (user_input.get("additional_emails") or [])
                if str(e).strip()
            ]
            if not user_key:
                errors["user"] = "invalid_user"
            elif not _looks_like_email(primary):
                errors["primary_email"] = "invalid_email"
            else:
                try:
                    emails = _dedupe_emails([primary, *additional])
                except ValueError:
                    errors["additional_emails"] = "invalid_email"
                else:
                    try:
                        current = _parse_user_email_map(
                            self._working_options.get(CONF_USER_EMAIL_MAP, DEFAULT_USER_EMAIL_MAP)
                        )
                    except ValueError:
                        current = {}
                    current[user_key] = emails
                    self._working_options[CONF_USER_EMAIL_MAP] = current
                    return await self.async_step_email_menu()

        user_options = await self._user_select_options()
        return self.async_show_form(
            step_id="add_edit_user_email",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("user"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=user_options,
                            custom_value=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Required("primary_email"): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)
                    ),
                    vol.Optional("additional_emails", default=[]): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[],
                            multiple=True,
                            custom_value=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
        )

    async def async_step_remove_user_email(self, user_input=None):
        """Remove a configured user email mapping."""
        try:
            current = _parse_user_email_map(
                self._working_options.get(CONF_USER_EMAIL_MAP, DEFAULT_USER_EMAIL_MAP)
            )
        except ValueError:
            current = {}
        if not current:
            return await self.async_step_email_menu()

        if user_input is not None:
            key = str(user_input.get("user") or "").strip().lower()
            current.pop(key, None)
            self._working_options[CONF_USER_EMAIL_MAP] = current
            return await self.async_step_email_menu()

        user_labels = await self._user_label_map()
        opts = [
            {"value": k, "label": f"{user_labels.get(k.lower(), k)}: {', '.join(v)}"}
            for k, v in current.items()
        ]
        opts.sort(key=lambda opt: opt["label"].lower())
        return self.async_show_form(
            step_id="remove_user_email",
            data_schema=vol.Schema(
                {
                    vol.Required("user"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=opts,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_manage_client_email(self, user_input=None):
        """Set or clear a per-client email override for a user."""
        errors: dict[str, str] = {}
        if user_input is not None:
            cid = str(user_input.get("client_id") or "").strip()
            user_key = str(user_input.get("user") or "").strip().lower()
            email = str(user_input.get("email") or "").strip()
            if not cid:
                errors["client_id"] = "invalid_client"
            elif not user_key:
                errors["user"] = "invalid_user"
            elif email and not _looks_like_email(email):
                errors["email"] = "invalid_email"
            else:
                try:
                    overrides = _parse_client_email_overrides(
                        self._working_options.get(
                            CONF_CLIENT_EMAIL_OVERRIDES, DEFAULT_CLIENT_EMAIL_OVERRIDES
                        )
                    )
                except ValueError:
                    overrides = {}
                if not email:
                    if cid in overrides:
                        overrides[cid].pop(user_key, None)
                        if not overrides[cid]:
                            overrides.pop(cid, None)
                else:
                    overrides.setdefault(cid, {})[user_key] = email
                self._working_options[CONF_CLIENT_EMAIL_OVERRIDES] = overrides
                return await self.async_step_email_menu()

        user_options = await self._user_select_options()
        client_options = self._client_select_options()
        return self.async_show_form(
            step_id="manage_client_email",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("client_id"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=client_options,
                            custom_value=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Required("user"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=user_options,
                            custom_value=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional("email", default=""): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)
                    ),
                }
            ),
        )

    async def async_step_save_options(self, user_input=None):
        """Save all options and close the options flow."""
        return self.async_create_entry(title="", data=self._working_options)
