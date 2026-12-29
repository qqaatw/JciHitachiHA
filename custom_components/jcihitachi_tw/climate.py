"""JciHitachi integration."""
import logging

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (FAN_AUTO, FAN_DIFFUSE,
                                                    FAN_FOCUS, FAN_HIGH,
                                                    FAN_LOW, FAN_MEDIUM,
                                                    HVACMode,
                                                    PRESET_BOOST, PRESET_ECO,
                                                    PRESET_NONE,
                                                    ClimateEntityFeature,
                                                    SWING_BOTH,
                                                    SWING_HORIZONTAL,
                                                    SWING_OFF, SWING_VERTICAL)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature

from . import API, COORDINATOR, DOMAIN, UPDATED_DATA, JciHitachiEntity

_LOGGER = logging.getLogger(__name__)


def _is_int(value):
    """Return True if value is an int and not a bool."""
    return isinstance(value, int) and not isinstance(value, bool)

FAN_SILENT = "silent"
FAN_RAPID = "rapid"
FAN_EXPRESS = "express"
PRESET_MOLD_PREVENTION = "Mold Prev"
PRESET_ECO_MOLD_PREVENTION = "Eco & Mold Prev"

SWING_HORIZONTAL_LEFTMOST = "Horizontal Leftmost"
SWING_HORIZONTAL_MIDDLE_LEFT = "Horizontal Middle Left"
SWING_HORIZONTAL_MIDDLE_RIGHT = "Horizontal Middle Right"
SWING_HORIZONTAL_RIGHTMOST = "Horizontal Rightmost"
SWING_HORIZONTAL_LEFTMOST_VERTICAL_SWING = "Horizontal Leftmost + Vertical Swing"
SWING_HORIZONTAL_MIDDLE_LEFT_VERTICAL_SWING = "Horizontal Middle Left + Vertical Swing"
SWING_HORIZONTAL_MIDDLE_RIGHT_VERTICAL_SWING = "Horizontal Middle Right + Vertical Swing"
SWING_HORIZONTAL_RIGHTMOST_VERTICAL_SWING = "Horizontal Rightmost + Vertical Swing"

SUPPORT_FAN = [
    FAN_AUTO,
    FAN_SILENT,    
    FAN_LOW,
    FAN_MEDIUM,
    FAN_HIGH,
    FAN_RAPID,
    FAN_EXPRESS
]
SUPPORT_SWING = [
    SWING_OFF,
    SWING_VERTICAL,
    SWING_HORIZONTAL,
    SWING_BOTH,
    SWING_HORIZONTAL_LEFTMOST,
    SWING_HORIZONTAL_MIDDLE_LEFT,
    SWING_HORIZONTAL_MIDDLE_RIGHT,
    SWING_HORIZONTAL_RIGHTMOST,
    SWING_HORIZONTAL_LEFTMOST_VERTICAL_SWING,
    SWING_HORIZONTAL_MIDDLE_LEFT_VERTICAL_SWING,
    SWING_HORIZONTAL_MIDDLE_RIGHT_VERTICAL_SWING,
    SWING_HORIZONTAL_RIGHTMOST_VERTICAL_SWING,
]

SUPPORT_HVAC = [
    HVACMode.OFF,
    HVACMode.COOL,
    HVACMode.DRY,
    HVACMode.FAN_ONLY,
    HVACMode.AUTO,
    HVACMode.HEAT,
]


async def _async_setup(hass, async_add):
    api = hass.data[DOMAIN][API]
    coordinator = hass.data[DOMAIN][COORDINATOR]

    for thing in api.things.values():
        if thing.type == "AC":
            async_add(
                [JciHitachiClimateEntity(thing, coordinator)],
                update_before_add=True
            )

