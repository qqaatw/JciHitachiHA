"""Unit tests for JciHitachiClimateEntity (HA 2027.11 properties & 0.5°C precise temp)."""
import pytest

from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature

from custom_components.jcihitachi_tw.climate import JciHitachiClimateEntity
from custom_components.jcihitachi_tw.const import DOMAIN, UPDATED_DATA


BASE_AC_SUPPORT = {
    "FanSpeed": 0b11111,
    "Mode": 0b11111,
    "HorizontalWindDirectionSetting": 1,
    "VerticalWindDirectionSwitch": 1,
    "PowerSaving": 3,
    "MildewProof": 3,
    "QuickMode": 3,
    "min_temp": 16,
    "max_temp": 32,
}


def _make_climate_entity(fake_types, support_overrides=None, status_overrides=None):
    support_data = dict(BASE_AC_SUPPORT)
    if support_overrides:
        support_data.update(support_overrides)

    status_data = {
        "power": "on",
        "mode": "cool",
        "energy_save": "disabled",
        "indoor_temp": 24,
        "target_temp": 25,
        "min_temp": 16,
        "max_temp": 32,
    }
    if status_overrides:
        status_data.update(status_overrides)

    thing = fake_types.FakeThing(
        name="Living Room AC",
        thing_type="AC",
        gateway_mac_address="11:22:33:44:55:66",
        support_code_data=support_data,
        status_code_data=status_data,
    )
    status = fake_types.FakeStatus(status_data)
    api = fake_types.FakeAPI(
        things={thing.name: thing},
        statuses={thing.name: status},
    )
    coordinator = fake_types.FakeCoordinator()
    hass = fake_types.FakeHass(api=api, coordinator=coordinator)

    entity = JciHitachiClimateEntity(thing, coordinator)
    entity.hass = hass
    return entity, api, hass


def test_ha_2027_11_native_temperature_properties(fake_types):
    """Uses native_* properties and removes deprecated properties."""
    assert "native_temperature_unit" in JciHitachiClimateEntity.__dict__
    assert "native_current_temperature" in JciHitachiClimateEntity.__dict__
    assert "native_target_temperature" in JciHitachiClimateEntity.__dict__

    assert "temperature_unit" not in JciHitachiClimateEntity.__dict__
    assert "current_temperature" not in JciHitachiClimateEntity.__dict__
    assert "target_temperature" not in JciHitachiClimateEntity.__dict__

    entity, _, _ = _make_climate_entity(fake_types)
    assert entity.native_temperature_unit == UnitOfTemperature.CELSIUS


