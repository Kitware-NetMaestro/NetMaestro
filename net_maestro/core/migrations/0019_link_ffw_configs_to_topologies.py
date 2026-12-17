"""Point each saved FFW config at the topology it named.

Before this, topologies were YAML files and a config held a topology's name. A
config naming a topology that is not in the database (one saved to a developer's
data/topologies, say) cannot be kept, so it is deleted and listed here. Load the
file with `manage.py ingest_topology` and save the simulation again to recover it.
"""

from __future__ import annotations

from django.db import migrations


def link_configs(apps, schema_editor):
    config_model = apps.get_model("core", "FFWSimulationConfig")
    topology_ids = dict(apps.get_model("core", "NetworkTopology").objects.values_list("name", "id"))
    for config in config_model.objects.all():
        topology_id = topology_ids.get(config.topology_name)
        if topology_id is None:
            print(  # noqa: T201
                f"\n  Deleting the FFW config for run {config.run_id}: its topology "
                f"{config.topology_name!r} is not in the database."
            )
            config.delete()
        else:
            config.topology_id = topology_id
            config.save(update_fields=["topology"])


def unlink_configs(apps, schema_editor):
    config_model = apps.get_model("core", "FFWSimulationConfig")
    for config in config_model.objects.select_related("topology"):
        config.topology_name = config.topology.name
        config.topology = None
        config.save(update_fields=["topology_name", "topology"])


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0018_load_preset_topologies"),
    ]

    operations = [
        migrations.RunPython(link_configs, unlink_configs),
    ]
