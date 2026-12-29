"""Minimal Home Assistant and LibJciHitachi stubs for offline unit tests."""
from enum import Enum, IntFlag
from pathlib import Path
from queue import Queue
import sys
import types

import pytest

_ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)


def _install_stubs():
    """Install lightweight stubs for homeassistant, voluptuous, async_timeout, and JciHitachi."""
    if "voluptuous" not in sys.modules:
        vol = types.ModuleType("voluptuous")
        vol.ALLOW_EXTRA = "ALLOW_EXTRA"
        vol.Schema = lambda schema, **kwargs: schema
        vol.Required = lambda key, **kwargs: key
        vol.Optional = lambda key, **kwargs: key
        vol.All = lambda *args: args
        sys.modules["voluptuous"] = vol

    if "async_timeout" not in sys.modules:
        async_timeout = types.ModuleType("async_timeout")
        sys.modules["async_timeout"] = async_timeout

    if "JciHitachi" not in sys.modules:
        jci = types.ModuleType("JciHitachi")
        jci.__version__ = "1.7.2-fork.1"
        jci_api = types.ModuleType("JciHitachi.api")

        class JciHitachiAWSAPI:
            pass

        jci_api.JciHitachiAWSAPI = JciHitachiAWSAPI
        jci.api = jci_api
        sys.modules["JciHitachi"] = jci
        sys.modules["JciHitachi.api"] = jci_api

    if "homeassistant" not in sys.modules:
        ha = types.ModuleType("homeassistant")
        ha_const = types.ModuleType("homeassistant.const")
        ha_const.ATTR_TEMPERATURE = "temperature"
        ha_const.CONF_DEVICES = "devices"
        ha_const.CONF_EMAIL = "email"
        ha_const.CONF_PASSWORD = "password"
        ha_const.CONCENTRATION_MICROGRAMS_PER_CUBIC_METER = "µg/m³"
        ha_const.PERCENTAGE = "%"

        class UnitOfTemperature(str, Enum):
            CELSIUS = "°C"
            FAHRENHEIT = "°F"

        class UnitOfEnergy(str, Enum):
            KILO_WATT_HOUR = "kWh"

        class UnitOfTime(str, Enum):
            HOURS = "h"

        ha_const.UnitOfTemperature = UnitOfTemperature
        ha_const.UnitOfEnergy = UnitOfEnergy
        ha_const.UnitOfTime = UnitOfTime

        ha_helpers = types.ModuleType("homeassistant.helpers")
        ha_helpers.discovery = types.SimpleNamespace(load_platform=lambda *a, **kw: None)

        ha_cv = types.ModuleType("homeassistant.helpers.config_validation")
        ha_cv.string = str
        ha_cv.positive_int = int
        ha_cv.ensure_list = list
        ha_cv.boolean = bool

        ha_uc = types.ModuleType("homeassistant.helpers.update_coordinator")

        class CoordinatorEntity:
            def __init__(self, coordinator):
                self.coordinator = coordinator

        class DataUpdateCoordinator:
            def __init__(self, *args, **kwargs):
                pass

            def async_set_updated_data(self, data):
                pass

        class UpdateFailed(Exception):
            pass

        ha_uc.CoordinatorEntity = CoordinatorEntity
        ha_uc.DataUpdateCoordinator = DataUpdateCoordinator
        ha_uc.UpdateFailed = UpdateFailed

        ha_components = types.ModuleType("homeassistant.components")

        # Climate stubs
        ha_climate = types.ModuleType("homeassistant.components.climate")

        class ClimateEntity:
            pass

        ha_climate.ClimateEntity = ClimateEntity

        ha_climate_const = types.ModuleType("homeassistant.components.climate.const")
        ha_climate_const.FAN_AUTO = "auto"
        ha_climate_const.FAN_DIFFUSE = "diffuse"
        ha_climate_const.FAN_FOCUS = "focus"
        ha_climate_const.FAN_HIGH = "high"
        ha_climate_const.FAN_LOW = "low"
        ha_climate_const.FAN_MEDIUM = "medium"
        ha_climate_const.PRESET_BOOST = "boost"
        ha_climate_const.PRESET_ECO = "eco"
        ha_climate_const.PRESET_NONE = "none"
        ha_climate_const.SWING_BOTH = "both"
        ha_climate_const.SWING_HORIZONTAL = "horizontal"
        ha_climate_const.SWING_OFF = "off"
        ha_climate_const.SWING_VERTICAL = "vertical"

        class HVACMode(str, Enum):
            OFF = "off"
            COOL = "cool"
            DRY = "dry"
            FAN_ONLY = "fan_only"
            AUTO = "auto"
            HEAT = "heat"

        class ClimateEntityFeature(IntFlag):
            TARGET_TEMPERATURE = 1
            FAN_MODE = 8
            PRESET_MODE = 16
            SWING_MODE = 32
            TURN_OFF = 128
            TURN_ON = 256

        ha_climate_const.HVACMode = HVACMode
        ha_climate_const.ClimateEntityFeature = ClimateEntityFeature

        # Sensor stubs
        ha_sensor = types.ModuleType("homeassistant.components.sensor")

        class SensorEntity:
            pass

        class SensorDeviceClass(str, Enum):
            DATE = "date"
            ENERGY = "energy"
            ENUM = "enum"
            HUMIDITY = "humidity"
            PM25 = "pm25"
            TEMPERATURE = "temperature"

        class SensorStateClass(str, Enum):
            MEASUREMENT = "measurement"
            TOTAL_INCREASING = "total_increasing"

        ha_sensor.SensorEntity = SensorEntity
        ha_sensor.SensorDeviceClass = SensorDeviceClass
        ha_sensor.SensorStateClass = SensorStateClass

        sys.modules["homeassistant"] = ha
        sys.modules["homeassistant.const"] = ha_const
        sys.modules["homeassistant.helpers"] = ha_helpers
        sys.modules["homeassistant.helpers.config_validation"] = ha_cv
        sys.modules["homeassistant.helpers.update_coordinator"] = ha_uc
        sys.modules["homeassistant.components"] = ha_components
        sys.modules["homeassistant.components.climate"] = ha_climate
        sys.modules["homeassistant.components.climate.const"] = ha_climate_const
        sys.modules["homeassistant.components.sensor"] = ha_sensor


