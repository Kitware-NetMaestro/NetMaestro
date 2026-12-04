"""Parser for the ROSS model-stats files written by the CODES fluid-flow WAN model.

A run with --model-stats writes two files:

  <stats-path>/ross-stats-model.bin         GVT (stats_type=1) and real-time (2) samples
  <stats-path>/ross-stats-analysis-lps.bin  virtual-time samples from the analysis LPs

Each record's payload is a terminal or switch sample, told apart by its size. The switch
payload's size depends on the topology's max port count, which is recovered from it. The
byte layouts are those of the FFW model at the pinned CODES commit. Payloads of any other
size are returned as unknown.

Raises FormatError on framing errors or truncated input.
"""

from __future__ import annotations

import struct
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from net_maestro.core.models import FFWResultFile

MODEL_TYPE_FLAG = 3  # lp_metadata/sample_metadata flag value for model data

SAMPLE_METADATA = struct.Struct("<iidd")  # flag, sample_sz, ts, real_time
MODEL_METADATA = struct.Struct("<IIIfiI")  # peid, kpid, lpid, gvt, stats_type, model_sz
LP_METADATA = struct.Struct("<QQQddii")  # lpid, kpid, peid, ts, real_time, sample_sz, flag

STATS_TYPE_NAMES = {1: "gvt", 2: "rt", 3: "vt"}


class FormatError(Exception):
    pass


# fluid-flow WAN payload geometry (doc/model-stats-binary-format.md). The terminal payloads
# are fixed size; the switch payloads carry per-port arrays of length max_ports, which is
# recovered from the payload size below.
FFW_TERMINAL_MODEL_SZ = 104
FFW_TERMINAL_VT_SZ = 176
FFW_SWITCH_MODEL_HEADER = 112
FFW_SWITCH_VT_HEADER = 120
FFW_SWITCH_VT_TRAILER = 72  # scalar part of the trailing rollback block
FFW_PORT_STRIDE = 48  # 4 f64 + 4 i32 per port, in both payloads
FFW_VT_PORT_TRAILER_STRIDE = 16  # 2 more f64 per port in the VT rollback block

# These counters hold the change since the last sample. In optimistic runs a rollback
# can make that change negative. The model still writes it as an unsigned number, so
# read it as signed to get -1 back.
FFW_TERMINAL_MODEL = struct.Struct("<Q4i6d4q")
FFW_TERMINAL_MODEL_FIELDS = (
    "terminal_id",
    "attached_switch",
    "active_flows",
    "link_paused",
    "reserved",
    "generated_mbit",
    "sent_to_switch_mbit",
    "received_mbit",
    "source_backlog_mbit",
    "send_rate_sum_mbps",
    "pause_time_ns",
    "pause_frames_received",
    "resume_frames_received",
    "pause_updates_received",
    "rate_updates_received",
)
FFW_TERMINAL_VT = struct.Struct("<Q6d4qd4i")
FFW_SWITCH_SCALARS = (
    "shared_buffer_capacity_mbit",
    "shared_buffer_occupancy_mbit",
    "buffered_residual_mbit",
    "sent_mbit",
    "delivered_local_mbit",
    "dropped_mbit",
    "pause_frames_sent",
    "resume_frames_sent",
    "pause_updates_sent",
    "pause_frames_received",
    "resume_frames_received",
    "pause_updates_received",
)
FFW_SWITCH_MODEL_HEAD = struct.Struct("<Q2i6d6q")
FFW_SWITCH_VT_HEAD = struct.Struct("<Q6d6qd2i")


def _decode_ffw_terminal_model(payload):
    vals = FFW_TERMINAL_MODEL.unpack_from(payload)
    row = dict(zip(FFW_TERMINAL_MODEL_FIELDS, vals, strict=False))
    del row["reserved"]
    return row


def _decode_ffw_terminal_vt(payload):
    vals = FFW_TERMINAL_VT.unpack_from(payload)
    row = dict(
        zip(
            (
                "terminal_id",
                "generated_mbit",
                "sent_to_switch_mbit",
                "received_mbit",
                "source_backlog_mbit",
                "send_rate_sum_mbps",
                "pause_time_ns",
                "pause_frames_received",
                "resume_frames_received",
                "pause_updates_received",
                "rate_updates_received",
                "end_time",
                "attached_switch",
                "active_flows",
                "link_paused",
                "reserved",
            ),
            vals,
            strict=False,
        )
    )
    del row["reserved"]
    # the trailing 64 bytes are rollback bookkeeping (the pre-sample snapshots); skip them
    return row


def _decode_ffw_port_block(payload, off, ports, row):
    """Decode the per-port arrays shared by both fluid-flow WAN switch payloads."""
    for name in (
        "port_capacity_mbit_per_interval",
        "port_queued_mbit",
        "port_sent_mbit",
        "port_pause_time_ns",
    ):
        for i in range(ports):
            (row[f"{name}_p{i}"],) = struct.unpack_from("<d", payload, off)
            off += 8
    for name in (
        "port_target_is_terminal",
        "port_target_index",
        "port_output_paused",
        "port_queued_segments",
    ):
        for i in range(ports):
            (row[f"{name}_p{i}"],) = struct.unpack_from("<i", payload, off)
            off += 4
    return off


