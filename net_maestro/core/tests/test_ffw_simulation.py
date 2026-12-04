"""Tests for running an FFW simulation and ingesting its stats files."""

from __future__ import annotations

from pathlib import Path
import struct
import subprocess
from typing import TYPE_CHECKING
from unittest import mock

from django.core.files.base import ContentFile
from django.test import override_settings
import pytest
import yaml

from net_maestro.core.constants import RunStatus, SimulationType
from net_maestro.core.models import (
    FFWPortRecord,
    FFWResultFile,
    FFWSwitchRecord,
    FFWTerminalRecord,
    NetworkTopology,
    Run,
)
from net_maestro.core.parsers.ffw_file import (
    FFW_SWITCH_MODEL_HEAD,
    FFW_TERMINAL_MODEL,
    FFW_TERMINAL_VT,
    LP_METADATA,
    MODEL_METADATA,
    MODEL_TYPE_FLAG,
    SAMPLE_METADATA,
)
from net_maestro.core.services.ffw import copy_traffic_config
from net_maestro.core.tasks.ingest_ffw import run_ffw_ingest_task
from net_maestro.core.tasks.simulation import run_ffw_simulation
from net_maestro.core.topology import SWITCH_LP_NAME

if TYPE_CHECKING:
    from collections.abc import Iterator

GVT = 1


def _model_record(payload: bytes, *, lpid: int) -> bytes:
    return (
        SAMPLE_METADATA.pack(MODEL_TYPE_FLAG, MODEL_METADATA.size, 5.0, 0.5)
        + MODEL_METADATA.pack(0, 0, lpid, 1.0, GVT, len(payload))
        + payload
    )


def _vt_record(payload: bytes, *, lpid: int) -> bytes:
    return LP_METADATA.pack(lpid, 0, 0, 7.0, 0.25, len(payload), MODEL_TYPE_FLAG) + payload


def _switch_model_payload() -> bytes:
    head = FFW_SWITCH_MODEL_HEAD.pack(0, 2, 0, *([1.0] * 6), *([0] * 6))
    # Two ports. Each array holds one value per port: capacity, queued, sent and
    # pause time as f64, then is_terminal, target index, paused and queued segments as i32.
    ports = struct.pack(
        "<8d8i",
        *(100.0, 200.0, 0.0, 0.0, 30.0, 40.0, 0.0, 0.0),
        *(1, 0, 0, 0, 0, 0, 3, 0),
    )
    return head + ports


def model_stats_bytes() -> bytes:
    terminal = FFW_TERMINAL_MODEL.pack(1, 0, 2, 0, 0, 10.0, 9.0, 8.0, 7.0, 6.0, 0.0, 0, 0, 0, -1)
    return _model_record(terminal, lpid=4) + _model_record(_switch_model_payload(), lpid=0)


def vt_stats_bytes() -> bytes:
    terminal = FFW_TERMINAL_VT.pack(1, *([2.0] * 6), 0, 0, 0, 0, 7.0, 0, 1, 0, 0) + bytes(64)
    return _vt_record(terminal, lpid=4)


@pytest.mark.django_db
def test_ingest_decodes_stats_files() -> None:
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)
    model = FFWResultFile.objects.create(
        run=run, file=ContentFile(model_stats_bytes(), name="ross-stats-model.bin")
    )
    vt = FFWResultFile.objects.create(
        run=run, file=ContentFile(vt_stats_bytes(), name="ross-stats-analysis-lps.bin")
    )

    run_ffw_ingest_task([model.pk, vt.pk])

    gvt_terminal = FFWTerminalRecord.objects.get(result_file=model)
    assert (gvt_terminal.stats_type, gvt_terminal.terminal_id) == ("gvt", 1)
    assert gvt_terminal.generated_mbit == 10.0
    assert gvt_terminal.rate_updates_received == -1
    vt_terminal = FFWTerminalRecord.objects.get(result_file=vt)
    assert (vt_terminal.stats_type, vt_terminal.end_time) == ("vt", 7.0)
    switch = FFWSwitchRecord.objects.get()
    assert switch.num_ports == 2
    ports = list(FFWPortRecord.objects.filter(switch_record=switch).order_by("port_index"))
    assert [p.port_sent_mbit for p in ports] == [30.0, 40.0]
    assert [p.is_terminal for p in ports] == [True, False]
    assert [p.port_queued_segments for p in ports] == [3, 0]


def _write_config(directory: Path, *, trace: str | None = None) -> Path:
    section = {
        "topology_yaml_file": "stock-topology.yaml",
        "interval_seconds": 1,
        "num_send_intervals": 2,
        "terminal_log_path": "logs/terminal-events.csv",
    }
    if trace:
        section["traffic_trace_file"] = trace
    config = {
        "topology": {"groups": {"GRP": {"repetitions": 1, "lps": {SWITCH_LP_NAME: 1}}}},
        "sections": {"fluid_flow_wan": section},
    }
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "traffic.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def test_copy_traffic_config_copies_the_trace(tmp_path: Path) -> None:
    config = _write_config(tmp_path / "stock", trace="traces/flows.csv")
    (tmp_path / "stock" / "traces").mkdir()
    (tmp_path / "stock" / "traces" / "flows.csv").write_text("a,b\n", encoding="utf-8")

    (tmp_path / "run").mkdir()

    copy = copy_traffic_config(config_path=config, run_dir=tmp_path / "run")

    assert copy == tmp_path / "run" / "traffic.yaml"
    assert copy.read_bytes() == config.read_bytes()
    assert (tmp_path / "run" / "traces" / "flows.csv").read_text(encoding="utf-8") == "a,b\n"


