"""ESI-laag — Blueprint Bibliotheek.

Platte `requests` in plaats van de swagger-client, zelfde patroon als
aa-CharacterInfo en aa-corp-hauling.
"""

import logging
import time

import requests

logger = logging.getLogger(__name__)

ESI = "https://esi.evetech.net/latest"
UA = {"User-Agent": "aa-bpbieb (Alliance Auth plugin; maintainer: Dutch Legions)"}

SCOPE = "esi-characters.read_blueprints.v1"
# Niet gevraagd bij het koppelen: structuurnamen zijn mooi meegenomen, maar een
# herkoppeling afdwingen is het niet waard. Bijna elk account heeft dit token al
# van een andere plugin liggen — dan gebruiken we dat.
STRUCTURES_SCOPE = "esi-universe.read_structures.v1"

RETRY_STATUS = {420, 429, 500, 502, 503, 504}
MAX_TRIES = 4

_session = requests.Session()
_session.mount("https://", requests.adapters.HTTPAdapter(
    pool_connections=8, pool_maxsize=8, max_retries=0,
))


def _request(path, token, params=None):
    """Eén ESI-call met backoff. Geeft (data, headers) of (None, {})."""
    headers = {**UA, "Authorization": f"Bearer {token}"}
    for poging in range(1, MAX_TRIES + 1):
        try:
            r = _session.get(f"{ESI}{path}", headers=headers,
                             params={"datasource": "tranquility", **(params or {})},
                             timeout=20)
        except requests.RequestException as exc:
            logger.info("bpbieb: %s mislukt (poging %s): %s", path, poging, exc)
            time.sleep(min(2 ** poging * 0.25, 4))
            continue

        if r.status_code == 200:
            resterend = r.headers.get("X-Esi-Error-Limit-Remain")
            if resterend is not None and int(resterend) < 10:
                wachten = int(r.headers.get("X-Esi-Error-Limit-Reset", 5))
                logger.warning("bpbieb: ESI-foutlimiet bijna op (%s over) — %ss wachten",
                               resterend, wachten)
                time.sleep(min(wachten, 10))
            try:
                return r.json(), r.headers
            except ValueError:
                return None, r.headers

        if r.status_code in RETRY_STATUS and poging < MAX_TRIES:
            time.sleep(int(r.headers.get("Retry-After", 0)) or min(2 ** poging * 0.5, 8))
            continue

        logger.info("bpbieb: %s gaf %s", path, r.status_code)
        return None, r.headers
    return None, {}


def token_for(character_id):
    """Een geldig blueprint-token van dít character, of None."""
    from esi.models import Token

    for token in (Token.objects
                  .filter(character_id=character_id, scopes__name=SCOPE)
                  .order_by("-created")):
        try:
            return token.valid_access_token()
        except Exception:  # noqa: BLE001 — verlopen of ingetrokken
            continue
    return None


def gekoppelde_character_ids():
    """Alle character-ids waarvoor iemand een blueprint-token heeft afgegeven."""
    from esi.models import Token

    return sorted({
        cid for cid in Token.objects.filter(scopes__name=SCOPE)
        .values_list("character_id", flat=True)
    })


def blueprints(character_id):
    """Alle blueprints van dit character, over alle pagina's heen.

    **Op X-Pages stoppen, niet op de lengte van een blok.** ESI vult een pagina
    niet altijd helemaal; met de lengte als stopteken verlies je stilzwijgend de
    rest. Die les komt uit aa-CharacterInfo, waar assets 999 regels op pagina 1
    van 3 gaven.
    """
    token = token_for(character_id)
    if not token:
        return None                                  # niet gekoppeld: geen lege lijst

    pad = f"/characters/{character_id}/blueprints/"
    eerste, headers = _request(pad, token, {"page": 1})
    if eerste is None:
        return None

    rijen = list(eerste)
    try:
        paginas = int(headers.get("X-Pages") or 1)
    except (TypeError, ValueError):
        paginas = 1

    for p in range(2, min(paginas, 20) + 1):
        blok, _h = _request(pad, token, {"page": p})
        if not blok:
            break
        rijen.extend(blok)

    return rijen


def _publiek(path):
    """Een call zonder token, voor wat iedereen mag zien."""
    try:
        r = _session.get(f"{ESI}{path}", headers=UA,
                         params={"datasource": "tranquility"}, timeout=20)
        return r.json() if r.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def station_naam(station_id):
    """Naam van een NPC-station. Publiek, geen token nodig."""
    data = _publiek(f"/universe/stations/{station_id}/")
    return (data or {}).get("name") or ""


def structuur_naam(structure_id, character_id=None):
    """Naam van een spelersstructuur.

    Vereist een token met de structures-scope én dockingrechten. Het token van
    de eigenaar van de blueprint eerst: die heeft er spullen liggen, dus die
    mag er vrijwel zeker aanmeren. Een willekeurig ander token krijgt van ESI
    een 403 op een structuur waar dat character niets te zoeken heeft.

    Lukt het met geen enkel token, dan blijft de naam leeg. Dat is geen fout
    maar een feit over die structuur.
    """
    from esi.models import Token

    tokens = list(Token.objects.filter(scopes__name=STRUCTURES_SCOPE,
                                       character_id=character_id)) if character_id else []
    tokens += list(Token.objects.filter(scopes__name=STRUCTURES_SCOPE)
                   .exclude(character_id=character_id or 0)
                   .order_by("-created")[:10])

    for token in tokens:
        try:
            toegang = token.valid_access_token()
        except Exception:  # noqa: BLE001
            continue
        data, _headers = _request(f"/universe/structures/{structure_id}/", toegang)
        if data:
            return data.get("name") or ""
    return ""


def characters(user):
    """De EveCharacters van een gebruiker, main eerst."""
    from allianceauth.eveonline.models import EveCharacter

    qs = list(EveCharacter.objects.filter(character_ownership__user=user))
    main = getattr(getattr(user, "profile", None), "main_character", None)
    if main:
        qs.sort(key=lambda c: c.character_id != main.character_id)
    return qs
