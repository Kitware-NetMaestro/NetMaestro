"""Fluid-flow WAN topologies: reading, validating, and saving them.

Topologies are stored as `NetworkTopology` rows. This module turns those rows into
the `Topology` objects the rest of the app works with, checks a topology against
the model's own rules before saving it, and reads topology YAML files (the format
the model takes via its `topology_yaml_file` setting) for `ingest_topology`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isfinite
import re
from typing import TYPE_CHECKING, Any

from django.db import IntegrityError, transaction
import yaml

from net_maestro.core.models import NetworkTopology

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path

# Labels that should stay uppercase.
_LABELS = {"wan": "WAN"}

# A name is also the detail URL segment and, for a run, the YAML file stem, so hold
# it to what the `slug` URL converter accepts.
_NAME_RE = re.compile(r"^[-a-zA-Z0-9_]+$")

# The LP type names the model registers. A traffic config's group has to use
# these exact strings for the counts to reach the right LPs.
SWITCH_LP_NAME = "fluid-flow-wan-switch-lp"
TERMINAL_LP_NAME = "fluid-flow-wan-terminal-lp"

# The model's MAX_PORTS_PER_SWITCH and MAX_PAUSE_INGRESS_LINKS.
MAX_LINKS_PER_SWITCH = 128


class TopologyError(Exception):
    """Raised when a topology is missing or is not a valid FFW topology."""


class DuplicateTopologyError(TopologyError):
    """Raised when saving would take a name another topology already has."""


class NotATopologyError(TopologyError):
    """Raised for a YAML file that is not an FFW topology document at all."""


@dataclass(frozen=True)
class Switch:
    """One switch and its parameters, in gigabits."""

    name: str
    terminals: int
    terminal_bandwidth_gbps: float
    switch_buffer_gb: float


@dataclass(frozen=True)
class Link:
    """One directed link, in gigabits."""

    source: str
    target: str
    bandwidth_gbps: float


@dataclass(frozen=True)
class Topology:
    """A topology: its name, switches, and links, and when it was saved."""

    name: str
    label: str
    switches: list[Switch]
    links: list[Link]
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def terminal_count(self) -> int:
        return sum(switch.terminals for switch in self.switches)

    def summary(self) -> str:
        """Return a description for the preset dropdown."""
        return (
            f"{len(self.switches)} switches, "
            f"{self.terminal_count} terminals, "
            f"{len(self.links)} links"
        )

    def simulation_inputs(self) -> dict[str, Any]:
        """Return what a traffic config has to take from this topology.

        The model instantiates one LP per switch and one per terminal, so the
        traffic config's group has to declare exactly these counts, and it
        names the topology by file. Terminals are numbered by walking the
        switches in file order, which is the numbering a traffic trace's
        `source_terminal` and `destination_terminal` columns refer to; each
        switch reports where its own run of terminal ids begins.
        """
        switches = []
        first_terminal_id = 0
        for switch in self.switches:
            switches.append(
                {
                    "name": switch.name,
                    "first_terminal_id": first_terminal_id,
                    "terminal_count": switch.terminals,
                    "terminal_bandwidth_gbps": switch.terminal_bandwidth_gbps,
                }
            )
            first_terminal_id += switch.terminals

        return {
            "name": self.name,
            "topology_yaml_file": f"{self.name}.yaml",
            "switch_count": len(self.switches),
            "terminal_count": self.terminal_count,
            "lps": {
                SWITCH_LP_NAME: len(self.switches),
                TERMINAL_LP_NAME: self.terminal_count,
            },
            "switches": switches,
        }

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON copy of this topology to keep with a run that used it."""
        return {
            "name": self.name,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "switches": [asdict(switch) for switch in self.switches],
            "links": [asdict(link) for link in self.links],
        }

    def as_dict(self) -> dict[str, Any]:
        """Return the JSON that the topology canvas requires."""
        return {
            "name": self.name,
            "label": self.label,
            "summary": self.summary(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "switches": [
                {
                    "name": switch.name,
                    "terminals": switch.terminals,
                    "terminal_bandwidth_gbps": switch.terminal_bandwidth_gbps,
                    "switch_buffer_gb": switch.switch_buffer_gb,
                }
                for switch in self.switches
            ],
            "links": [
                {
                    "source": link.source,
                    "target": link.target,
                    "bandwidth_gbps": link.bandwidth_gbps,
                    "bandwidth_label": _short_rate(link.bandwidth_gbps),
                }
                for link in self.links
            ],
        }


def _short_rate(gbps: float) -> str:
    """Round a rate for display: `18.3324` becomes `18.3 Gbps`.

    The generator emits rates to four decimals, which is more precision than a
    canvas edge label can carry.
    """
    return f"{round(gbps, 1):g} Gbps"


def _gigabits(raw: Any, field: str, unit: str) -> float:
    """Read a gigabit value, with or without its unit: `64 Gb` or `64`.

    Only gigabits are supported for now, so any other unit is an error rather
    than a silently misread number. The match is case sensitive.
    """
    text = str(raw).strip()
    number, _, suffix = text.partition(" ")
    if suffix and suffix.strip() != unit:
        raise TopologyError(f"{field}: expected a value in {unit}, got {text}")
    try:
        value = float(number)
    except ValueError as exc:
        raise TopologyError(f"{field}: {text} is not a number") from exc
    if not isfinite(value) or value < 0:
        raise TopologyError(f"{field}: {text} must be zero or more")
    return value


def _label_from_name(name: str) -> str:
    """Turn `fluid-flow-wan-8-switch` into `Fluid Flow WAN 8 Switch`."""
    return " ".join(_LABELS.get(word, word.capitalize()) for word in name.split("-"))


def _terminal_count(raw: Any, where: str) -> int:
    try:
        terminals = int(raw)
    except (TypeError, ValueError) as exc:
        raise TopologyError(f"{where}: terminals must be a whole number") from exc
    if terminals < 0:
        raise TopologyError(f"{where}: terminals cannot be negative")
    return terminals


def _parse(topo_name: str, path: Path) -> Topology:
    """Parse one topology YAML file into a Topology."""
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise TopologyError(f"Could not read topology file {path.name}: {exc}") from exc

    if not isinstance(document, dict):
        raise NotATopologyError(f"{path.name} is not a YAML mapping")
    switch_entries = (document.get("topology") or {}).get("switches")
    if not isinstance(switch_entries, dict):
        raise NotATopologyError(f"{path.name} has no topology.switches mapping")
    # The name ends up in URLs, so a file such as "ffw.v2.yaml" must not be listed.
    if not _NAME_RE.match(topo_name):
        raise TopologyError(
            f"{path.name}: a topology name may only contain letters, numbers, dashes, "
            "and underscores"
        )

    switches: list[Switch] = []
    links: list[Link] = []
    for name, entry in switch_entries.items():
        if not isinstance(entry, dict):
            raise TopologyError(f"{path.name}: switch {name} is not a mapping")
        switches.append(
            Switch(
                name=str(name),
                terminals=_terminal_count(entry.get("terminals", 0), f"{path.name}: {name}"),
                terminal_bandwidth_gbps=_gigabits(
                    entry.get("terminal_bandwidth", 0),
                    f"{path.name}: {name} terminal_bandwidth",
                    "Gbps",
                ),
                switch_buffer_gb=_gigabits(
                    entry.get("switch_buffer", 0), f"{path.name}: {name} switch_buffer", "Gb"
                ),
            )
        )
        # "connections" is directed: these are this switch's outbound links only.
        for target, bandwidth in (entry.get("connections") or {}).items():
            links.append(
                Link(
                    source=str(name),
                    target=str(target),
                    bandwidth_gbps=_gigabits(bandwidth, f"{path.name}: {name} -> {target}", "Gbps"),
                )
            )

    known = {switch.name for switch in switches}
    unknown = sorted({link.target for link in links} - known)
    if unknown:
        raise TopologyError(f"{path.name}: links point at undefined switches: {', '.join(unknown)}")

    return Topology(
        name=topo_name, label=_label_from_name(topo_name), switches=switches, links=links
    )


def _switch_from_payload(entry: Any) -> tuple[Switch, list[Link]]:
    """Build one switch and its outbound links from a posted switch entry."""
    if not isinstance(entry, dict):
        raise TopologyError("Each switch must be an object")
    name = str(entry.get("name", "")).strip()
    if not name:
        raise TopologyError("Every switch needs a name")

    terminals = _terminal_count(entry.get("terminals", 0), f"Switch {name}")

    links: list[Link] = []
    for connection in entry.get("connections") or []:
        if not isinstance(connection, dict):
            raise TopologyError(f"Switch {name}: each connection must be an object")
        target = str(connection.get("target", "")).strip()
        if not target:
            raise TopologyError(f"Switch {name}: every connection needs a target")
        # The YAML keys connections by target, so a second one would silently replace the first.
        if any(link.target == target for link in links):
            raise TopologyError(f"Switch {name}: more than one connection to {target}")
        links.append(
            Link(
                source=name,
                target=target,
                bandwidth_gbps=_gigabits(
                    connection.get("bandwidth_gbps", 0), f"{name} -> {target} bandwidth", "Gbps"
                ),
            )
        )

    switch = Switch(
        name=name,
        terminals=terminals,
        terminal_bandwidth_gbps=_gigabits(
            entry.get("terminal_bandwidth_gbps", 0), f"Switch {name}: terminal bandwidth", "Gbps"
        ),
        switch_buffer_gb=_gigabits(
            entry.get("switch_buffer_gb", 0), f"Switch {name}: switch buffer", "Gb"
        ),
    )
    return switch, links


def from_payload(payload: Any) -> Topology:
    """Build a Topology from a posted payload, the inverse of `as_dict`.

    Only checks what the YAML file needs to be written at all: a usable name,
    unique switch names, one connection per target, and links that land on a
    known switch. `save_topology` then applies the model's own rules.
    """
    if not isinstance(payload, dict):
        raise TopologyError("Expected a topology object")
    name = str(payload.get("name", "")).strip()
    if not _NAME_RE.match(name):
        raise TopologyError("Name may only contain letters, numbers, dashes, and underscores")

    entries = payload.get("switches")
    if not isinstance(entries, list) or not entries:
        raise TopologyError("A topology needs at least one switch")

    switches: list[Switch] = []
    links: list[Link] = []
    for entry in entries:
        switch, outbound = _switch_from_payload(entry)
        switches.append(switch)
        links.extend(outbound)

    known = {switch.name for switch in switches}
    if len(known) != len(switches):
        raise TopologyError("Switch names must be unique")
    unknown = sorted({link.target for link in links} - known)
    if unknown:
        raise TopologyError(f"Connections point at undefined switches: {', '.join(unknown)}")

    return Topology(name=name, label=_label_from_name(name), switches=switches, links=links)


def check_model_rules(topology: Topology) -> None:
    """Raise TopologyError for a topology the FFW model refuses to load.

    Mirrors the model's own load-time errors and nothing stricter, so anything
    the model would run can be saved.
    """
    if topology.terminal_count < 2:
        raise TopologyError("A topology needs at least two terminals in total")
    pairs = {(link.source, link.target) for link in topology.links}
    for switch in topology.switches:
        # The model reads each YAML line as `key: value`, splitting at the first colon.
        if ":" in switch.name:
            raise TopologyError(f"Switch {switch.name}: names cannot contain a colon")
        outgoing = sum(1 for source, _ in pairs if source == switch.name)
        incoming = sum(
            1 for source, target in pairs if target == switch.name and source != switch.name
        )
        if switch.terminals + outgoing > MAX_LINKS_PER_SWITCH:
            raise TopologyError(
                f"Switch {switch.name}: terminals plus outgoing connections is more than "
                f"{MAX_LINKS_PER_SWITCH}"
            )
        if switch.terminals + incoming > MAX_LINKS_PER_SWITCH:
            raise TopologyError(
                f"Switch {switch.name}: terminals plus incoming connections is more than "
                f"{MAX_LINKS_PER_SWITCH}"
            )
        if switch.terminals + incoming == 0:
            raise TopologyError(
                f"Switch {switch.name} needs at least one terminal or incoming connection"
            )


def from_record(record: NetworkTopology) -> Topology:
    return Topology(
        name=record.name,
        label=_label_from_name(record.name),
        switches=[Switch(**switch) for switch in record.switches],
        links=[Link(**link) for link in record.links],
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _write(record: NetworkTopology, topology: Topology) -> Topology:
    record.name = topology.name
    record.switches = [asdict(switch) for switch in topology.switches]
    record.links = [asdict(link) for link in topology.links]
    try:
        with transaction.atomic():
            record.save()
    except IntegrityError as exc:
        raise DuplicateTopologyError(f"A topology named {topology.name} already exists") from exc
    return from_record(record)


def list_topologies() -> tuple[Topology, ...]:
    """Return every saved topology, ordered by switch count then name."""
    topologies = [from_record(record) for record in NetworkTopology.objects.all()]
    return tuple(sorted(topologies, key=lambda t: (len(t.switches), t.name)))


def get_topology(name: str) -> Topology:
    """Return one topology by name."""
    try:
        return from_record(NetworkTopology.objects.get(name=name))
    except NetworkTopology.DoesNotExist as exc:
        raise TopologyError(f"Unknown topology: {name}") from exc


def save_topology(topology: Topology) -> Topology:
    """Save a new topology and return it as stored."""
    check_model_rules(topology)
    return _write(NetworkTopology(), topology)


def update_topology(name: str, topology: Topology) -> Topology:
    """Replace the topology called `name` with `topology`, which may rename it.

    Terminals are numbered by walking the switches in order, so reordering or
    resizing switches renumbers the terminals after them. Runs keep a snapshot of
    the topology they ran with, so their results still describe what was run.
    """
    check_model_rules(topology)
    try:
        record = NetworkTopology.objects.get(name=name)
    except NetworkTopology.DoesNotExist as exc:
        raise TopologyError(f"Unknown topology: {name}") from exc
    return _write(record, topology)
