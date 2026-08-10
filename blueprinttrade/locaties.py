"""Locatie-ids omzetten naar namen.

Drie soorten `location_id` komen voorbij, en ze zijn niet aan het getal alleen
uit elkaar te houden:

- een **NPC-station** (60.000.000-reeks);
- een **spelersstructuur**;
- het **item-id van een container of schip** van het character zelf.

Die laatste twee zitten in hetzelfde bereik. Ze op het getal uit elkaar houden
kan dus niet — dat leverde `/universe/structures/` op een container op, en
daar geeft ESI 403 op. De assetslijst van het character beslist: staat het id
daarin, dan is het een spullenbak en geen locatie.

Eén keer opzoeken en bewaren: locatienamen veranderen vrijwel nooit, en een
call per blueprint per verversing zou de ESI-foutlimiet opeten.
"""

import logging

from . import esi
from .models import Locatie

logger = logging.getLogger(__name__)

STATION_MIN = 60_000_000
STATION_MAX = 64_000_000

# Een container in een container in een hangar: ergens moet de keten stoppen,
# ook als ESI onverhoopt naar zichzelf zou wijzen.
MAX_DIEPTE = 5


def _station_of_structuur(location_id, character_id):
    """Naam van het station of de structuur waar het uiteindelijk staat."""
    if STATION_MIN <= location_id < STATION_MAX:
        return Locatie.STATION, esi.station_naam(location_id)
    return Locatie.STRUCTUUR, esi.structuur_naam(location_id, character_id)


def _typenaam(type_id):
    from eveuniverse.models import EveType

    try:
        return EveType.objects.get(id=type_id).name
    except Exception:  # noqa: BLE001
        return ""


def resolve_veel(location_ids, character_id=None) -> dict:
    """{id: Locatie} voor een hele lijst, met zo min mogelijk calls."""
    ids = {int(i) for i in location_ids if i}
    if not ids:
        return {}

    bekend = {loc.pk: loc for loc in Locatie.objects.filter(pk__in=ids)}
    # Wat eerder niet lukte nog eens proberen: misschien mag dít character wél
    # aanmeren, of hebben we nu de assets-scope om een container te herkennen.
    opnieuw = {pk for pk, loc in bekend.items() if not loc.naam} if character_id else set()
    todo = (ids - set(bekend)) | opnieuw
    if not todo:
        return bekend

    # De assets één keer ophalen; daar hangt alles van af.
    index = {}
    if character_id:
        rijen = esi.assets(character_id)
        if rijen is None:
            logger.info("blueprinttrade: geen assets-scope voor %s, containers blijven naamloos",
                        character_id)
        else:
            index = {int(r["item_id"]): r for r in rijen}

    containers = {i for i in todo if i in index}
    namen = esi.asset_namen(character_id, containers) if containers else {}

    for location_id in todo:
        asset = index.get(location_id)

        if asset is None:
            soort, naam = _station_of_structuur(location_id, character_id)
        else:
            # Omhoog lopen tot we buiten de assets komen: dát is het station of
            # de structuur waar de container in staat.
            soort = Locatie.ANDERS
            eigen = namen.get(location_id) or _typenaam(asset.get("type_id")) or "Container"
            ouder_id, diepte = asset.get("location_id"), 0
            while ouder_id in index and diepte < MAX_DIEPTE:
                ouder_id = index[ouder_id].get("location_id")
                diepte += 1
            _s, ouder_naam = (_station_of_structuur(int(ouder_id), character_id)
                              if ouder_id else (None, ""))
            naam = f"{ouder_naam} — {eigen}" if ouder_naam else eigen

        if not naam:
            logger.info("blueprinttrade: locatie %s (%s) niet op te lossen", location_id, soort)

        locatie, _nieuw = Locatie.objects.update_or_create(
            pk=location_id, defaults={"naam": naam, "soort": soort})
        bekend[location_id] = locatie

    return bekend


def resolve(location_id, character_id=None) -> Locatie | None:
    """De Locatie bij één id."""
    if not location_id:
        return None
    return resolve_veel([location_id], character_id).get(int(location_id))
