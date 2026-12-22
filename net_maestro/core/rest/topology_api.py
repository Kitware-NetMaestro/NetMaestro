"""REST API endpoints for reading and saving topologies."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.urls import reverse
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

if TYPE_CHECKING:
    from typing import Any

    from rest_framework.request import Request

    from net_maestro.core.topology import Topology

from net_maestro.core.topology import (
    DuplicateTopologyError,
    TopologyError,
    from_payload,
    get_topology,
    save_topology,
    update_topology,
)


class Conflict(APIException):
    """Raised when saving a topology would take a name that is already in use."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "That topology name is already taken."


def _as_response_data(topology: Topology) -> dict[str, Any]:
    """Return the topology payload plus the URL the canvas loads it from."""
    data = topology.as_dict()
    data["url"] = reverse("api-topology-detail", kwargs={"name": data["name"]})
    return data


def _payload_topology(request: Request) -> Topology:
    try:
        return from_payload(request.data)
    except TopologyError as exc:
        raise ValidationError(str(exc)) from exc


class TopologyDetailView(APIView):
    """Return one topology's switches and directed links, or replace them."""

    def get(self, _request: Request, name: str) -> Response:
        try:
            topology = get_topology(name)
        except TopologyError as exc:
            raise NotFound(str(exc)) from exc
        return Response(_as_response_data(topology))

    def put(self, request: Request, name: str) -> Response:
        """Replace the topology. The payload's name may differ, which renames it."""
        topology = _payload_topology(request)
        try:
            get_topology(name)
        except TopologyError as exc:
            raise NotFound(str(exc)) from exc
        try:
            saved = update_topology(name, topology)
        except DuplicateTopologyError as exc:
            raise Conflict(str(exc)) from exc
        except TopologyError as exc:
            raise ValidationError(str(exc)) from exc
        return Response(_as_response_data(saved))


class TopologySimulationInputsView(APIView):
    """Return what a traffic config has to take from one topology."""

    def get(self, _request: Request, name: str) -> Response:
        try:
            topology = get_topology(name)
        except TopologyError as exc:
            raise NotFound(str(exc)) from exc
        return Response(topology.simulation_inputs())


class TopologyCreateView(APIView):
    """Save a new topology."""

    def post(self, request: Request) -> Response:
        topology = _payload_topology(request)
        try:
            saved = save_topology(topology)
        except DuplicateTopologyError as exc:
            raise Conflict(str(exc)) from exc
        except TopologyError as exc:
            raise ValidationError(str(exc)) from exc
        return Response(_as_response_data(saved), status=status.HTTP_201_CREATED)
