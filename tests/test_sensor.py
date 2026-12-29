"""Unit tests for AC IndoorHumidity sensor in sensor.py."""
import asyncio
import pytest

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE

from custom_components.jcihitachi_tw import sensor
from custom_components.jcihitachi_tw.const import DOMAIN, UPDATED_DATA


def _setup_sensors(fake_types, thing, initial_status_data):
    status = fake_types.FakeStatus(initial_status_data)
    api = fake_types.FakeAPI(
        things={thing.name: thing},
        statuses={thing.name: status},
    )
    coordinator = fake_types.FakeCoordinator()
    hass = fake_types.FakeHass(api=api, coordinator=coordinator)

    added = []

    def async_add(entities, update_before_add=False):
        for ent in entities:
            ent.hass = hass
        added.extend(entities)

    asyncio.run(sensor._async_setup(hass, async_add))
    return added, hass


def test_ac_with_indoor_humidity_creates_sensor(fake_types):
    thing = fake_types.FakeThing(
        name="Living Room AC",
        thing_type="AC",
        gateway_mac_address="AA:BB:CC:DD:EE:01",
        status_code_data={"IndoorHumidity": 47},
    )
    entities, hass = _setup_sensors(
        fake_types, thing, {"IndoorHumidity": 47, "power_kwh": 1.2}
    )

    humidity_entities = [
        e for e in entities if e.device_class == SensorDeviceClass.HUMIDITY
    ]
    assert len(humidity_entities) == 1
    assert len(entities) == 4

    ent = humidity_entities[0]
    assert ent.name == "Living Room AC Indoor Humidity"
    assert ent.native_value == 47
    assert ent.device_class == SensorDeviceClass.HUMIDITY
    assert ent.native_unit_of_measurement == PERCENTAGE
    assert ent.state_class == SensorStateClass.MEASUREMENT
    assert ent.unique_id == "AA:BB:CC:DD:EE:01_indoor_humidity_sensor"

    # Zero and 100 are valid int humidity values
    for valid in (0, 100):
        hass.data[DOMAIN][UPDATED_DATA][thing.name] = fake_types.FakeStatus(
            {"IndoorHumidity": valid}
        )
        assert ent.native_value == valid

    # Unsupported / bool / None / out-of-range / sentinel values return None
    for invalid in ("unsupported", True, False, None, -1, 101, 65535):
        hass.data[DOMAIN][UPDATED_DATA][thing.name] = fake_types.FakeStatus(
            {"IndoorHumidity": invalid}
        )
        assert ent.native_value is None

    # Missing status returns None
    hass.data[DOMAIN][UPDATED_DATA].pop(thing.name)
    assert ent.native_value is None


def test_ac_with_indoor_humidity_in_initial_status_only(fake_types):
    thing = fake_types.FakeThing(
        name="Bedroom AC",
        thing_type="AC",
        gateway_mac_address="AA:BB:CC:DD:EE:02",
        status_code_data={},
    )
    entities, _ = _setup_sensors(fake_types, thing, {"IndoorHumidity": 55})

    humidity_entities = [
        e for e in entities if e.device_class == SensorDeviceClass.HUMIDITY
    ]
    assert len(humidity_entities) == 1
    assert humidity_entities[0].native_value == 55


def test_legacy_ac_without_indoor_humidity_does_not_create_sensor(fake_types):
    thing = fake_types.FakeThing(
        name="Legacy AC",
        thing_type="AC",
        gateway_mac_address="AA:BB:CC:DD:EE:03",
        status_code_data={"indoor_temp": 25},
    )
    entities, _ = _setup_sensors(fake_types, thing, {"indoor_temp": 25})

    humidity_entities = [
        e for e in entities if e.device_class == SensorDeviceClass.HUMIDITY
    ]
    assert humidity_entities == []
    assert len(entities) == 3


@pytest.mark.parametrize("invalid_status_code_val", [None, "unsupported", 65535, -1, 101])
def test_ac_falls_through_to_updated_data_when_status_code_humidity_invalid(
    fake_types, invalid_status_code_val
):
    thing = fake_types.FakeThing(
        name="Study AC",
        thing_type="AC",
        gateway_mac_address="AA:BB:CC:DD:EE:06",
        status_code_data={"IndoorHumidity": invalid_status_code_val},
    )
    entities, _ = _setup_sensors(fake_types, thing, {"IndoorHumidity": 52})

    humidity_entities = [
        e for e in entities if e.device_class == SensorDeviceClass.HUMIDITY
    ]
    assert len(humidity_entities) == 1
    assert humidity_entities[0].native_value == 52


@pytest.mark.parametrize("invalid_val", [True, False, "unsupported", None, -1, 101, 65535])
def test_ac_with_invalid_or_out_of_range_indoor_humidity_does_not_create_sensor(
    fake_types, invalid_val
):
    thing = fake_types.FakeThing(
        name="Weird AC",
        thing_type="AC",
        gateway_mac_address="AA:BB:CC:DD:EE:04",
        status_code_data={"IndoorHumidity": invalid_val},
    )
    entities, _ = _setup_sensors(
        fake_types, thing, {"IndoorHumidity": invalid_val}
    )

    humidity_entities = [
        e for e in entities if e.device_class == SensorDeviceClass.HUMIDITY
    ]
    assert humidity_entities == []
    assert len(entities) == 3


def test_dh_indoor_humidity_sensor_unchanged(fake_types):
    thing = fake_types.FakeThing(
        name="Dehumidifier",
        thing_type="DH",
        gateway_mac_address="AA:BB:CC:DD:EE:05",
    )
    entities, _ = _setup_sensors(fake_types, thing, {"indoor_humidity": 60})

    humidity_entities = [
        e for e in entities if e.device_class == SensorDeviceClass.HUMIDITY
    ]
    assert len(humidity_entities) == 1
    assert humidity_entities[0].native_value == 60
    assert humidity_entities[0].unique_id == "AA:BB:CC:DD:EE:05_indoor_humidity_sensor"
