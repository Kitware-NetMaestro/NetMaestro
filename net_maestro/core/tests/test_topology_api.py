"""Tests for reading, listing, and saving topologies through the API."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.urls import reverse
import pytest

if TYPE_CHECKING:
    from rest_framework.test import APIClient

from net_maestro.core import topology
from net_maestro.core.models import NetworkTopology
from net_maestro.core.tests.factories import UserFactory

# Saving needs an authenticated user, which needs the database.
pytestmark = pytest.mark.django_db

URL = "/api/v1/topologies"

PAYLOAD: dict[str, Any] = {
    "name": "two-switch",
    "switches": [
        {
            "name": "A",
            "terminals": 2,
            "terminal_bandwidth_gbps": 100,
            "switch_buffer_gb": 64,
            "connections": [{"target": "B", "bandwidth_gbps": 18.3324}],
        },
        {
            "name": "B",
            "terminals": 1,
            "terminal_bandwidth_gbps": 100,
            "switch_buffer_gb": 64,
            "connections": [],
        },
    ],
}


@pytest.fixture
def no_topologies() -> None:
    """Start without the presets the migrations load."""
    NetworkTopology.objects.all().delete()


@pytest.fixture
def api_client(api_client: APIClient) -> APIClient:
    api_client.force_authenticate(user=UserFactory.create())
    return api_client


def test_save_stores_the_topology(api_client: APIClient, no_topologies: None) -> None:
    resp = api_client.post(URL, PAYLOAD, format="json")

    assert resp.status_code == 201
    record = NetworkTopology.objects.get(name="two-switch")
    assert record.switches == [
        {"name": "A", "terminals": 2, "terminal_bandwidth_gbps": 100, "switch_buffer_gb": 64},
        {"name": "B", "terminals": 1, "terminal_bandwidth_gbps": 100, "switch_buffer_gb": 64},
    ]
    assert record.links == [{"source": "A", "target": "B", "bandwidth_gbps": 18.3324}]
    assert resp.data["created_at"] == record.created_at.isoformat()
    assert resp.data["updated_at"] == record.updated_at.isoformat()


def test_saved_topology_is_immediately_listed(api_client: APIClient, no_topologies: None) -> None:
    resp = api_client.post(URL, PAYLOAD, format="json")

    assert resp.data["url"] == "/api/v1/topologies/two-switch"
    assert resp.data["summary"] == "2 switches, 3 terminals, 1 links"
    assert [t.name for t in topology.list_topologies()] == ["two-switch"]

    reloaded = api_client.get(resp.data["url"])
    assert reloaded.status_code == 200
    assert reloaded.data["switches"][0]["terminal_bandwidth_gbps"] == 100
    assert reloaded.data["switches"][0]["switch_buffer_gb"] == 64
    assert reloaded.data["links"][0]["bandwidth_gbps"] == 18.3324
    assert reloaded.data["links"][0]["bandwidth_label"] == "18.3 Gbps"


def test_simulation_inputs_number_terminals_in_switch_order(
    api_client: APIClient, no_topologies: None
) -> None:
    uneven = [
        {**PAYLOAD["switches"][0], "terminals": 1},
        {**PAYLOAD["switches"][1], "terminals": 3},
    ]
    api_client.post(URL, {**PAYLOAD, "switches": uneven}, format="json")

    resp = api_client.get(f"{URL}/two-switch/simulation-inputs")

    assert resp.status_code == 200
    assert resp.data["topology_yaml_file"] == "two-switch.yaml"
    assert resp.data["lps"] == {
        "fluid-flow-wan-switch-lp": 2,
        "fluid-flow-wan-terminal-lp": 4,
    }
    assert [
        (s["name"], s["first_terminal_id"], s["terminal_count"]) for s in resp.data["switches"]
    ] == [
        ("A", 0, 1),
        ("B", 1, 3),
    ]


def test_simulation_inputs_for_an_unknown_topology(
    api_client: APIClient, no_topologies: None
) -> None:
    assert api_client.get(f"{URL}/nope/simulation-inputs").status_code == 404


def test_presets_are_loaded_by_the_migrations(api_client: APIClient) -> None:
    resp = api_client.get("/api/v1/topologies/fluid-flow-wan-3-switch")

    assert resp.status_code == 200
    assert resp.data["switches"][0]["terminal_bandwidth_gbps"] == 100
    assert resp.data["switches"][0]["switch_buffer_gb"] == 64
    assert resp.data["links"][0]["bandwidth_gbps"] == 30
    assert {t.name for t in topology.list_topologies()} == {
        "fluid-flow-wan-3-switch",
        "fluid-flow-wan-8-switch",
        "fluid-flow-wan-16-switch",
    }


def test_topologies_are_listed_by_switch_count_then_name(
    api_client: APIClient, no_topologies: None
) -> None:
    three_switches = [*PAYLOAD["switches"], {**PAYLOAD["switches"][1], "name": "C"}]
    api_client.post(URL, {**PAYLOAD, "name": "zulu"}, format="json")
    api_client.post(URL, {**PAYLOAD, "name": "alpha"}, format="json")
    api_client.post(URL, {**PAYLOAD, "name": "trio", "switches": three_switches}, format="json")

    assert [t.name for t in topology.list_topologies()] == ["alpha", "zulu", "trio"]


def test_anonymous_requests_cannot_save(api_client: APIClient, no_topologies: None) -> None:
    """Saving changes what every simulation can run, so it needs a user."""
    api_client.force_authenticate(user=None)

    resp = api_client.post(URL, PAYLOAD, format="json")

    assert resp.status_code == 401
    assert not NetworkTopology.objects.exists()


def test_duplicate_name_is_rejected(api_client: APIClient, no_topologies: None) -> None:
    api_client.post(URL, PAYLOAD, format="json")

    resp = api_client.post(URL, {**PAYLOAD, "switches": [_switch()]}, format="json")

    assert resp.status_code == 409
    assert len(NetworkTopology.objects.get(name="two-switch").switches) == 2


def _switch(**overrides: Any) -> dict[str, Any]:
    """Return the payload's first switch with fields replaced."""
    return {**PAYLOAD["switches"][0], "connections": [], **overrides}


