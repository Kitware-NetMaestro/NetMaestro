from __future__ import annotations

from django.core.validators import RegexValidator
from django.db import models


class NetworkTopology(models.Model):
    """A fluid-flow WAN topology: its switches and the directed links between them.

    `switches` and `links` hold the shapes of `net_maestro.core.topology.Switch` and
    `Link`, with rates in gigabits. The YAML file the model reads is written from
    them for each run.
    """

    # The name appears in URLs, so it is limited to what the `slug` converter accepts.
    name = models.CharField(
        max_length=200,
        unique=True,
        validators=[RegexValidator(r"^[-a-zA-Z0-9_]+$")],
    )
    switches = models.JSONField(default=list)
    links = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.name
