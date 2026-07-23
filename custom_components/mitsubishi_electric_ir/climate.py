"""Climate platform for Mitsubishi Electric IR AC remote integration."""

import logging
from typing import Any

from homeassistant.components.climate import (
    ATTR_FAN_MODE,
    ATTR_HVAC_MODE,
    ATTR_SWING_MODE,
    FAN_AUTO,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.components.text import DOMAIN as TEXT_DOMAIN, SERVICE_SET_VALUE
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_TEMPERATURE,
    CONF_ENTITY_ID,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .codec import FanValue, VaneValue, encode_ir_code

_LOGGER = logging.getLogger(__name__)

FAN_MODE_LEVEL_1 = "level_1"
FAN_MODE_LEVEL_2 = "level_2"
FAN_MODE_LEVEL_3 = "level_3"
FAN_MODE_LEVEL_4 = "level_4"

SWING_MODE_OPEN = "open"
SWING_MODE_TILT_1 = "tilt_1"
SWING_MODE_TILT_2 = "tilt_2"
SWING_MODE_TILT_3 = "tilt_3"
SWING_MODE_TILT_4 = "tilt_4"
SWING_MODE_SWING = "swing"

FAN_MODE_TO_VALUE: dict[str, FanValue] = {
    FAN_AUTO: "auto",
    FAN_MODE_LEVEL_1: 1,
    FAN_MODE_LEVEL_2: 2,
    FAN_MODE_LEVEL_3: 3,
    FAN_MODE_LEVEL_4: 4,
}

SWING_MODE_TO_VALUE: dict[str, VaneValue] = {
    SWING_MODE_OPEN: "open",
    SWING_MODE_TILT_1: 1,
    SWING_MODE_TILT_2: 2,
    SWING_MODE_TILT_3: 3,
    SWING_MODE_TILT_4: 4,
    SWING_MODE_SWING: "swing",
}

DEFAULT_TARGET_TEMPERATURE = 24
DEFAULT_FAN_MODE = FAN_AUTO
DEFAULT_SWING_MODE = SWING_MODE_TILT_1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Mitsubishi Electric IR climate entity."""
    registry = er.async_get(hass)
    wrapped_entity_id = er.async_validate_entity_id(
        registry, config_entry.options[CONF_ENTITY_ID]
    )
    async_add_entities(
        [
            MitsubishiElectricIRClimate(
                unique_id=config_entry.entry_id,
                name=config_entry.title,
                wrapped_entity_id=wrapped_entity_id,
            )
        ]
    )


class MitsubishiElectricIRClimate(ClimateEntity, RestoreEntity):
    """Climate entity that emits Mitsubishi Electric IR codes via a text entity."""

    _attr_assumed_state = True
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1
    _attr_min_temp = 16
    _attr_max_temp = 31
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.COOL]
    _attr_fan_modes = [
        FAN_AUTO,
        FAN_MODE_LEVEL_1,
        FAN_MODE_LEVEL_2,
        FAN_MODE_LEVEL_3,
        FAN_MODE_LEVEL_4,
    ]
    _attr_swing_modes = [
        SWING_MODE_OPEN,
        SWING_MODE_TILT_1,
        SWING_MODE_TILT_2,
        SWING_MODE_TILT_3,
        SWING_MODE_TILT_4,
        SWING_MODE_SWING,
    ]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_translation_key = "ac"

    def __init__(self, unique_id: str, name: str, wrapped_entity_id: str) -> None:
        """Initialize the climate entity."""
        self._wrapped_entity_id = wrapped_entity_id
        self._attr_unique_id = unique_id
        self._attr_name = name
        self._attr_hvac_mode = HVACMode.OFF
        self._attr_target_temperature = float(DEFAULT_TARGET_TEMPERATURE)
        self._attr_fan_mode = DEFAULT_FAN_MODE
        self._attr_swing_mode = DEFAULT_SWING_MODE

    async def async_added_to_hass(self) -> None:
        """Restore previously-sent state."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is None or last_state.state in (None, "unknown", "unavailable"):
            return
        try:
            self._attr_hvac_mode = HVACMode(last_state.state)
        except ValueError:
            self._attr_hvac_mode = HVACMode.OFF
        attrs = last_state.attributes
        if (temp := attrs.get(ATTR_TEMPERATURE)) is not None:
            self._attr_target_temperature = float(temp)
        if (fan := attrs.get(ATTR_FAN_MODE)) in FAN_MODE_TO_VALUE:
            self._attr_fan_mode = fan
        if (swing := attrs.get(ATTR_SWING_MODE)) in SWING_MODE_TO_VALUE:
            self._attr_swing_mode = swing

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set target temperature (and optionally HVAC mode)."""
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            self._attr_target_temperature = float(temp)
        if (mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            self._attr_hvac_mode = HVACMode(mode)
        await self._send_state()

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set fan mode."""
        self._attr_fan_mode = fan_mode
        await self._send_state()

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        """Set swing mode."""
        self._attr_swing_mode = swing_mode
        await self._send_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode."""
        self._attr_hvac_mode = hvac_mode
        await self._send_state()

    async def _send_state(self) -> None:
        """Encode the current state and forward it to the wrapped text entity."""
        code = encode_ir_code(
            temp_c=int(self._attr_target_temperature or DEFAULT_TARGET_TEMPERATURE),
            vane=SWING_MODE_TO_VALUE[self._attr_swing_mode or DEFAULT_SWING_MODE],
            fan=FAN_MODE_TO_VALUE[self._attr_fan_mode or DEFAULT_FAN_MODE],
            power=self._attr_hvac_mode != HVACMode.OFF,
        )
        try:
            await self.hass.services.async_call(
                TEXT_DOMAIN,
                SERVICE_SET_VALUE,
                {ATTR_ENTITY_ID: self._wrapped_entity_id, "value": code},
                blocking=True,
            )
        except HomeAssistantError as err:
            _LOGGER.error(
                "Failed to send IR code via %s: %s", self._wrapped_entity_id, err
            )
            raise
        self.async_write_ha_state()
