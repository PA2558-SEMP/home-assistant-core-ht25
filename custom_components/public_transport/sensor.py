"""Sensor platform for the Public Transport integration."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import PublicTransportDataUpdateCoordinator
from .models import Departure, summarize_departures

type PublicTransportConfigEntry = ConfigEntry[PublicTransportDataUpdateCoordinator]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PublicTransportConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors from config entry."""

    coordinator = entry.runtime_data
    entities: list[PublicTransportBaseSensor] = []

    for stop_id in coordinator.config.stop_ids:
        entities.append(NextDepartureMinutesSensor(coordinator, entry, stop_id))
        entities.append(NextDepartureTimestampSensor(coordinator, entry, stop_id))
        entities.append(DeparturesSummarySensor(coordinator, entry, stop_id))

    async_add_entities(entities)


class PublicTransportBaseSensor(CoordinatorEntity[PublicTransportDataUpdateCoordinator], SensorEntity):
    """Base class for Public Transport sensors."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PublicTransportDataUpdateCoordinator,
        entry: PublicTransportConfigEntry,
        stop_id: str,
    ) -> None:
        """Initialize the base sensor."""

        super().__init__(coordinator)
        self._stop_id = stop_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Public transport feed",
            entry_type=DeviceEntryType.SERVICE,
        )
        self._attr_name = None

    @property
    def _departures(self) -> list[Departure]:
        """Return departures for the stop."""

        data = self.coordinator.data or {}
        return list(data.get(self._stop_id, []))

    @property
    def available(self) -> bool:
        """Return if entity is available."""

        return super().available and bool(self.coordinator.last_fetch)

    def _base_attrs(self) -> dict[str, Any]:
        """Shared state attributes."""

        attrs: dict[str, Any] = {
            "stop_id": self._stop_id,
            "last_update": dt_util.as_local(self.coordinator.last_fetch).isoformat()
            if self.coordinator.last_fetch
            else None,
        }
        return attrs


class NextDepartureMinutesSensor(PublicTransportBaseSensor):
    """Sensor returning minutes until next departure."""

    _attr_translation_key = "next_departure_minutes"

    def __init__(self, coordinator: PublicTransportDataUpdateCoordinator, entry: PublicTransportConfigEntry, stop_id: str) -> None:
        """Initialize the sensor."""

        super().__init__(coordinator, entry, stop_id)
        self._attr_unique_id = f"{entry.entry_id}_{stop_id}_next_minutes"
        self._attr_translation_placeholders = {"stop_id": stop_id}

    @property
    def native_unit_of_measurement(self) -> str:
        """Return the unit of measurement."""
        return "min"

    @property
    def native_value(self) -> int | None:
        """Return the state."""

        if not (departure := self._next_departure()):
            return None
        return max(departure.eta_minutes, 0)

    def _next_departure(self) -> Departure | None:
        """Return the first departure."""

        departures = self._departures
        return departures[0] if departures else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return sensor attributes."""

        attrs = self._base_attrs()
        departure = self._next_departure()
        if departure:
            attrs.update(
                {
                    "route_id": departure.route_id,
                    "headsign": departure.headsign,
                    "scheduled_time": dt_util.as_local(departure.scheduled_time).isoformat(),
                    "arrival_time": dt_util.as_local(departure.arrival_time).isoformat(),
                    "delay_seconds": departure.delay_seconds,
                    "vehicle_id": departure.vehicle_id,
                }
            )
        return attrs


class NextDepartureTimestampSensor(PublicTransportBaseSensor):
    """Sensor returning timestamp of next departure."""

    _attr_translation_key = "next_departure_time"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: PublicTransportDataUpdateCoordinator, entry: PublicTransportConfigEntry, stop_id: str) -> None:
        """Initialize the sensor."""

        super().__init__(coordinator, entry, stop_id)
        self._attr_unique_id = f"{entry.entry_id}_{stop_id}_next_timestamp"
        self._attr_translation_placeholders = {"stop_id": stop_id}

    @property
    def native_value(self) -> datetime | None:
        """Return the timestamp."""

        departure = self._departures[0] if self._departures else None
        if not departure:
            return None
        return departure.arrival_time

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return attributes."""

        attrs = self._base_attrs()
        departure = self._departures[0] if self._departures else None
        if departure:
            attrs.update(
                {
                    "route_id": departure.route_id,
                    "headsign": departure.headsign,
                    "delay_seconds": departure.delay_seconds,
                    "vehicle_id": departure.vehicle_id,
                }
            )
        return attrs


class DeparturesSummarySensor(PublicTransportBaseSensor):
    """Sensor providing a textual summary of departures."""

    _attr_translation_key = "departures_summary"

    def __init__(self, coordinator: PublicTransportDataUpdateCoordinator, entry: PublicTransportConfigEntry, stop_id: str) -> None:
        """Initialize the sensor."""

        super().__init__(coordinator, entry, stop_id)
        self._attr_unique_id = f"{entry.entry_id}_{stop_id}_summary"
        self._attr_translation_placeholders = {"stop_id": stop_id}

    @property
    def native_value(self) -> str:
        """Return the summary state."""

        summary, _ = summarize_departures(self._departures, self.coordinator.config.max_departures)
        return summary

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return structured attribute data."""

        attrs = self._base_attrs()
        summary, structured = summarize_departures(self._departures, self.coordinator.config.max_departures)
        attrs["departures"] = structured
        attrs["summary"] = summary
        return attrs
