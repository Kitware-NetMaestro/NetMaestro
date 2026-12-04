from __future__ import annotations

from django.db import models

from net_maestro.core.constants import RunStatus, SimulationType


class Run(models.Model):
    created = models.DateTimeField(auto_now_add=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    # Defaults to SAVED because a Run only becomes PENDING once a simulation is actually
    # queued to execute. Immediately queued simulations must pass an explicit status.
    status = models.CharField(max_length=20, choices=RunStatus, default=RunStatus.SAVED)

    # Which simulator produced this run. Drives how it is launched and which datasets
    # and plots apply to it.
    simulation_type = models.CharField(
        max_length=32, choices=SimulationType, default=SimulationType.ESNET
    )
    # For an FFW run, the topology as it was when the run last executed. Topologies can be
    # edited afterwards, so this is what the run's results actually describe.
    topology_snapshot = models.JSONField(null=True, blank=True)

    def __str__(self):
        return f"Run {self.id}: {self.name} ({self.status})"
