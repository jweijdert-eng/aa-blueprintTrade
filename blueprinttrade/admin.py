"""Admin — Blueprint Bibliotheek."""

from django.contrib import admin
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _

from .models import Blueprint, Instellingen, Locatie, Verzoek


@admin.register(Locatie)
class LocatieAdmin(admin.ModelAdmin):
    list_display = ("naam", "id", "soort", "bijgewerkt")
    list_filter = ("soort",)
    search_fields = ("naam",)


@admin.register(Blueprint)
class BlueprintAdmin(admin.ModelAdmin):
    list_display = ("eve_type", "character", "soort", "material_efficiency",
                    "time_efficiency", "runs_label", "bijgewerkt")
    list_filter = ("character", "material_efficiency")
    search_fields = ("eve_type__name", "character__character_name")
    list_select_related = ("eve_type", "character")
    # Alles komt uit ESI; met de hand bijwerken wordt bij de volgende
    # verversing toch overschreven.
    readonly_fields = [f.name for f in Blueprint._meta.fields]

    def has_add_permission(self, request) -> bool:
        return False

    @admin.display(description=_("Soort"), boolean=True)
    def soort(self, obj):
        return obj.is_origineel

    @admin.display(description=_("Runs"))
    def runs_label(self, obj):
        return obj.runs_label


@admin.register(Verzoek)
class VerzoekAdmin(admin.ModelAdmin):
    list_display = ("eve_type", "eigenaar", "aanvrager", "aantal", "runs",
                    "status", "aangemaakt")
    list_filter = ("status", "eigenaar")
    search_fields = ("eve_type__name", "eigenaar__character_name", "aanvrager__username")
    list_select_related = ("eve_type", "eigenaar", "aanvrager")


@admin.register(Instellingen)
class InstellingenAdmin(admin.ModelAdmin):
    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def changelist_view(self, request, extra_context=None):
        """Meteen door naar de enige rij — een lijst van één regel is onzin."""
        return redirect("admin:blueprinttrade_instellingen_change", Instellingen.load().pk)
