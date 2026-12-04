from __future__ import annotations

from django.db import models


class FFWRunLog(models.Model):
    """One CSV log the FFW model wrote during a run, such as its switch events."""

    run = models.ForeignKey("Run", on_delete=models.CASCADE, related_name="ffw_logs")
    # The traffic config key that named the file, without "_log_path": "switch", "terminal", ...
    kind = models.CharField(max_length=100)
    file_name = models.CharField(max_length=255)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "kind"], name="unique_ffw_log_kind_per_run")
        ]

    def __str__(self) -> str:
        return f"{self.file_name} for Run {self.run_id}"