@pytest.mark.parametrize(
    ("invalid", "message"),
    [
        ({"switches": [_switch(terminal_bandwidth_gbps="100 Mbps")]}, "expected a value in Gbps"),
        ({"switches": [_switch(switch_buffer_gb="8 GB")]}, "expected a value in Gb"),
        ({"switches": [_switch(terminal_bandwidth_gbps="quick")]}, "is not a number"),
        ({"switches": [_switch(switch_buffer_gb=-1)]}, "must be zero or more"),
        (
            {"switches": [_switch(connections=[{"target": "A", "bandwidth_gbps": "10 Tbps"}])]},
            "expected a value in Gbps",
        ),
    ],
)
def test_non_gigabit_values_are_rejected(
    api_client: APIClient,
    no_topologies: None,
    invalid: dict[str, Any],
    message: str,
) -> None:
    resp = api_client.post(URL, {**PAYLOAD, **invalid}, format="json")

    assert resp.status_code == 400
    assert message in str(resp.data[0])
    assert not NetworkTopology.objects.exists()


@pytest.mark.parametrize(
    ("invalid", "message"),
    [
        ({"name": "../outside"}, "Name may only contain"),
        ({"switches": []}, "at least one switch"),
        ({"switches": [_switch(name="   ")]}, "Every switch needs a name"),
        ({"switches": [_switch(connections=[{"bandwidth_gbps": 10}])]}, "needs a target"),
        ({"switches": [PAYLOAD["switches"][0]]}, "undefined switches: B"),
        (
            {"switches": [PAYLOAD["switches"][0], PAYLOAD["switches"][0]]},
            "Switch names must be unique",
        ),
    ],
)
def test_invalid_topology_is_rejected(
    api_client: APIClient,
    no_topologies: None,
    invalid: dict[str, Any],
    message: str,
) -> None:
    resp = api_client.post(URL, {**PAYLOAD, **invalid}, format="json")

    assert resp.status_code == 400
    assert message in str(resp.data[0])
    assert not NetworkTopology.objects.exists()


SWITCH_B = PAYLOAD["switches"][1]


@pytest.mark.parametrize(
    ("invalid", "message"),
    [
        ({"switches": [_switch(terminals=1)]}, "at least two terminals"),
        ({"switches": [_switch(name="A:1")]}, "cannot contain a colon"),
        (
            {
                "switches": [
                    _switch(
                        connections=[
                            {"target": "B", "bandwidth_gbps": 1},
                            {"target": "B", "bandwidth_gbps": 2},
                        ]
                    ),
                    SWITCH_B,
                ]
            },
            "more than one connection to B",
        ),
        (
            {
                "switches": [
                    _switch(terminals=128, connections=[{"target": "B", "bandwidth_gbps": 1}]),
                    SWITCH_B,
                ]
            },
            "outgoing connections is more than 128",
        ),
        (
            {"switches": [PAYLOAD["switches"][0], {**SWITCH_B, "terminals": 128}]},
            "incoming connections is more than 128",
        ),
        (
            {"switches": [_switch(), {**SWITCH_B, "terminals": 0}]},
            "needs at least one terminal or incoming connection",
        ),
    ],
)
def test_topologies_the_model_rejects_are_not_saved(
    api_client: APIClient,
    no_topologies: None,
    invalid: dict[str, Any],
    message: str,
) -> None:
    resp = api_client.post(URL, {**PAYLOAD, **invalid}, format="json")

    assert resp.status_code == 400
    assert message in str(resp.data[0])
    assert not NetworkTopology.objects.exists()


