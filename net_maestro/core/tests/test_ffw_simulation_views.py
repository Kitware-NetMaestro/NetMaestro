"""Tests for saving and running FFW simulations from the UI."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest import mock

from django.urls import reverse
import pytest

from net_maestro.core.models import FFWSimulationConfig, NetworkTopology

if TYPE_CHECKING:
    from django.test import Client

pytestmark = pytest.mark.django_db


def _form_data(**overrides: object) -> dict[str, object]:
    topology = NetworkTopology.objects.get(name="fluid-flow-wan-3-switch")
    return {
        "run_identifier": "ffw run",
        "description": "",
        "topology": topology.pk,
        "traffic": "random",
        "np": 1,
        "sync": 1,
        "action": "save",
        **overrides,
    }


def test_form_offers_the_saved_topologies(client: Client) -> None:
    response = client.get(reverse("new-ffw-simulation-config"))

    assert response.status_code == 200
    assert "Fluid Flow WAN 3 Switch (3 switches, 6 terminals, 5 links)" in response.text


def test_saving_stores_the_chosen_topology(client: Client) -> None:
    client.post(reverse("new-ffw-simulation-config"), _form_data())

    config = FFWSimulationConfig.objects.get()
    assert config.topology.name == "fluid-flow-wan-3-switch"
    assert "fluid-flow-wan-3-switch" in client.get(reverse("simulation-config")).text


def test_running_a_saved_simulation_passes_its_topology(client: Client) -> None:
    client.post(reverse("new-ffw-simulation-config"), _form_data())
    config = FFWSimulationConfig.objects.get()

    with mock.patch("net_maestro.core.views.run_ffw_simulation.delay") as delay:
        client.post(reverse("run-saved-ffw-simulation", args=[config.run_id]))

    assert delay.call_args.kwargs["topology_name"] == "fluid-flow-wan-3-switch"
