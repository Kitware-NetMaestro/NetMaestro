"""Tests for the ingest_topology management command."""

from __future__ import annotations

from typing import TYPE_CHECKING

import click
from django.core.management import call_command
import pytest

from net_maestro.core.models import ComponentModel

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django.fixtures import SettingsWrapper

SWITCH = (
    "      terminals: {terminals}\n      terminal_bandwidth: 10 Gbps\n      switch_buffer: 1 Gb\n"
)


@pytest.fixture
def topology_dir(tmp_path: Path, settings: SettingsWrapper) -> Path:
    settings.TOPOLOGY_DIR = tmp_path / "topologies"
    settings.TOPOLOGY_DIR.mkdir()
    return settings.TOPOLOGY_DIR


def _write(tmp_path: Path, name: str, terminals: int = 1) -> Path:
    switch = SWITCH.format(terminals=terminals)
    path = tmp_path / name
    path.write_text(
        f"topology:\n  switches:\n    A:\n{switch}      connections:\n        B: 5 Gbps\n"
        f"    B:\n{switch}",
        encoding="utf-8",
    )
    return path


@pytest.mark.django_db
def test_ingest_saves_the_topology_and_one_component_per_switch_kind(
    tmp_path: Path, topology_dir: Path
) -> None:
    call_command("ingest_topology", str(_write(tmp_path, "pair.yaml")))

    assert (topology_dir / "pair.yaml").is_file()
    assert ComponentModel.objects.count() == 1


@pytest.mark.django_db
def test_ingesting_the_same_name_twice_is_refused(tmp_path: Path, topology_dir: Path) -> None:
    path = _write(tmp_path, "pair.yaml")
    call_command("ingest_topology", str(path))

    with pytest.raises(click.ClickException, match="already exists"):
        call_command("ingest_topology", str(path))


@pytest.mark.django_db
def test_a_topology_the_model_rejects_is_refused_cleanly(
    tmp_path: Path, topology_dir: Path
) -> None:
    path = tmp_path / "lonely.yaml"
    path.write_text("topology:\n  switches:\n    A:\n" + SWITCH.format(terminals=1))

    with pytest.raises(click.ClickException, match="at least two terminals"):
        call_command("ingest_topology", str(path))
    assert not list(topology_dir.iterdir())


@pytest.mark.django_db
def test_a_file_name_that_cannot_be_a_topology_name_is_refused(
    tmp_path: Path, topology_dir: Path
) -> None:
    with pytest.raises(click.ClickException, match="may only contain"):
        call_command("ingest_topology", str(_write(tmp_path, "ffw.v2.yaml")))
