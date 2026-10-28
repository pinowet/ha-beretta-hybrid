"""Deadband for whole-degree values that flicker by one unit."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.entity import EntityDescription
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.beretta_hybrid.const import CONF_CONFIRM_TIME, DOMAIN
from custom_components.beretta_hybrid.decoding import DEVICE_PDC, Point
from custom_components.beretta_hybrid.entity import BerettaEntity


class _Hub:
    state: Any = None

    def slave_available(self, slave: int) -> bool:
        return True


class _Entity(BerettaEntity):
    def _set_value(self, value: Any) -> None:
        self.shown = value


def _make(deadband: bool, confirm: int | None = None) -> tuple[_Entity, list[int | None]]:
    reading: list[int | None] = [None]
    options = {} if confirm is None else {CONF_CONFIRM_TIME: confirm}
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: "x", CONF_PORT: 1}, options=options)
    point = Point("t", DEVICE_PDC, lambda st: reading[0], deadband=deadband)
    entity = _Entity(_Hub(), entry, EntityDescription(key="t"), point)
    entity.shown = None
    return entity, reading


def _feed(entity: _Entity, reading: list, value: int, now: float) -> None:
    reading[0] = value
    with patch("custom_components.beretta_hybrid.entity.time.monotonic", return_value=now):
        entity._handle_update()


def test_one_degree_flicker_is_suppressed() -> None:
    entity, reading = _make(deadband=True)
    _feed(entity, reading, 17, 0)
    assert entity.shown == 17
    # 17/18 flicker every 3.4 s for a minute: nothing written
    t = 0.0
    for i in range(18):
        t += 3.4
        _feed(entity, reading, 18 if i % 2 == 0 else 17, t)
    assert entity.shown == 17


def test_stable_one_degree_change_is_written_after_confirm_time() -> None:
    entity, reading = _make(deadband=True)
    _feed(entity, reading, 17, 0)
    _feed(entity, reading, 18, 10)
    _feed(entity, reading, 18, 50)
    assert entity.shown == 17
    _feed(entity, reading, 18, 71)
    assert entity.shown == 18


def test_large_change_is_written_at_once() -> None:
    entity, reading = _make(deadband=True)
    _feed(entity, reading, 17, 0)
    _feed(entity, reading, 19, 3)
    assert entity.shown == 19
    _feed(entity, reading, 15, 6)
    assert entity.shown == 15


def test_confirm_time_zero_and_plain_points() -> None:
    entity, reading = _make(deadband=True, confirm=0)
    _feed(entity, reading, 17, 0)
    _feed(entity, reading, 18, 3)
    assert entity.shown == 18

    entity, reading = _make(deadband=False)
    _feed(entity, reading, 17, 0)
    _feed(entity, reading, 18, 3)
    assert entity.shown == 18