class TestPreciseCapableAC:
    """Tests for RAS-28HQP1 and other 0.5°C precise-capable ACs."""

    PRECISE_SUPPORT = {"min_temp_precise": 32, "max_temp_precise": 64}

    def test_supports_precise_temp_and_step(self, fake_types):
        entity, _, _ = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
        )
        assert entity._supports_precise_temp() is True
        assert entity.target_temperature_step == 0.5

    def test_native_current_temperature_precise(self, fake_types):
        entity, _, _ = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
            status_overrides={"IndoorTemperaturePrecise": 49, "indoor_temp": 24},
        )
        assert entity.native_current_temperature == 24.5

    @pytest.mark.parametrize("bad_val", ["unsupported", True, False, None, 65535])
    def test_native_current_temperature_fallback_on_invalid_or_sentinel(
        self, fake_types, bad_val
    ):
        entity, _, _ = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
            status_overrides={"IndoorTemperaturePrecise": bad_val, "indoor_temp": 24},
        )
        assert entity.native_current_temperature == 24

    def test_native_target_temperature_precise_and_prev_target(self, fake_types):
        entity, _, hass = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
            status_overrides={"TemperatureSettingPrecise": 51, "target_temp": 25},
        )
        assert entity.native_target_temperature == 25.5
        assert entity._prev_target == 25.5

        # Switch to fan mode where both precise and legacy target are sentinel 65535
        hass.data[DOMAIN][UPDATED_DATA]["Living Room AC"] = fake_types.FakeStatus(
            {
                "power": "on",
                "mode": "fan",
                "energy_save": "disabled",
                "TemperatureSettingPrecise": 65535,
                "target_temp": 65535,
                "min_temp": 16,
                "max_temp": 32,
            }
        )
        assert entity.native_target_temperature == 25.5

        # Eco mode with sentinel 65535 also keeps previous precise target
        hass.data[DOMAIN][UPDATED_DATA]["Living Room AC"] = fake_types.FakeStatus(
            {
                "power": "on",
                "mode": "cool",
                "energy_save": "enabled",
                "TemperatureSettingPrecise": 65535,
                "target_temp": 65535,
                "min_temp": 16,
                "max_temp": 32,
            }
        )
        assert entity.native_target_temperature == 25.5

    @pytest.mark.parametrize(
        "mode,energy_save",
        [
            ("fan", "disabled"),
            ("auto", "disabled"),
            ("cool", "enabled"),
            ("cool", "disabled"),
        ],
    )
    def test_native_target_temperature_sentinel_does_not_clobber_prev_target_with_stale_target_temp(
        self, fake_types, mode, energy_save
    ):
        entity, _, hass = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
            status_overrides={"TemperatureSettingPrecise": 51, "target_temp": 25},
        )
        assert entity.native_target_temperature == 25.5
        assert entity._prev_target == 25.5

        # TemperatureSettingPrecise reports sentinel 65535 while legacy target_temp still holds stale 25
        hass.data[DOMAIN][UPDATED_DATA]["Living Room AC"] = fake_types.FakeStatus(
            {
                "power": "on",
                "mode": mode,
                "energy_save": energy_save,
                "TemperatureSettingPrecise": 65535,
                "target_temp": 25,
                "min_temp": 16,
                "max_temp": 32,
            }
        )
        assert entity.native_target_temperature == 25.5
        assert entity._prev_target == 25.5

    def test_native_target_temperature_ignores_zero_precise(self, fake_types):
        entity, _, _ = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
            status_overrides={"TemperatureSettingPrecise": 0, "target_temp": 25},
        )
        assert entity.native_target_temperature == 25

    def test_precise_bounds_reflected_in_min_max_and_prev_target(self, fake_types):
        entity, _, _ = _make_climate_entity(
            fake_types,
            support_overrides={
                "min_temp": 16,
                "max_temp": 32,
                "min_temp_precise": 33,
                "max_temp_precise": 63,
            },
            status_overrides={"min_temp": 16, "max_temp": 32},
        )
        assert entity.min_temp == 16.5
        assert entity.max_temp == 31.5
        assert entity._prev_target == 16.5

    def test_native_target_temperature_ignores_bool(self, fake_types):
        entity, _, _ = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
            status_overrides={"TemperatureSettingPrecise": True, "target_temp": 26},
        )
        assert entity.native_target_temperature == 26

    def test_native_temperatures_return_none_when_status_missing(self, fake_types):
        entity, _, hass = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
        )
        hass.data[DOMAIN][UPDATED_DATA]["Living Room AC"] = None
        assert entity.native_current_temperature is None
        assert entity.native_target_temperature is None

    @pytest.mark.parametrize(
        "requested_temp,expected_precise",
        [
            (25.5, 51),
            (25.3, 51),
            (25.2, 50),
            (16.0, 32),
            (32.0, 64),
            (10.0, 32),  # clamped to min
            (40.0, 64),  # clamped to max
        ],
    )
    def test_set_temperature_precise_rounding_and_clamping(
        self, fake_types, requested_temp, expected_precise
    ):
        entity, api, _ = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
        )
        entity.set_temperature(**{ATTR_TEMPERATURE: requested_temp})
        assert api.set_status_calls == [
            {
                "status_name": "TemperatureSettingPrecise",
                "device_name": "Living Room AC",
                "status_value": expected_precise,
                "status_str_value": None,
            }
        ]

    def test_set_temperature_clamps_to_precise_bounds(self, fake_types):
        """Also clamps to [min_temp_precise, max_temp_precise] when tighter than [min_temp, max_temp]."""
        entity, api, _ = _make_climate_entity(
            fake_types,
            support_overrides={"min_temp_precise": 34, "max_temp_precise": 60},
            status_overrides={"min_temp": 16, "max_temp": 32},
        )
        entity.set_temperature(**{ATTR_TEMPERATURE: 16.0})
        entity.set_temperature(**{ATTR_TEMPERATURE: 32.0})
        assert [c["status_value"] for c in api.set_status_calls] == [34, 60]

    def test_set_temperature_missing_arg_is_noop(self, fake_types):
        entity, api, _ = _make_climate_entity(
            fake_types,
            support_overrides=self.PRECISE_SUPPORT,
        )
        entity.set_temperature()
        assert api.set_status_calls == []


