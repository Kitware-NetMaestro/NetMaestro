"""Load the preset topologies that used to be YAML files in data/topologies."""

from __future__ import annotations

from django.db import migrations

PRESETS = {
    "fluid-flow-wan-16-switch": {
        "switches": [
            {
                "name": "S00",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S01",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S02",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S03",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S04",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S05",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S06",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S07",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S08",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S09",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S10",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S11",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S12",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S13",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S14",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S15",
                "terminals": 4,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
        ],
        "links": [
            {"source": "S00", "target": "S01", "bandwidth_gbps": 14.3443},
            {"source": "S00", "target": "S06", "bandwidth_gbps": 13.2298},
            {"source": "S00", "target": "S15", "bandwidth_gbps": 16.2939},
            {"source": "S01", "target": "S00", "bandwidth_gbps": 10.12},
            {"source": "S01", "target": "S02", "bandwidth_gbps": 14.1858},
            {"source": "S02", "target": "S01", "bandwidth_gbps": 23.1456},
            {"source": "S02", "target": "S03", "bandwidth_gbps": 16.6414},
            {"source": "S02", "target": "S11", "bandwidth_gbps": 12.223},
            {"source": "S03", "target": "S02", "bandwidth_gbps": 25.1861},
            {"source": "S03", "target": "S04", "bandwidth_gbps": 10.0668},
            {"source": "S04", "target": "S03", "bandwidth_gbps": 13.5568},
            {"source": "S04", "target": "S05", "bandwidth_gbps": 15.6573},
            {"source": "S04", "target": "S06", "bandwidth_gbps": 27.2667},
            {"source": "S04", "target": "S12", "bandwidth_gbps": 28.2996},
            {"source": "S05", "target": "S04", "bandwidth_gbps": 12.7346},
            {"source": "S05", "target": "S06", "bandwidth_gbps": 12.7542},
            {"source": "S05", "target": "S12", "bandwidth_gbps": 27.6106},
            {"source": "S05", "target": "S14", "bandwidth_gbps": 17.0721},
            {"source": "S06", "target": "S00", "bandwidth_gbps": 25.2518},
            {"source": "S06", "target": "S01", "bandwidth_gbps": 13.0039},
            {"source": "S06", "target": "S05", "bandwidth_gbps": 24.9571},
            {"source": "S06", "target": "S07", "bandwidth_gbps": 28.3648},
            {"source": "S06", "target": "S08", "bandwidth_gbps": 10.2275},
            {"source": "S06", "target": "S09", "bandwidth_gbps": 25.1736},
            {"source": "S07", "target": "S06", "bandwidth_gbps": 25.0448},
            {"source": "S07", "target": "S08", "bandwidth_gbps": 11.8869},
            {"source": "S07", "target": "S15", "bandwidth_gbps": 19.3918},
            {"source": "S08", "target": "S07", "bandwidth_gbps": 11.7887},
            {"source": "S08", "target": "S09", "bandwidth_gbps": 27.327},
            {"source": "S09", "target": "S08", "bandwidth_gbps": 16.7876},
            {"source": "S09", "target": "S10", "bandwidth_gbps": 12.0942},
            {"source": "S10", "target": "S09", "bandwidth_gbps": 23.4209},
            {"source": "S10", "target": "S11", "bandwidth_gbps": 14.793},
            {"source": "S11", "target": "S02", "bandwidth_gbps": 21.8699},
            {"source": "S11", "target": "S04", "bandwidth_gbps": 16.5819},
            {"source": "S11", "target": "S10", "bandwidth_gbps": 29.3853},
            {"source": "S11", "target": "S12", "bandwidth_gbps": 17.3532},
            {"source": "S12", "target": "S05", "bandwidth_gbps": 20.3732},
            {"source": "S12", "target": "S08", "bandwidth_gbps": 23.3879},
            {"source": "S12", "target": "S11", "bandwidth_gbps": 10.8492},
            {"source": "S12", "target": "S13", "bandwidth_gbps": 15.9541},
            {"source": "S13", "target": "S12", "bandwidth_gbps": 25.9734},
            {"source": "S13", "target": "S14", "bandwidth_gbps": 16.2352},
            {"source": "S14", "target": "S13", "bandwidth_gbps": 21.6147},
            {"source": "S14", "target": "S15", "bandwidth_gbps": 10.7626},
            {"source": "S15", "target": "S00", "bandwidth_gbps": 10.4723},
            {"source": "S15", "target": "S07", "bandwidth_gbps": 10.0513},
            {"source": "S15", "target": "S14", "bandwidth_gbps": 29.346},
        ],
    },
    "fluid-flow-wan-3-switch": {
        "switches": [
            {
                "name": "A",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "B",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "C",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
        ],
        "links": [
            {"source": "A", "target": "B", "bandwidth_gbps": 30.0},
            {"source": "B", "target": "A", "bandwidth_gbps": 30.0},
            {"source": "B", "target": "C", "bandwidth_gbps": 10.0},
            {"source": "C", "target": "A", "bandwidth_gbps": 20.0},
            {"source": "C", "target": "B", "bandwidth_gbps": 10.0},
        ],
    },
    "fluid-flow-wan-8-switch": {
        "switches": [
            {
                "name": "S00",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S01",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S02",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S03",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S04",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S05",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S06",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
            {
                "name": "S07",
                "terminals": 2,
                "terminal_bandwidth_gbps": 100.0,
                "switch_buffer_gb": 64.0,
            },
        ],
        "links": [
            {"source": "S00", "target": "S01", "bandwidth_gbps": 18.3324},
            {"source": "S00", "target": "S06", "bandwidth_gbps": 10.0691},
            {"source": "S00", "target": "S07", "bandwidth_gbps": 10.2034},
            {"source": "S01", "target": "S00", "bandwidth_gbps": 15.9728},
            {"source": "S01", "target": "S02", "bandwidth_gbps": 26.5041},
            {"source": "S02", "target": "S01", "bandwidth_gbps": 13.8732},
            {"source": "S02", "target": "S03", "bandwidth_gbps": 17.3682},
            {"source": "S03", "target": "S02", "bandwidth_gbps": 13.2338},
            {"source": "S03", "target": "S04", "bandwidth_gbps": 21.3202},
            {"source": "S03", "target": "S05", "bandwidth_gbps": 16.4408},
            {"source": "S04", "target": "S01", "bandwidth_gbps": 23.0508},
            {"source": "S04", "target": "S03", "bandwidth_gbps": 18.6587},
            {"source": "S04", "target": "S05", "bandwidth_gbps": 12.4853},
            {"source": "S05", "target": "S04", "bandwidth_gbps": 13.4869},
            {"source": "S05", "target": "S06", "bandwidth_gbps": 21.2416},
            {"source": "S06", "target": "S02", "bandwidth_gbps": 12.9629},
            {"source": "S06", "target": "S05", "bandwidth_gbps": 17.098},
            {"source": "S06", "target": "S07", "bandwidth_gbps": 21.0644},
            {"source": "S07", "target": "S00", "bandwidth_gbps": 29.1613},
            {"source": "S07", "target": "S06", "bandwidth_gbps": 11.8259},
        ],
    },
}


def add_presets(apps, schema_editor):
    network_topology = apps.get_model("core", "NetworkTopology")
    for name, topology in PRESETS.items():
        network_topology.objects.get_or_create(name=name, defaults=topology)


def remove_presets(apps, schema_editor):
    apps.get_model("core", "NetworkTopology").objects.filter(name__in=PRESETS).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0017_add_topology_and_ffw_logs"),
    ]

    operations = [
        migrations.RunPython(add_presets, remove_presets),
    ]