# The working directory of each faked model run, oldest first.
work_dirs: list[Path] = []


def _fake_model(cmd: list[str], *, cwd: str, **_: object) -> subprocess.CompletedProcess:
    """Stand in for mpirun: write a log, and stats files where --stats-path says."""
    work_dirs.append(Path(cwd))
    assert (Path(cwd) / "fluid-flow-wan-3-switch.yaml").is_file()
    (Path(cwd) / "logs").mkdir(exist_ok=True)
    (Path(cwd) / "logs" / "terminal-events.csv").write_text(f"run,{len(work_dirs)}\n")
    stats_dir = Path(next(arg for arg in cmd if arg.startswith("--stats-path=")).split("=", 1)[1])
    assert stats_dir.parent == Path(cwd)
    stats_dir.mkdir()
    (stats_dir / "ross-stats-model.bin").write_bytes(model_stats_bytes())
    (stats_dir / "ross-stats-analysis-lps.bin").write_bytes(vt_stats_bytes())
    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")


@pytest.fixture
def stock_config(tmp_path: Path) -> Iterator[Path]:
    work_dirs.clear()
    with override_settings(FFW_BINARY_PATH="ffw"):
        yield _write_config(tmp_path / "stock")


def _run_simulation(run: Run, config: Path) -> None:
    run_ffw_simulation(
        run_id=run.id, topology_name="fluid-flow-wan-3-switch", config_path=str(config)
    )
    run.refresh_from_db()


@pytest.mark.django_db
def test_simulation_runs_on_a_copy_and_ingests(stock_config: Path) -> None:
    original = stock_config.read_bytes()
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)

    with mock.patch("net_maestro.core.services.ffw.subprocess.run", side_effect=_fake_model):
        _run_simulation(run, stock_config)

    assert run.status == RunStatus.COMPLETED
    assert stock_config.read_bytes() == original
    assert list(stock_config.parent.iterdir()) == [stock_config]
    assert not work_dirs[0].exists()
    assert FFWTerminalRecord.objects.filter(result_file__run=run).count() == 2
    snapshot = run.topology_snapshot
    assert snapshot is not None
    assert snapshot["name"] == "fluid-flow-wan-3-switch"
    assert len(snapshot["switches"]) == 3
    (log,) = run.ffw_logs.all()
    assert (log.kind, log.file_name, log.content) == ("terminal", "terminal-events.csv", "run,1\n")


@pytest.mark.django_db
def test_rerun_replaces_previous_results(stock_config: Path) -> None:
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)

    with mock.patch("net_maestro.core.services.ffw.subprocess.run", side_effect=_fake_model):
        _run_simulation(run, stock_config)
        _run_simulation(run, stock_config)

    assert run.ffw_result_files.count() == 2
    assert FFWTerminalRecord.objects.filter(result_file__run=run).count() == 2
    (log,) = run.ffw_logs.all()
    assert log.content == "run,2\n"
    assert log.updated_at > log.created_at


@pytest.mark.django_db
def test_snapshot_keeps_the_topology_a_run_used(stock_config: Path) -> None:
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)
    with mock.patch("net_maestro.core.services.ffw.subprocess.run", side_effect=_fake_model):
        _run_simulation(run, stock_config)

    record = NetworkTopology.objects.get(name="fluid-flow-wan-3-switch")
    record.switches = record.switches[:2]
    record.save()

    run.refresh_from_db()
    assert run.topology_snapshot is not None
    assert len(run.topology_snapshot["switches"]) == 3


@pytest.mark.django_db
def test_logs_are_kept_when_the_model_fails(stock_config: Path) -> None:
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)

    def failing_model(cmd: list[str], *, cwd: str, **_: object) -> None:
        (Path(cwd) / "logs").mkdir(exist_ok=True)
        (Path(cwd) / "logs" / "terminal-events.csv").write_text("partial\n")
        work_dirs.append(Path(cwd))
        raise subprocess.CalledProcessError(1, cmd, output="", stderr="tw_error")

    with mock.patch("net_maestro.core.services.ffw.subprocess.run", side_effect=failing_model):
        _run_simulation(run, stock_config)

    assert run.status == RunStatus.FAILED
    assert run.ffw_logs.get().content == "partial\n"
    assert not work_dirs[0].exists()


@pytest.mark.django_db
def test_model_failure_marks_run_failed(stock_config: Path) -> None:
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)
    error = subprocess.CalledProcessError(1, "mpirun", output="", stderr="tw_error")

    with mock.patch("net_maestro.core.services.ffw.subprocess.run", side_effect=error):
        _run_simulation(run, stock_config)

    assert run.status == RunStatus.FAILED


@pytest.mark.django_db
def test_missing_stats_files_mark_run_failed(stock_config: Path) -> None:
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)
    finished = subprocess.CompletedProcess("mpirun", 0, stdout="", stderr="")

    with mock.patch("net_maestro.core.services.ffw.subprocess.run", return_value=finished):
        _run_simulation(run, stock_config)

    assert run.status == RunStatus.FAILED
    assert not run.ffw_result_files.exists()


@pytest.mark.django_db
def test_sampling_stops_just_after_the_traffic(stock_config: Path) -> None:
    """2 send intervals plus the model's default 20 drain intervals, 1 s each."""
    run = Run.objects.create(name="ffw", simulation_type=SimulationType.FFW)

    with mock.patch(
        "net_maestro.core.services.ffw.subprocess.run", side_effect=_fake_model
    ) as model:
        _run_simulation(run, stock_config)

    cmd = model.call_args.args[0]
    assert "--vt-samp-end=22100000000" in cmd
