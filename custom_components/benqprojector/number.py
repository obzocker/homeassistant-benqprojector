"""Creates Number entities for the BenQ Projector Home Assistant integration."""

import asyncio
import dataclasses
import logging
import math

from benqprojector import BenQProjector
from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import BenQProjectorCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the BenQ Serial Projector number."""
    coordinator: BenQProjectorCoordinator = config_entry.runtime_data

    entity_descriptions = [
        NumberEntityDescription(key="con", translation_key="con", native_max_value=100),
        NumberEntityDescription(key="bri", translation_key="bri", native_max_value=100),
        NumberEntityDescription(
            key="color", translation_key="color", native_max_value=20
        ),
        NumberEntityDescription(
            key="sharp", translation_key="sharp", native_max_value=20
        ),
        NumberEntityDescription(
            key="micvol", translation_key="micvol", native_max_value=20
        ),
        NumberEntityDescription(
            key="keyst",
            translation_key="keyst",
            native_max_value=20,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="hkeystone",
            translation_key="hkeystone",
            native_max_value=20,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="vkeystone",
            translation_key="vkeystone",
            native_max_value=20,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="rgain",
            translation_key="rgain",
            native_max_value=200,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="ggain",
            translation_key="ggain",
            native_max_value=200,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="bgain",
            translation_key="bgain",
            native_max_value=200,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="roffset",
            translation_key="roffset",
            native_max_value=511,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="goffset",
            translation_key="goffset",
            native_max_value=511,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="boffset",
            translation_key="boffset",
            native_max_value=511,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        # NumberEntityDescription(key="gamma", translation_key="gamma", native_min_value=1.6, native_max_value=2.8, native_step=0.1, entity_category=EntityCategory.CONFIG, entity_registry_enabled_default=False,),
        NumberEntityDescription(
            key="hdrbri",
            translation_key="hdrbri",
            native_min_value=-2,
            native_max_value=2,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
    ]

    value_ranges = await coordinator.projector.get_config("value_ranges") or {}

    entities = []

    for entity_description in entity_descriptions:
        if coordinator.supports_command(entity_description.key):
            if value_range := value_ranges.get(entity_description.key):
                entity_description = dataclasses.replace(
                    entity_description,
                    native_min_value=value_range[0],
                    native_max_value=value_range[1],
                )
            entities.append(
                BenQProjectorNumber(
                    coordinator, entity_description, config_entry.entry_id
                )
            )

    async_add_entities(entities)


class BenQProjectorNumber(CoordinatorEntity, NumberEntity):
    """Base BenQ Projector Number."""

    _attr_has_entity_name = True
    _attr_available = False
    _attr_native_step = 1
    _attr_native_value = None

    def __init__(
        self,
        coordinator: BenQProjectorCoordinator,
        entity_description: NumberEntityDescription,
        config_entry_id: str,
    ) -> None:
        """Initialize the number."""
        super().__init__(coordinator, entity_description.key)

        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = f"{config_entry_id}-{entity_description.key}"

        self.entity_description = entity_description
        # Two settings at once would both step from the same value
        self._set_lock = asyncio.Lock()
        # The poll only reports values that changed, so a failed setting shows this one
        self._polled_value: float | None = None

    async def async_added_to_hass(self) -> None:
        """Called when number is added to Home Assistant."""
        await super().async_added_to_hass()

        if self.coordinator.data and (
            native_value := self.coordinator.data.get(self.entity_description.key)
        ):
            try:
                self._attr_native_value = self._polled_value = float(native_value)
                self._attr_available = True
                self.async_write_ha_state()
            except ValueError as ex:
                _LOGGER.error(
                    "ValueError for %s = %s, %s",
                    self.entity_description.key,
                    self.coordinator.data.get(self.entity_description.key),
                    ex,
                )
            except TypeError as ex:
                _LOGGER.error("TypeError for %s, %s", self.entity_description.key, ex)
        else:
            _LOGGER.debug("%s is not available", self.entity_description.key)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        if not self._attr_available:
            return self._attr_available

        return self.coordinator.last_update_success

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.entity_description.key in self.coordinator.data:
            try:
                self._attr_native_value = self._polled_value = float(
                    self.coordinator.data.get(self.entity_description.key)
                )
                self._attr_available = True
            except ValueError:
                _LOGGER.exception(
                    "ValueError for %s = %s",
                    self.entity_description.key,
                    self.coordinator.data.get(self.entity_description.key),
                )
                self._attr_available = False
            except TypeError:
                _LOGGER.exception("TypeError for %s", self.entity_description.key)
                self._attr_available = False
        elif self.coordinator.power_status in [
            BenQProjector.POWERSTATUS_POWERINGON,
            BenQProjector.POWERSTATUS_ON,
        ]:
            self._attr_available = True
        else:
            self._attr_available = False

        self.async_write_ha_state()

    async def _async_read_value(self) -> float | None:
        response = await self.coordinator.async_send_command(
            self.entity_description.key
        )
        try:
            value = float(response)
        except (TypeError, ValueError):
            return None
        return value if math.isfinite(value) else None

    async def async_set_native_value(self, value: float) -> None:
        key = self.entity_description.key
        if not math.isfinite(value):
            raise ServiceValidationError(f"{value} isn't a value for {key}")
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            self._attr_available = False
            self.async_write_ha_state()
            raise HomeAssistantError(f"The projector isn't on to set {key}")

        async with self._set_lock:
            # The value Home Assistant shows can be unknown or out of date
            current = await self._async_read_value()
            if current is None:
                raise HomeAssistantError(f"The projector doesn't report its {key}")

            steps = (value - current) / self._attr_native_step
            if steps != int(steps):
                raise ServiceValidationError(
                    f"{value:g} isn't a whole number of steps away from {current:g}"
                )
            if steps == 0:
                self._attr_native_value = current
                self.async_write_ha_state()
                return
            action = "+" if steps > 0 else "-"
            for _ in range(abs(int(steps))):
                if await self.coordinator.async_send_command(key, action) != action:
                    break

            current = await self._async_read_value()
            self._attr_native_value = self._polled_value if current is None else current
            self.async_write_ha_state()
            if current is None:
                raise HomeAssistantError(
                    f"Unable to read {key} back from the projector"
                )
            if current != value:
                raise HomeAssistantError(
                    f"The projector set {key} to {current:g} instead of {value:g}"
                )