async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Set up the climate platform."""
    await _async_setup(hass, async_add_entities)

async def async_setup_entry(hass, config_entry, async_add_devices):
    """Set up the climate platform from a config entry."""
    await _async_setup(hass, async_add_devices)


class JciHitachiClimateEntity(JciHitachiEntity, ClimateEntity):
    def __init__(self, thing, coordinator):
        super().__init__(thing, coordinator)
        self._supported_features = self.calculate_supported_features()
        self._supported_fan_modes = [fan_mode for i, fan_mode in enumerate(SUPPORT_FAN) if 2 ** i & self._thing.support_code.FanSpeed != 0]
        self._supported_hvac = [SUPPORT_HVAC[0]] + [hvac for i, hvac in enumerate(SUPPORT_HVAC[1:]) if 2 ** i & self._thing.support_code.Mode != 0]
        self._supported_presets = self.calculate_supported_presets()
        precise_bounds = self._get_precise_temp_bounds()
        if precise_bounds is not None:
            self._prev_target = precise_bounds[0] / 2.0
        else:
            self._prev_target = self._thing.support_code.min_temp

    def _get_precise_temp_bounds(self):
        """Return (min_temp_precise, max_temp_precise) if supported, else None."""
        support_code = getattr(self._thing, "support_code", None)
        support_status = getattr(support_code, "status", None)
        if not isinstance(support_status, dict):
            return None
        min_precise = support_status.get("min_temp_precise")
        max_precise = support_status.get("max_temp_precise")
        if (
            _is_int(min_precise)
            and _is_int(max_precise)
            and min_precise <= max_precise
        ):
            return (min_precise, max_precise)
        return None

    def _supports_precise_temp(self):
        """Return True if the AC supports 0.5°C precise temperature control."""
        return self._get_precise_temp_bounds() is not None

    @property
    def supported_features(self):
        """Return the list of supported features."""
        return self._supported_features

    @property
    def native_temperature_unit(self):
        """Return the unit of measurement."""
        return UnitOfTemperature.CELSIUS

    @property
    def native_current_temperature(self):
        """Return the current temperature."""
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        if status:
            if self._supports_precise_temp():
                precise = getattr(status, "IndoorTemperaturePrecise", None)
                if _is_int(precise) and precise != 65535:
                    return precise / 2.0
            return status.indoor_temp
        return None

    @property
    def native_target_temperature(self):
        """Return the target temperature."""
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        if status:
            if self._supports_precise_temp():
                precise = getattr(status, "TemperatureSettingPrecise", None)
                if _is_int(precise):
                    if precise == 65535:
                        if status.mode in ["fan", "auto"]:
                            _LOGGER.debug(
                                f"no target temp defined in {status.mode} mode, returning previous target: {self._prev_target}"
                            )
                        elif status.energy_save == "enabled":
                            _LOGGER.debug(
                                f"no target temp defined in eco mode, returning previous target: {self._prev_target}"
                            )
                        return self._prev_target
                    if precise > 0:
                        self._prev_target = precise / 2.0
                        return self._prev_target
            if status.target_temp == 65535:
                if status.mode in ["fan", "auto"]:
                    _LOGGER.debug(f"no target temp defined in {status.mode} mode, returning previous target: {self._prev_target}")
                    return self._prev_target
                if status.energy_save == "enabled":
                    _LOGGER.debug(f"no target temp defined in eco mode, returning previous target: {self._prev_target}")
                    return self._prev_target
            else:
                self._prev_target = status.target_temp

            return status.target_temp
        return None

    @property
    def target_temperature_step(self):
        """Return the target temperature step."""
        return 0.5 if self._supports_precise_temp() else 1.0

    @property
    def max_temp(self):
        """Return the maximum temperature."""
        precise_bounds = self._get_precise_temp_bounds()
        if precise_bounds is not None:
            return precise_bounds[1] / 2.0
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        return status.max_temp
    
    @property
    def min_temp(self):
        """Return the minimum temperature."""
        precise_bounds = self._get_precise_temp_bounds()
        if precise_bounds is not None:
            return precise_bounds[0] / 2.0
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        return status.min_temp

    @property
    def hvac_mode(self):
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        if status:
            if status.power == "off":
                return HVACMode.OFF
            elif status.mode == "cool":
                return HVACMode.COOL
            elif status.mode == "dry":
                return HVACMode.DRY
            elif status.mode == "fan":
                return HVACMode.FAN_ONLY
            elif status.mode == "auto":
                return HVACMode.AUTO
            elif status.mode == "heat":
                return HVACMode.HEAT

        _LOGGER.error("Missing hvac_mode")
        return None

    @property
    def hvac_modes(self):
        return self._supported_hvac
    
    @property
    def preset_mode(self):
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        if status:
            if status.energy_save == "enabled" and status.mold_prev == "enabled":
                return PRESET_ECO_MOLD_PREVENTION
            elif status.energy_save == "enabled":
                return PRESET_ECO
            elif status.mold_prev == "enabled":
                return PRESET_MOLD_PREVENTION
            elif status.fast_op == "enabled":
                return PRESET_BOOST
            else:
                return PRESET_NONE
        _LOGGER.error("Missing preset_mode")
        return None

    @property
    def preset_modes(self):
        return self._supported_presets

    @property
    def fan_mode(self):
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        if status:
            if status.air_speed == "auto":
                return FAN_AUTO
            elif status.air_speed == "silent":
                return FAN_SILENT
            elif status.air_speed == "low":
                return FAN_LOW
            elif status.air_speed == "moderate":
                return FAN_MEDIUM
            elif status.air_speed == "high":
                return FAN_HIGH
            elif status.air_speed == "rapid":
                return FAN_RAPID
            elif status.air_speed == "express":
                return FAN_EXPRESS
        _LOGGER.error("Missing fan_mode.")
        return None
    
    @property
    def fan_modes(self):
        return self._supported_fan_modes
    
    @property
    def swing_mode(self):
        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        if status:
            if status.vertical_wind_swingable == "enabled":
                if status.horizontal_wind_direction == "auto":
                    return SWING_BOTH
                elif status.horizontal_wind_direction == "leftmost":
                    return SWING_HORIZONTAL_LEFTMOST_VERTICAL_SWING
                elif status.horizontal_wind_direction == "middleleft":
                    return SWING_HORIZONTAL_MIDDLE_LEFT_VERTICAL_SWING
                elif status.horizontal_wind_direction == "middleright":
                    return SWING_HORIZONTAL_MIDDLE_RIGHT_VERTICAL_SWING
                elif status.horizontal_wind_direction == "rightmost":
                    return SWING_HORIZONTAL_RIGHTMOST_VERTICAL_SWING
                return SWING_VERTICAL
            else:
                if status.horizontal_wind_direction == "auto":
                    return SWING_HORIZONTAL
                elif status.horizontal_wind_direction == "leftmost":
                    return SWING_HORIZONTAL_LEFTMOST
                elif status.horizontal_wind_direction == "middleleft":
                    return SWING_HORIZONTAL_MIDDLE_LEFT
                elif status.horizontal_wind_direction == "middleright":
                    return SWING_HORIZONTAL_MIDDLE_RIGHT
                elif status.horizontal_wind_direction == "rightmost":
                    return SWING_HORIZONTAL_RIGHTMOST
                return SWING_OFF
        _LOGGER.error("Missing swing_mode.")
        return None

    @property
    def swing_modes(self):
        return SUPPORT_SWING

    @property
    def unique_id(self):
        return f"{self._thing.gateway_mac_address}_climate"

    def calculate_supported_features(self):
        support_flags = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF | ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.FAN_MODE | ClimateEntityFeature.PRESET_MODE
        if self._thing.support_code.HorizontalWindDirectionSetting != "unsupported" and \
                self._thing.support_code.VerticalWindDirectionSwitch != "unsupported":
            support_flags |= ClimateEntityFeature.SWING_MODE
        return support_flags
    
    def calculate_supported_presets(self):
        supported_presets = [PRESET_NONE]
        if self._thing.support_code.PowerSaving != "unsupported" and \
            self._thing.support_code.PowerSaving & 3 == 3:
            supported_presets.append(PRESET_ECO)
        if self._thing.support_code.MildewProof != "unsupported" and \
            self._thing.support_code.MildewProof & 3 == 3:
            supported_presets.append(PRESET_MOLD_PREVENTION)
        if len(supported_presets) == 3:
            supported_presets.append(PRESET_ECO_MOLD_PREVENTION)
        if self._thing.support_code.QuickMode != "unsupported" and \
            self._thing.support_code.QuickMode & 3 == 3:
            supported_presets.append(PRESET_BOOST)
        return supported_presets

    def turn_on(self):
        """Turn the device on."""
        _LOGGER.debug(f"Turn {self.name} on")
        self.put_queue(status_name="power", status_str_value="on")
        self.update()
        
    def set_hvac_mode(self, hvac_mode):
        """Set new target hvac mode."""

        _LOGGER.debug(f"Set {self.name} hvac_mode to {hvac_mode}")

        status = self.hass.data[DOMAIN][UPDATED_DATA][self._thing.name]
        if status.power == "off" and hvac_mode != HVACMode.OFF:
            self.put_queue(status_name="power", status_str_value="on")

        if hvac_mode == HVACMode.OFF:
            self.put_queue(status_name="power", status_str_value="off")
        elif hvac_mode == HVACMode.COOL:
            self.put_queue(status_name="mode", status_str_value="cool")
        elif hvac_mode == HVACMode.DRY:
            self.put_queue(status_name="mode", status_str_value="dry")
        elif hvac_mode == HVACMode.FAN_ONLY:
            self.put_queue(status_name="mode", status_str_value="fan")
        elif hvac_mode == HVACMode.AUTO:
            self.put_queue(status_name="mode", status_str_value="auto")
        elif hvac_mode == HVACMode.HEAT:
            self.put_queue(status_name="mode", status_str_value="heat")
        else:
            _LOGGER.error("Invalid hvac_mode.")
        self.update()

    def set_preset_mode(self, preset_mode):
        """Set new target preset mode."""

        _LOGGER.debug(f"Set {self.name} preset_mode to {preset_mode}")
        
        if preset_mode == PRESET_ECO_MOLD_PREVENTION:
            self.put_queue(status_name="energy_save", status_str_value="enabled")
            self.put_queue(status_name="mold_prev", status_str_value="enabled")
            self.put_queue(status_name="fast_op", status_str_value="disabled")
        elif preset_mode == PRESET_ECO:
            self.put_queue(status_name="energy_save", status_str_value="enabled")
            self.put_queue(status_name="mold_prev", status_str_value="disabled")
            self.put_queue(status_name="fast_op", status_str_value="disabled")
        elif preset_mode == PRESET_MOLD_PREVENTION:
            self.put_queue(status_name="energy_save", status_str_value="disabled")
            self.put_queue(status_name="mold_prev", status_str_value="enabled")
            self.put_queue(status_name="fast_op", status_str_value="disabled")
        elif preset_mode == PRESET_BOOST:
            self.put_queue(status_name="energy_save", status_str_value="disabled")
            self.put_queue(status_name="mold_prev", status_str_value="disabled")
            self.put_queue(status_name="fast_op", status_str_value="enabled")
        elif preset_mode == PRESET_NONE:
            self.put_queue(status_name="energy_save", status_str_value="disabled")
            self.put_queue(status_name="mold_prev", status_str_value="disabled")
            self.put_queue(status_name="fast_op", status_str_value="disabled")
        else:
            _LOGGER.error("Invalid preset_mode.")
        self.update()

    def set_fan_mode(self, fan_mode):
        """Set new target fan mode."""

        _LOGGER.debug(f"Set {self.name} fan_mode to {fan_mode}")

        if fan_mode == FAN_AUTO:
            self.put_queue(status_name="air_speed", status_str_value="auto")
        elif fan_mode == FAN_SILENT:
            self.put_queue(status_name="air_speed", status_str_value="silent")
        elif fan_mode == FAN_LOW:
            self.put_queue(status_name="air_speed", status_str_value="low")
        elif fan_mode == FAN_MEDIUM:
            self.put_queue(status_name="air_speed", status_str_value="moderate")
        elif fan_mode == FAN_HIGH:
            self.put_queue(status_name="air_speed", status_str_value="high")
        elif fan_mode == FAN_RAPID:
            self.put_queue(status_name="air_speed", status_str_value="rapid")
        elif fan_mode == FAN_EXPRESS:
            self.put_queue(status_name="air_speed", status_str_value="express")
        else:
            _LOGGER.error("Invalid fan_mode.")
        self.update()

    def set_swing_mode(self, swing_mode):
        """Set new swing mode."""

        _LOGGER.debug(f"Set {self.name} swing_mode to {swing_mode}")

        if swing_mode == SWING_OFF:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="disabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="central")
        elif swing_mode == SWING_VERTICAL:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="enabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="central")
        elif swing_mode == SWING_HORIZONTAL:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="disabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="auto")
        elif swing_mode == SWING_BOTH:
            self.put_queue(status_name="vertical_wind_swingable",  status_str_value="enabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="auto")
        elif swing_mode == SWING_HORIZONTAL_LEFTMOST:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="disabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="leftmost")
        elif swing_mode == SWING_HORIZONTAL_MIDDLE_LEFT:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="disabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="middleleft")
        elif swing_mode == SWING_HORIZONTAL_MIDDLE_RIGHT:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="disabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="middleright")
        elif swing_mode == SWING_HORIZONTAL_RIGHTMOST:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="disabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="rightmost")
        elif swing_mode == SWING_HORIZONTAL_LEFTMOST_VERTICAL_SWING:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="enabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="leftmost")
        elif swing_mode == SWING_HORIZONTAL_MIDDLE_LEFT_VERTICAL_SWING:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="enabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="middleleft")
        elif swing_mode == SWING_HORIZONTAL_MIDDLE_RIGHT_VERTICAL_SWING:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="enabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="middleright")
        elif swing_mode == SWING_HORIZONTAL_RIGHTMOST_VERTICAL_SWING:
            self.put_queue(status_name="vertical_wind_swingable", status_str_value="enabled")
            self.put_queue(status_name="horizontal_wind_direction", status_str_value="rightmost")
        else:
            _LOGGER.error("Invalid swing_mode.")
        self.update()

    def set_temperature(self, **kwargs):
        """Set new target temperature."""
        target_temp = kwargs.get(ATTR_TEMPERATURE)
        if target_temp is None:
            _LOGGER.error("Missing target temperature %s", kwargs)
            return

        # Limit the target temperature into acceptable range.
        target_temp = min(self.max_temp, target_temp)
        target_temp = max(self.min_temp, target_temp)

        precise_bounds = self._get_precise_temp_bounds()
        if precise_bounds is not None:
            min_precise, max_precise = precise_bounds
            precise_val = int(round(target_temp * 2))
            precise_val = min(max_precise, max(min_precise, precise_val))
            _LOGGER.debug(
                f"Set {self.name} precise temperature to {precise_val / 2.0} ({precise_val})"
            )
            self.put_queue(
                status_name="TemperatureSettingPrecise",
                status_value=precise_val,
            )
        else:
            target_temp = int(target_temp)
            _LOGGER.debug(f"Set {self.name} temperature to {target_temp}")
            self.put_queue(status_name="target_temp", status_value=target_temp)
        self.update()