def _decode_ffw_switch_model(payload, ports):
    vals = FFW_SWITCH_MODEL_HEAD.unpack_from(payload, 0)
    row = dict(zip(("switch_id", "num_ports", "reserved", *FFW_SWITCH_SCALARS), vals, strict=False))
    del row["reserved"]
    _decode_ffw_port_block(payload, FFW_SWITCH_MODEL_HEADER, ports, row)
    return row


def _decode_ffw_switch_vt(payload, ports):
    vals = FFW_SWITCH_VT_HEAD.unpack_from(payload, 0)
    row = dict(
        zip(
            ("switch_id", *FFW_SWITCH_SCALARS, "end_time", "num_ports", "reserved"),
            vals,
            strict=False,
        )
    )
    del row["reserved"]
    _decode_ffw_port_block(payload, FFW_SWITCH_VT_HEADER, ports, row)
    # the trailing block (72 B + 16 B per port) is rollback bookkeeping; skip it
    return row


def ffw_switch_ports(size, kind):
    """Recover fluid-flow WAN max_ports from a switch payload size (None if not one)."""
    if kind == "model":
        rest, stride = size - FFW_SWITCH_MODEL_HEADER, FFW_PORT_STRIDE
    else:
        rest = size - FFW_SWITCH_VT_HEADER - FFW_SWITCH_VT_TRAILER
        stride = FFW_PORT_STRIDE + FFW_VT_PORT_TRAILER_STRIDE
    if rest <= 0 or rest % stride:
        return None
    return rest // stride


def resolve_payload(size, kind):
    """Return (lp type, decoder) for a payload of this size, or None if it is not FFW."""
    if kind == "model" and size == FFW_TERMINAL_MODEL_SZ:
        return ("ffw-terminal", _decode_ffw_terminal_model)
    if kind == "vt" and size == FFW_TERMINAL_VT_SZ:
        return ("ffw-terminal", _decode_ffw_terminal_vt)
    ports = ffw_switch_ports(size, kind)
    if ports is None:
        return None
    decode = _decode_ffw_switch_model if kind == "model" else _decode_ffw_switch_vt
    return ("ffw-switch", lambda payload: decode(payload, ports))


def _add_row(rows, unknown, name, kind, record):
    """Decode one record's payload into `rows`, or note it in `unknown`."""
    meta, payload = record
    entry = resolve_payload(len(payload), kind)
    if entry is None:
        unknown.append((name, len(payload), payload))
        return
    lp_type, decoder = entry
    rows.setdefault(lp_type, []).append({**meta, **decoder(payload)})


def _parse_model_data(data, name, rows, unknown):
    """Parse the contents of ross-stats-model.bin (GVT + RT records)."""
    off = 0
    while off < len(data):
        if len(data) - off < SAMPLE_METADATA.size + MODEL_METADATA.size:
            raise FormatError(f"{name}: truncated record header at byte {off}")
        flag, sample_sz, ts, real_time = SAMPLE_METADATA.unpack_from(data, off)
        if flag != MODEL_TYPE_FLAG or sample_sz != MODEL_METADATA.size:
            raise FormatError(
                f"{name}: bad sample_metadata at byte {off} "
                f"(flag={flag}, sample_sz={sample_sz}) -- lost framing"
            )
        off += SAMPLE_METADATA.size
        peid, kpid, lpid, gvt, stats_type, model_sz = MODEL_METADATA.unpack_from(data, off)
        off += MODEL_METADATA.size
        if len(data) - off < model_sz:
            raise FormatError(f"{name}: truncated payload at byte {off}")
        meta = {
            "stats_type": STATS_TYPE_NAMES.get(stats_type, str(stats_type)),
            "ts": ts,
            "real_time": real_time,
            "gvt": gvt,
            "peid": peid,
            "kpid": kpid,
            "lpid": lpid,
        }
        _add_row(rows, unknown, name, "model", (meta, data[off : off + model_sz]))
        off += model_sz


def _parse_vt_data(data, name, rows, unknown):
    """Parse the contents of ross-stats-analysis-lps.bin (virtual-time records)."""
    off = 0
    while off < len(data):
        if len(data) - off < LP_METADATA.size:
            raise FormatError(f"{name}: truncated record header at byte {off}")
        lpid, kpid, peid, ts, real_time, sample_sz, flag = LP_METADATA.unpack_from(data, off)
        if flag != MODEL_TYPE_FLAG:
            raise FormatError(
                f"{name}: bad lp_metadata at byte {off} (flag={flag}) -- lost framing"
            )
        off += LP_METADATA.size
        if len(data) - off < sample_sz:
            raise FormatError(f"{name}: truncated payload at byte {off}")
        meta = {
            "stats_type": "vt",
            "ts": ts,
            "real_time": real_time,
            "gvt": None,
            "peid": peid,
            "kpid": kpid,
            "lpid": lpid,
        }
        _add_row(rows, unknown, name, "vt", (meta, data[off : off + sample_sz]))
        off += sample_sz


def parse_ffw_file(
    result_file: FFWResultFile,
) -> tuple[dict[str, list[dict]], list[tuple[str, int, bytes]]]:
    """Decode one stats file into rows keyed by LP type, plus any unknown payloads."""
    with result_file.file.open("rb") as f:
        data = f.read()
    rows: dict[str, list[dict]] = {}
    unknown: list[tuple[str, int, bytes]] = []
    name = result_file.file.name or ""
    parse = _parse_vt_data if "analysis-lps" in name else _parse_model_data
    parse(data, name, rows, unknown)
    return rows, unknown