@pytest.mark.parametrize(
    "tolerated",
    [
        pytest.param({"switches": [_switch()]}, id="single switch"),
        pytest.param(
            {"switches": [_switch(terminal_bandwidth_gbps=0, switch_buffer_gb=0)]},
            id="zero rates",
        ),
        pytest.param(
            {"switches": [_switch(connections=[{"target": "A", "bandwidth_gbps": 1}])]},
            id="self loop",
        ),
        pytest.param(
            {"switches": [PAYLOAD["switches"][0], {**SWITCH_B, "terminals": 0}]},
            id="transit switch fed by a connection",
        ),
    ],
)
def test_topologies_the_model_accepts_are_saved(
    api_client: APIClient, no_topologies: None, tolerated: dict[str, Any]
) -> None:
    """Only the model's own rules are enforced; these all load and run."""
    resp = api_client.post(URL, {**PAYLOAD, **tolerated}, format="json")

    assert resp.status_code == 201


def test_update_replaces_the_topology_in_place(api_client: APIClient, no_topologies: None) -> None:
    created = api_client.post(URL, PAYLOAD, format="json").data
    record = NetworkTopology.objects.get(name="two-switch")
    switches = [PAYLOAD["switches"][0], {**SWITCH_B, "terminals": 5}]

    resp = api_client.put(created["url"], {**PAYLOAD, "switches": switches}, format="json")

    assert resp.status_code == 200
    assert resp.data["summary"] == "2 switches, 7 terminals, 1 links"
    updated = NetworkTopology.objects.get(name="two-switch")
    assert updated.pk == record.pk
    assert updated.switches[1]["terminals"] == 5
    assert updated.created_at == record.created_at
    assert updated.updated_at > record.updated_at


def test_update_can_rename(api_client: APIClient, no_topologies: None) -> None:
    api_client.post(URL, PAYLOAD, format="json")

    resp = api_client.put(f"{URL}/two-switch", {**PAYLOAD, "name": "pair"}, format="json")

    assert resp.status_code == 200
    assert resp.data["url"] == "/api/v1/topologies/pair"
    assert [t.name for t in topology.list_topologies()] == ["pair"]


def test_update_cannot_take_another_topologys_name(
    api_client: APIClient, no_topologies: None
) -> None:
    api_client.post(URL, PAYLOAD, format="json")
    api_client.post(URL, {**PAYLOAD, "name": "other"}, format="json")

    resp = api_client.put(f"{URL}/two-switch", {**PAYLOAD, "name": "other"}, format="json")

    assert resp.status_code == 409
    assert sorted(t.name for t in topology.list_topologies()) == ["other", "two-switch"]


def test_update_of_an_unknown_topology(api_client: APIClient, no_topologies: None) -> None:
    assert api_client.put(f"{URL}/nope", PAYLOAD, format="json").status_code == 404


def test_update_the_model_rejects_leaves_the_topology_alone(
    api_client: APIClient, no_topologies: None
) -> None:
    api_client.post(URL, PAYLOAD, format="json")

    resp = api_client.put(
        f"{URL}/two-switch", {**PAYLOAD, "switches": [_switch(terminals=1)]}, format="json"
    )

    assert resp.status_code == 400
    assert len(NetworkTopology.objects.get(name="two-switch").switches) == 2


def test_anonymous_requests_cannot_update(api_client: APIClient, no_topologies: None) -> None:
    api_client.post(URL, PAYLOAD, format="json")
    api_client.force_authenticate(user=None)

    resp = api_client.put(f"{URL}/two-switch", {**PAYLOAD, "name": "pair"}, format="json")

    assert resp.status_code == 401
    assert NetworkTopology.objects.filter(name="two-switch").exists()


def test_topology_page_lists_the_saved_topologies(api_client: APIClient) -> None:
    resp = api_client.get(reverse("topology-partial"))

    assert resp.status_code == 200
    assert 'data-url="/api/v1/topologies/fluid-flow-wan-8-switch"' in resp.text
    assert "Save as new" in resp.text