_install_stubs()


class FakeStatus:
    """Mirrors LibJciHitachi status/support_code objects."""

    def __init__(self, data=None):
        self.status = dict(data or {})
        self._status = dict(data or {})

    def __getattr__(self, name):
        if name in self.status:
            return self.status[name]
        return "unsupported"


class FakeThing:
    """Mirrors a LibJciHitachi Thing object."""

    def __init__(
        self,
        name="Living Room AC",
        thing_type="AC",
        gateway_mac_address="AA:BB:CC:DD:EE:FF",
        support_code_data=None,
        status_code_data=None,
    ):
        self.name = name
        self.type = thing_type
        self.gateway_mac_address = gateway_mac_address
        self.brand = "HITACHI"
        self.model = "RAS-28HQP1"
        self.firmware_version = "1.0.0"
        self.available = True
        self.monthly_data = None
        self.support_code = FakeStatus(support_code_data)
        self.status_code = FakeStatus(status_code_data)


class FakeLoop:
    def __init__(self):
        self.calls = []

    def call_soon_threadsafe(self, fn, *args):
        self.calls.append((fn, args))
        return fn(*args)


class FakeCoordinator:
    def __init__(self):
        self.updated = []

    def async_set_updated_data(self, data):
        self.updated.append(data)


class FakeAPI:
    def __init__(self, things=None, statuses=None):
        self.things = dict(things or {})
        self.statuses = dict(statuses or {})
        self.set_status_calls = []

    def set_status(self, **kwargs):
        self.set_status_calls.append(kwargs)
        return True

    def get_status(self, legacy=True):
        return dict(self.statuses)


class FakeHass:
    def __init__(self, api, coordinator=None, updated_data=None):
        from custom_components.jcihitachi_tw.const import (
            API,
            COORDINATOR,
            DOMAIN,
            UPDATE_DATA,
            UPDATED_DATA,
        )

        self.loop = FakeLoop()
        self.data = {
            DOMAIN: {
                API: api,
                COORDINATOR: coordinator or FakeCoordinator(),
                UPDATE_DATA: Queue(),
                UPDATED_DATA: api.get_status(legacy=True) if updated_data is None else updated_data,
            }
        }


@pytest.fixture
def fake_types():
    return types.SimpleNamespace(
        FakeStatus=FakeStatus,
        FakeThing=FakeThing,
        FakeAPI=FakeAPI,
        FakeCoordinator=FakeCoordinator,
        FakeHass=FakeHass,
    )
