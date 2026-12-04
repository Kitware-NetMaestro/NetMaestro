from __future__ import annotations

from django.contrib import admin

from net_maestro.core.models import FFWRunLog


@admin.register(FFWRunLog)
class FFWRunLogAdmin(admin.ModelAdmin):
    list_display = ("id", "run", "kind", "file_name", "created_at", "updated_at")
    list_filter = ("kind",)
    readonly_fields = ("created_at", "updated_at")
