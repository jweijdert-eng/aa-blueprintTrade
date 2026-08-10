"""Celery-taken — Blueprint Bibliotheek."""

import logging

from celery import shared_task

from . import locaties
from .esi import blueprints, gekoppelde_character_ids
from .models import Blueprint

logger = logging.getLogger(__name__)


def _eve_type(type_id):
    """EveType uit eveuniverse, desnoods vers ophalen bij ESI."""
    from eveuniverse.models import EveType

    try:
        return EveType.objects.get(id=type_id)
    except EveType.DoesNotExist:
        obj, _aangemaakt = EveType.objects.get_or_create_esi(id=type_id)
        return obj


@shared_task
def ververs_character(character_id):
    """Haalt de blueprints van één character op en zet ze in de database.

    Bijwerken op `item_id` in plaats van wissen-en-opnieuw-vullen: aan een
    blueprint kunnen verzoeken hangen. Wat er niet meer bij zit wordt daarna
    opgeruimd — dat is verkocht of verplaatst.
    """
    from allianceauth.eveonline.models import EveCharacter

    rijen = blueprints(character_id)
    if rijen is None:
        logger.info("blueprinttrade: geen (geldig) token voor %s", character_id)
        return 0

    try:
        character = EveCharacter.objects.get(character_id=character_id)
    except EveCharacter.DoesNotExist:
        logger.info("blueprinttrade: character %s staat niet in AA", character_id)
        return 0

    # Locaties in één keer vooraf: dezelfde hangar komt bij tientallen
    # blueprints terug, en per rij opzoeken zou dat allemaal losse calls maken.
    bekende_locaties = locaties.resolve_veel(
        (r.get("location_id") for r in rijen), character_id)

    gezien = []
    for rij in rijen:
        try:
            eve_type = _eve_type(rij["type_id"])
        except Exception as fout:  # noqa: BLE001 — één rot type mag de rest niet slopen
            logger.warning("blueprinttrade: type %s niet op te halen: %s", rij.get("type_id"), fout)
            continue

        Blueprint.objects.update_or_create(
            item_id=rij["item_id"],
            defaults={
                "character": character,
                "eve_type": eve_type,
                "quantity": rij.get("quantity", -1),
                "runs": rij.get("runs", -1),
                "material_efficiency": rij.get("material_efficiency", 0),
                "time_efficiency": rij.get("time_efficiency", 0),
                "location_flag": rij.get("location_flag", "") or "",
                "location_id": rij.get("location_id", 0) or 0,
                "locatie": bekende_locaties.get(rij.get("location_id")),
            },
        )
        gezien.append(rij["item_id"])

    verdwenen = (Blueprint.objects
                 .filter(character=character)
                 .exclude(item_id__in=gezien)
                 .delete())
    logger.info("blueprinttrade: %s → %s blueprints (%s verdwenen)",
                character.character_name, len(gezien), verdwenen[0])
    return len(gezien)


@shared_task
def ververs_alles():
    """Alle gekoppelde characters langslopen. Hangt aan Celery beat."""
    ids = gekoppelde_character_ids()
    logger.info("blueprinttrade: %s gekoppelde characters verversen", len(ids))
    for character_id in ids:
        ververs_character.delay(character_id)
    return len(ids)
