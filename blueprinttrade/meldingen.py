"""Meldingen — AA-notificatie en Discord-webhook.

Allebei optioneel en allebei stil bij een fout: een verzoek moet blijven staan
ook als Discord plat ligt of de notificatie-module iets anders doet dan we
denken.
"""

import logging

import requests

logger = logging.getLogger(__name__)

KLEUR = {"nieuw": 0x00B4D8, "goedgekeurd": 0x3ECF6E, "afgewezen": 0xE05555,
         "geleverd": 0x3ECF6E, "ingetrokken": 0x8A90B0}


def _webhook():
    from .models import Instellingen

    try:
        return Instellingen.load().discord_webhook or ""
    except Exception:  # noqa: BLE001 — nog niet gemigreerd
        return ""


def _discord(titel, tekst, kleur, velden=None):
    url = _webhook()
    if not url:
        return False

    embed = {"title": titel, "description": tekst, "color": kleur}
    if velden:
        embed["fields"] = [{"name": n, "value": v, "inline": True} for n, v in velden]
    try:
        r = requests.post(url, json={"embeds": [embed]}, timeout=8)
        return r.ok
    except Exception as fout:  # noqa: BLE001
        logger.warning("blueprinttrade: Discord-melding faalde: %s", fout)
        return False


def _aa_notify(user, titel, tekst, niveau="info"):
    if not user:
        return
    try:
        from allianceauth.notifications import notify

        notify(user, titel, tekst, niveau)
    except Exception as fout:  # noqa: BLE001
        logger.warning("blueprinttrade: AA-notificatie faalde: %s", fout)


def nieuw_verzoek(verzoek):
    """De eigenaar laten weten dat er een kopie gevraagd wordt."""
    naam = verzoek.eve_type.name
    aanvrager = verzoek.aanvrager.profile.main_character or verzoek.aanvrager
    tekst = (f"{aanvrager} vraagt {verzoek.aantal}× een kopie van **{naam}** "
             f"({verzoek.runs} runs) aan {verzoek.eigenaar.character_name}.")

    _aa_notify(verzoek.eigenaar_user, f"Kopie-aanvraag: {naam}",
               f"{tekst}\n\n{verzoek.notitie}".strip(), "info")
    _discord("Nieuwe kopie-aanvraag", tekst, KLEUR["nieuw"], [
        ("Blueprint", naam),
        ("Eigenaar", verzoek.eigenaar.character_name),
        ("Aanvrager", str(aanvrager)),
    ])


def status_gewijzigd(verzoek):
    """De aanvrager laten weten wat de eigenaar besloten heeft."""
    naam = verzoek.eve_type.name
    label = verzoek.get_status_display()
    tekst = f"Je aanvraag voor **{naam}** bij {verzoek.eigenaar.character_name} is {label.lower()}."
    if verzoek.reactie:
        tekst += f"\n\n{verzoek.reactie}"

    niveau = {"goedgekeurd": "success", "geleverd": "success",
              "afgewezen": "warning"}.get(verzoek.status, "info")
    _aa_notify(verzoek.aanvrager, f"Kopie-aanvraag {label.lower()}: {naam}", tekst, niveau)
    _discord(f"Aanvraag {label.lower()}", tekst,
             KLEUR.get(verzoek.status, KLEUR["nieuw"]), [
                 ("Blueprint", naam),
                 ("Eigenaar", verzoek.eigenaar.character_name),
             ])
