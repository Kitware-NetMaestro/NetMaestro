from __future__ import annotations

from django.core.validators import MinValueValidator
from django.db import models

from net_maestro.core.constants import FFWTrafficMode, SynchProtocol
from net_maestro.core.models.network_topology import NetworkTopology
from net_maestro.core.models.run import Run


class FFWSimulationConfig(models.Model):
    """Fluid-flow WAN simulation settings submitted for a Run."""

    model_label = "FFW"

    run = models.ForeignKey(Run, on_delete=models.CASCADE, related_name="ffw_configs")

    topology = models.ForeignKey(
        NetworkTopology, on_delete=models.PROTECT, related_name="ffw_configs"
    )
    traffic = models.CharField(max_length=20, choices=FFWTrafficMode, default=FFWTrafficMode.RANDOM)
    np = models.IntegerField(
        default=1, validators=[MinValueValidator(1)], verbose_name="MPI processes"
    )
    sync = models.IntegerField(
        choices=SynchProtocol,
        default=SynchProtocol.SEQUENTIAL,
        verbose_name="Synchronization protocol",
    )

    def __str__(self) -> str:
        return f"FFW config for Run {self.run_id}"
