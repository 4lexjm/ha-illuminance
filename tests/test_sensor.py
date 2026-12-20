"""Test sensor calculations and mappings for ha_illuminance."""

import math
from datetime import datetime, timezone

import pytest
from astral import Observer
from homeassistant.core import HomeAssistant

from custom_components.ha_illuminance.sensor import (
    MAPPING,
    OBSERVER,
    AbortUpdate,
    EntityStatus,
    IlluminanceSensor,
    IlluminanceSensorEntityDescription,
    Mode,
    _illumiance,
)


def test_modes():
    """Test supported modes."""
    assert Mode.normal.name == "normal"
    assert Mode.simple.name == "simple"
    assert Mode.irradiance.name == "irradiance"


def test_illumiance_calculation():
    """Test mathematical calculation of illuminance from solar elevation."""
    # Sun directly overhead (90 degrees elevation)
    overhead = _illumiance(90)
    assert 100000 < overhead < 150000

    # Sun at 45 degrees
    midday = _illumiance(45)
    assert 50000 < midday < overhead

    # Sun at horizon (0 degrees)
    horizon = _illumiance(0)
    assert 0 <= horizon < midday

    # At negative elevation (night), returns a valid finite number
    night = _illumiance(-10)
    assert math.isfinite(night)


def test_condition_mappings():
    """Test that default weather conditions mapping covers expected conditions."""
    all_conditions = set()
    for divisor, conditions in MAPPING:
        assert divisor in (10, 5, 2, 1)
        for cond in conditions:
            all_conditions.add(cond)

    assert "cloudy" in all_conditions
    assert "rainy" in all_conditions
    assert "sunny" in all_conditions


def test_entity_status_enum():
    """Test EntityStatus enum states."""
    assert EntityStatus.OK_CONDITION != EntityStatus.OK_CLOUD
    assert EntityStatus.NO_ATTRIBUTION != EntityStatus.NOT_SEEN


@pytest.mark.asyncio
async def test_calculate_illuminance_with_astral_observer():
    """Test normal and simple mode calculations using astral.Observer."""
    hass = HomeAssistant()
    hass.data[OBSERVER] = Observer(51.5, -0.1, 25)

    # Normal mode at summer midday UTC in London -> positive illuminance
    normal_sensor = IlluminanceSensor(
        IlluminanceSensorEntityDescription(
            key="ha_illuminance",
            name="Test Normal",
            mode=Mode.normal,
            fallback=1.0,
        )
    )
    normal_sensor.hass = hass
    midday = datetime(2026, 6, 21, 12, 0, tzinfo=timezone.utc)
    normal_value = normal_sensor._calculate_illuminance(midday)
    assert normal_value > 10000

    # Simple mode at midnight UTC in London -> raises AbortUpdate and sets 10
    simple_sensor = IlluminanceSensor(
        IlluminanceSensorEntityDescription(
            key="ha_illuminance",
            name="Test Simple",
            mode=Mode.simple,
            fallback=1.0,
        )
    )
    simple_sensor.hass = hass
    midnight = datetime(2026, 6, 21, 0, 0, tzinfo=timezone.utc)
    with pytest.raises(AbortUpdate):
        simple_sensor._calculate_illuminance(midnight)
    assert simple_sensor._attr_native_value == 10

    # Simple mode at summer midday UTC -> full 10000 lx
    assert simple_sensor._calculate_illuminance(midday) == 10000