class TestSupportsPreciseTempEdgeCases:
    @pytest.mark.parametrize(
        "overrides,expected",
        [
            ({}, False),
            ({"min_temp_precise": 32}, False),
            ({"max_temp_precise": 64}, False),
            ({"min_temp_precise": True, "max_temp_precise": 64}, False),
            ({"min_temp_precise": 32, "max_temp_precise": False}, False),
            ({"min_temp_precise": 64, "max_temp_precise": 32}, False),
            ({"min_temp_precise": "unsupported", "max_temp_precise": 64}, False),
            ({"min_temp_precise": 32.0, "max_temp_precise": 64.0}, False),
            ({"min_temp_precise": 32, "max_temp_precise": 32}, True),
            ({"min_temp_precise": 32, "max_temp_precise": 64}, True),
        ],
    )
    def test_supports_precise_temp_validation(self, fake_types, overrides, expected):
        entity, _, _ = _make_climate_entity(fake_types, support_overrides=overrides)
        assert entity._supports_precise_temp() is expected


class TestLegacyAC:
    """Tests for legacy ACs without *Precise attributes."""

    def test_step_and_temperatures(self, fake_types):
        entity, _, hass = _make_climate_entity(
            fake_types,
            status_overrides={"indoor_temp": 23, "target_temp": 26},
        )
        assert entity._supports_precise_temp() is False
        assert entity.target_temperature_step == 1.0
        assert entity.native_current_temperature == 23
        assert entity.native_target_temperature == 26
        assert entity._prev_target == 26

        # Sentinel 65535 in auto mode returns previous target
        hass.data[DOMAIN][UPDATED_DATA]["Living Room AC"] = fake_types.FakeStatus(
            {
                "power": "on",
                "mode": "auto",
                "energy_save": "disabled",
                "target_temp": 65535,
                "min_temp": 16,
                "max_temp": 32,
            }
        )
        assert entity.native_target_temperature == 26

    @pytest.mark.parametrize("precise_val", [51, 0])
    def test_non_precise_ac_ignores_temperature_setting_precise(
        self, fake_types, precise_val
    ):
        entity, _, _ = _make_climate_entity(
            fake_types,
            status_overrides={
                "TemperatureSettingPrecise": precise_val,
                "target_temp": 26,
            },
        )
        assert entity._supports_precise_temp() is False
        assert entity.native_target_temperature == 26
        assert entity._prev_target == 26
        assert entity.min_temp == 16
        assert entity.max_temp == 32

    @pytest.mark.parametrize("precise_val", [49, 0])
    def test_non_precise_ac_ignores_indoor_temperature_precise(
        self, fake_types, precise_val
    ):
        entity, _, _ = _make_climate_entity(
            fake_types,
            status_overrides={
                "IndoorTemperaturePrecise": precise_val,
                "indoor_temp": 24,
            },
        )
        assert entity._supports_precise_temp() is False
        assert entity.native_current_temperature == 24

    @pytest.mark.parametrize(
        "requested_temp,expected_value",
        [
            (25, 25),
            (25.7, 25),
            (10, 16),
            (40, 32),
        ],
    )
    def test_set_temperature_legacy(self, fake_types, requested_temp, expected_value):
        entity, api, _ = _make_climate_entity(fake_types)
        entity.set_temperature(**{ATTR_TEMPERATURE: requested_temp})
        assert api.set_status_calls == [
            {
                "status_name": "target_temp",
                "device_name": "Living Room AC",
                "status_value": expected_value,
                "status_str_value": None,
            }
        ]
