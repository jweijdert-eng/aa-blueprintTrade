"""Locatie-ids omzetten naar namen.

Eén keer opzoeken en bewaren: locatienamen veranderen vrijwel nooit, en een
call per blueprint per verversing zou de ESI-foutlimiet opeten.
"""

import logging

from . import esi
from .models import Locatie

logger = logging.getLogger(__name__)

# Een spelersstructuur heeft een id ver boven de stationreeks; NPC-stations
# zitten in de 60-miljoenreeks. Alles daaronder is een item-id: een container
# of een schip, en dat is via ESI niet op te lossen zonder de hele assetslijst.
STATION_MIN = 60_000_000
STATION_MAX = 64_000_000
STRUCTUUR_MIN = 100_000_000


def resolve(location_id, character_id=None) -> Locatie | None:
    """De Locatie bij dit id, desnoods vers opgehaald."""
    if not location_id:
        return None

    bestaand = Locatie.objects.filter(pk=location_id).first()
    # Een eerder mislukte structuurnaam nog eens proberen met het token van
    # déze eigenaar: die mag er waarschijnlijk wél aanmeren.
    if bestaand and (bestaand.naam or bestaand.soort != Locatie.STRUCTUUR or not character_id):
        return bestaand

    if STATION_MIN <= location_id < STATION_MAX:
        soort, naam = Locatie.STATION, esi.station_naam(location_id)
    elif location_id >= STRUCTUUR_MIN:
        soort, naam = Locatie.STRUCTUUR, esi.structuur_naam(location_id, character_id)
    else:
        soort, naam = Locatie.ANDERS, ""

    if not naam:
        logger.info("bpbieb: locatie %s (%s) niet op te lossen", location_id, soort)

    locatie, _nieuw = Locatie.objects.update_or_create(
        pk=location_id, defaults={"naam": naam, "soort": soort})
    return locatie


def resolve_veel(location_ids, character_id=None) -> dict:
    """{id: Locatie} voor een hele lijst, met zo min mogelijk calls."""
    ids = {int(i) for i in location_ids if i}
    bekend = {loc.pk: loc for loc in Locatie.objects.filter(pk__in=ids)}

    # Naamloze structuren opnieuw aanbieden: misschien mag dít character er wel
    # aanmeren terwijl degene die het eerder probeerde 403 kreeg.
    opnieuw = {pk for pk, loc in bekend.items()
               if not loc.naam and loc.soort == Locatie.STRUCTUUR} if character_id else set()

    for location_id in (ids - set(bekend)) | opnieuw:
        locatie = resolve(location_id, character_id)
        if locatie:
            bekend[location_id] = locatie

    return bekend
