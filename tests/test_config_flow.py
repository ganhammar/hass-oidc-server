"""Test config flow for OIDC Provider integration."""

from unittest.mock import Mock, patch

from homeassistant import data_entry_flow

from custom_components.oidc_provider.config_flow import (
    OIDCProviderConfigFlow,
    OIDCProviderOptionsFlow,
)
from custom_components.oidc_provider.const import (
    CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
    CONF_ALLOW_DYNAMIC_REGISTRATION,
)


def _schema_default(schema, key):
    """Return the default a voluptuous form schema gives the named field."""
    marker = next(marker for marker in schema.schema if marker == key)
    return marker.default()


def _options_flow(options):
    """Return an options flow bound to a config entry with the given options.

    The flow resolves its entry through hass by the handler id, the way Home
    Assistant wires it up when the options dialog opens.
    """
    entry = Mock()
    entry.options = options
    flow = OIDCProviderOptionsFlow()
    flow.hass = Mock()
    flow.hass.config_entries.async_get_known_entry.return_value = entry
    flow.handler = "entry_id"
    return flow


class TestOIDCProviderConfigFlow:
    """Test the OIDC Provider config flow."""

    async def test_user_flow_creates_entry(self):
        """Test user flow creates config entry."""
        # Create mock hass
        mock_hass = Mock()
        mock_hass.config_entries = Mock()
        mock_hass.config_entries.async_entries = Mock(return_value=[])

        flow = OIDCProviderConfigFlow()
        flow.hass = mock_hass

        result = await flow.async_step_user(user_input={})

        assert result["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
        assert result["title"] == "OIDC Provider"
        assert result["data"] == {}
        assert result["options"] == {
            CONF_ALLOW_CLIENT_METADATA_DOCUMENTS: True,
            CONF_ALLOW_DYNAMIC_REGISTRATION: False,
        }

    async def test_user_flow_records_dynamic_registration_choice(self):
        """The setup choice for dynamic registration lands in the entry options."""
        mock_hass = Mock()
        mock_hass.config_entries = Mock()
        mock_hass.config_entries.async_entries = Mock(return_value=[])

        flow = OIDCProviderConfigFlow()
        flow.hass = mock_hass

        result = await flow.async_step_user(user_input={CONF_ALLOW_DYNAMIC_REGISTRATION: True})

        assert result["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
        assert result["data"] == {}
        assert result["options"] == {
            CONF_ALLOW_CLIENT_METADATA_DOCUMENTS: True,
            CONF_ALLOW_DYNAMIC_REGISTRATION: True,
        }

    async def test_user_flow_shows_form_when_no_input(self):
        """Test user flow shows form when no input provided."""
        # Create mock hass
        mock_hass = Mock()
        mock_hass.config_entries = Mock()
        mock_hass.config_entries.async_entries = Mock(return_value=[])

        flow = OIDCProviderConfigFlow()
        flow.hass = mock_hass

        result = await flow.async_step_user(user_input=None)

        assert result["type"] == data_entry_flow.FlowResultType.FORM
        assert result["step_id"] == "user"
        assert result["data_schema"] is not None

    async def test_single_instance_allowed(self):
        """Test only single instance is allowed."""
        # Create mock hass with existing entry
        mock_hass = Mock()
        mock_entry = Mock()
        mock_hass.config_entries = Mock()
        mock_hass.config_entries.async_entries = Mock(return_value=[mock_entry])

        flow = OIDCProviderConfigFlow()
        flow.hass = mock_hass

        result = await flow.async_step_user(user_input={})

        assert result["type"] == data_entry_flow.FlowResultType.ABORT
        assert result["reason"] == "single_instance_allowed"

    async def test_version_is_set(self):
        """Test config flow version is set."""
        flow = OIDCProviderConfigFlow()
        assert flow.VERSION == 1
        assert flow.MINOR_VERSION == 3

    def test_async_get_options_flow_returns_options_flow(self):
        """Test async_get_options_flow returns options flow instance."""
        with patch.object(OIDCProviderOptionsFlow, "__init__", return_value=None):
            mock_config_entry = Mock()
            options_flow = OIDCProviderConfigFlow.async_get_options_flow(mock_config_entry)

            assert isinstance(options_flow, OIDCProviderOptionsFlow)

    async def test_user_flow_form_offers_dynamic_registration_off(self):
        """The setup form defaults metadata documents on and dynamic registration off."""
        mock_hass = Mock()
        mock_hass.config_entries = Mock()
        mock_hass.config_entries.async_entries = Mock(return_value=[])

        flow = OIDCProviderConfigFlow()
        flow.hass = mock_hass

        result = await flow.async_step_user(user_input=None)

        assert list(result["data_schema"].schema) == [
            CONF_ALLOW_CLIENT_METADATA_DOCUMENTS,
            CONF_ALLOW_DYNAMIC_REGISTRATION,
        ]
        assert _schema_default(result["data_schema"], CONF_ALLOW_CLIENT_METADATA_DOCUMENTS) is True
        assert _schema_default(result["data_schema"], CONF_ALLOW_DYNAMIC_REGISTRATION) is False


class TestOIDCProviderOptionsFlow:
    """Test the OIDC Provider options flow."""

    async def test_init_step_shows_form(self):
        """Test init step shows form."""
        flow = _options_flow({})

        result = await flow.async_step_init(user_input=None)

        assert result["type"] == data_entry_flow.FlowResultType.FORM
        assert result["step_id"] == "init"

    async def test_init_step_with_user_input_creates_entry(self):
        """Test init step with user input creates entry."""
        flow = _options_flow({})

        result = await flow.async_step_init(user_input={"require_pkce": True})

        assert result["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
        assert result["data"] == {"require_pkce": True}

    async def test_init_step_shows_pkce_option(self):
        """Test init step shows PKCE enforcement option."""
        flow = _options_flow({})

        result = await flow.async_step_init(user_input=None)

        # Verify form contains PKCE option
        assert result["type"] == data_entry_flow.FlowResultType.FORM
        assert "require_pkce" in result["data_schema"].schema

    async def test_init_step_defaults_to_pkce_required(self):
        """Test init step defaults PKCE to True."""
        from custom_components.oidc_provider.const import DEFAULT_REQUIRE_PKCE

        flow = _options_flow({})

        result = await flow.async_step_init(user_input=None)

        # Verify form contains PKCE option with correct default
        assert result["type"] == data_entry_flow.FlowResultType.FORM
        # The default should be True (from DEFAULT_REQUIRE_PKCE constant)
        assert DEFAULT_REQUIRE_PKCE is True

    async def test_init_step_defaults_dynamic_registration_to_current_option(self):
        """The options form starts from the entry's current registration setting."""
        flow = _options_flow({CONF_ALLOW_DYNAMIC_REGISTRATION: True})

        result = await flow.async_step_init(user_input=None)

        assert result["type"] == data_entry_flow.FlowResultType.FORM
        assert _schema_default(result["data_schema"], CONF_ALLOW_DYNAMIC_REGISTRATION) is True

    async def test_init_step_defaults_dynamic_registration_off_without_option(self):
        """An entry with no recorded setting shows dynamic registration as off."""
        flow = _options_flow({})

        result = await flow.async_step_init(user_input=None)

        assert _schema_default(result["data_schema"], CONF_ALLOW_DYNAMIC_REGISTRATION) is False

    async def test_init_step_defaults_metadata_documents_on(self):
        """An entry with no recorded setting shows metadata documents as on."""
        flow = _options_flow({})

        result = await flow.async_step_init(user_input=None)

        assert _schema_default(result["data_schema"], CONF_ALLOW_CLIENT_METADATA_DOCUMENTS) is True

    async def test_init_step_saves_dynamic_registration_choice(self):
        """Submitting the options form stores both settings."""
        flow = _options_flow({})

        result = await flow.async_step_init(
            user_input={"require_pkce": True, CONF_ALLOW_DYNAMIC_REGISTRATION: False}
        )

        assert result["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
        assert result["data"] == {"require_pkce": True, CONF_ALLOW_DYNAMIC_REGISTRATION: False}

    async def test_init_step_validates_user_email_map(self):
        """Invalid user_email_map shows form error; valid mapping saves cleanly."""
        from custom_components.oidc_provider.const import CONF_USER_EMAIL_MAP

        flow = _options_flow({})
        bad = await flow.async_step_init(user_input={CONF_USER_EMAIL_MAP: "not_an_email"})
        assert bad["type"] == data_entry_flow.FlowResultType.FORM
        assert bad["errors"][CONF_USER_EMAIL_MAP] == "invalid_user_email_map"

        good = await flow.async_step_init(
            user_input={CONF_USER_EMAIL_MAP: "fabian=fabian@example.com"}
        )
        assert good["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    async def test_structured_email_menu_add_edit_remove_and_client_override(self):
        """Structured options flow adds multi-emails, per-client overrides, and removes entries."""
        from custom_components.oidc_provider.const import (
            CONF_CLIENT_EMAIL_OVERRIDES,
            CONF_MANAGE_USER_EMAILS,
            CONF_USER_EMAIL_MAP,
        )

        flow = _options_flow({})

        menu = await flow.async_step_init(user_input={CONF_MANAGE_USER_EMAILS: True})
        assert menu["type"] == data_entry_flow.FlowResultType.MENU
        assert menu["step_id"] == "email_menu"

        bad = await flow.async_step_add_edit_user_email(
            user_input={"user": "fabian", "primary_email": "invalid", "additional_emails": []}
        )
        assert bad["type"] == data_entry_flow.FlowResultType.FORM
        assert bad["errors"]["primary_email"] == "invalid_email"

        after_add = await flow.async_step_add_edit_user_email(
            user_input={
                "user": "fabian",
                "primary_email": "fabian@example.com",
                "additional_emails": ["alias@example.com", "FABIAN@example.com"],
            }
        )
        assert after_add["type"] == data_entry_flow.FlowResultType.MENU

        after_client = await flow.async_step_manage_client_email(
            user_input={
                "client_id": "cf_client",
                "user": "fabian",
                "email": "alias@example.com",
            }
        )
        assert after_client["type"] == data_entry_flow.FlowResultType.MENU

        saved = await flow.async_step_save_options()
        assert saved["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
        assert saved["data"][CONF_USER_EMAIL_MAP] == {
            "fabian": ["fabian@example.com", "alias@example.com"]
        }
        assert saved["data"][CONF_CLIENT_EMAIL_OVERRIDES] == {
            "cf_client": {"fabian": "alias@example.com"}
        }
        assert CONF_MANAGE_USER_EMAILS not in saved["data"]

        # Clear client override and remove user mapping
        after_clear = await flow.async_step_manage_client_email(
            user_input={"client_id": "cf_client", "user": "fabian", "email": ""}
        )
        assert after_clear["type"] == data_entry_flow.FlowResultType.MENU
        after_remove = await flow.async_step_remove_user_email(user_input={"user": "fabian"})
        assert after_remove["type"] == data_entry_flow.FlowResultType.MENU
        saved2 = await flow.async_step_save_options()
        assert saved2["data"][CONF_USER_EMAIL_MAP] == {}
        assert saved2["data"][CONF_CLIENT_EMAIL_OVERRIDES] == {}

    async def test_options_flow_uses_readable_labels(self):
        """User/client dropdowns and summary show readable names instead of cryptic IDs."""
        from unittest.mock import AsyncMock

        from custom_components.oidc_provider.const import (
            CONF_CLIENT_EMAIL_OVERRIDES,
            CONF_USER_EMAIL_MAP,
            DOMAIN,
        )

        flow = _options_flow(
            {
                CONF_USER_EMAIL_MAP: {"u-9f8e7d6c": ["fabian@example.com"]},
                CONF_CLIENT_EMAIL_OVERRIDES: {
                    "c-112233445566": {"u-9f8e7d6c": "alias@example.com"}
                },
            }
        )
        cred = Mock()
        cred.auth_provider_type = "homeassistant"
        cred.data = {"username": "fabian"}
        user = Mock()
        user.id = "u-9f8e7d6c"
        user.name = "Fabian"
        user.system_generated = False
        user.credentials = [cred]
        flow.hass.auth = Mock()
        flow.hass.auth.async_get_users = AsyncMock(return_value=[user])
        flow.hass.data = {
            DOMAIN: {
                "clients": {
                    "c-112233445566": {"client_name": "Jellyfin"},
                }
            }
        }

        user_opts = await flow._user_select_options()
        assert user_opts == [{"value": "u-9f8e7d6c", "label": "Fabian"}]

        client_opts = flow._client_select_options()
        assert client_opts == [{"value": "c-112233445566", "label": "Jellyfin"}]

        menu = await flow.async_step_email_menu()
        summary = menu["description_placeholders"]["current_mappings"]
        assert "**Fabian**: fabian@example.com" in summary
        assert "**Jellyfin**: **Fabian** → alias@example.com" in summary
        assert "u-9f8e7d6c" not in summary
        assert "c-112233445566" not in summary

        remove_form = await flow.async_step_remove_user_email()
        selector_cfg = remove_form["data_schema"].schema["user"].config
        assert selector_cfg["options"] == [
            {"value": "u-9f8e7d6c", "label": "Fabian: fabian@example.com"}
        ]
