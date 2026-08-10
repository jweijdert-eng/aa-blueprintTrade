# Blueprint Bibliotheek

Alliance Auth-plugin die de **persoonlijke blueprints** van je leden op één plek verzamelt, zodat
iedereen kan zien wie wat heeft en waar het ligt — en er een kopie van kan aanvragen bij de eigenaar.

## Wat het doet

Drie tabbladen:

- **Bibliotheek** — alle blueprints van alle leden die hun character gekoppeld hebben, **gegroepeerd
  per locatie**, doorzoekbaar op naam en te filteren op eigenaar of locatie. Per regel de ME, TE en
  het aantal runs (∞ voor een origineel), en een knop om een kopie te vragen. Bij je eigen
  blueprints staat er geen knop maar "van jezelf". Kopieën staan er standaard niet bij — van een
  kopie kun je er toch geen laten trekken; aan te zetten in de admin.
- **Mijn blueprints** — wat er van jou in staat en waar, welke van je characters gekoppeld zijn, en
  een knop om nu op te halen in plaats van te wachten op de periodieke taak.
- **Verzoeken** — twee lijsten: wat er aan jou gevraagd is (met goedkeuren, afwijzen en afmelden als
  geleverd) en wat jij zelf gevraagd hebt (met intrekken).

Bij een nieuwe aanvraag krijgt de eigenaar een **AA-notificatie** en gaat er een bericht naar de
**Discord-webhook** als die is ingevuld. Bij goedkeuren of afwijzen krijgt de aanvrager bericht
terug. Het menu-item toont een badge met het aantal aanvragen dat op jou wacht.

## Installeren

```bash
pip install git+https://github.com/jweijdert-eng/aa-blueprintTrade.git
```

In `myauth/settings/local.py`:

```python
INSTALLED_APPS += ["blueprinttrade"]

# Elke drie uur alle gekoppelde characters ophalen.
CELERYBEAT_SCHEDULE["blueprinttrade_ververs_alles"] = {
    "task": "blueprinttrade.tasks.ververs_alles",
    "schedule": 10800,
}
```

Daarna:

```bash
python manage.py migrate blueprinttrade
python manage.py collectstatic --noinput
```

en de webserver plus de Celery-worker herstarten.

## Rechten en scopes

Eén permissie: `blueprinttrade.basic_access` — de bibliotheek zien en kopieën aanvragen. Geef die
aan de state of groep die er bij mag.

| scope | waarvoor | verplicht |
|---|---|---|
| `esi-characters.read_blueprints.v1` | de blueprints zelf | ja |
| `esi-assets.read_assets.v1` | herkennen dat iets in een container of schip ligt, en hoe die heet | nee |
| `esi-universe.read_structures.v1` | de naam van een spelersstructuur | nee |

Alleen de eerste wordt gevraagd bij het koppelen. De andere twee heeft bijna elk account al liggen
van een andere plugin; die worden gebruikt als ze er zijn en anders overgeslagen. Er is geen
director-token nodig — leden koppelen zelf via de knop op *Mijn blueprints*, en wie niet koppelt
staat er simpelweg niet in.

De Discord-webhook stel je in onder *Admin → Blueprint Bibliotheek → Instellingen*, samen met de
schakelaar of kopieën in de bibliotheek meedoen.

## Goed om te weten

- De blueprints staan in de database, niet live uit ESI: je moet erop kunnen zoeken over alle leden
  heen, en dat kan niet met een ESI-call per paginaweergave. De periodieke taak houdt ze bij.
- Rijen worden **bijgewerkt op `item_id`**, niet gewist en opnieuw aangemaakt — aan een blueprint
  kunnen verzoeken hangen. Wat niet meer in ESI zit wordt daarna opgeruimd.
- Een verzoek bewaart het type en de eigenaar los van de blueprint, zodat de geschiedenis leesbaar
  blijft als die blueprint verkocht of verplaatst wordt.
- Alleen de eigenaar van een blueprint kan een verzoek erop afhandelen.
- Een lid **zonder main character** komt niet op de pagina's: Alliance Auth wikkelt elke plugin-URL
  in `main_character_required` en stuurt hem terug naar het dashboard. Dat geldt voor alle plugins,
  niet alleen deze.

### Over locaties

Een `location_id` uit ESI kan drie dingen zijn, en aan het getal alleen zijn ze niet uit elkaar te
houden: een NPC-station, een spelersstructuur, of het item-id van een **container of schip** van het
character zelf. Die laatste twee zitten in hetzelfde bereik, en `/universe/structures/` op een
container geeft 403 — wat eruitziet als een toegangsprobleem terwijl er niets aan de hand is.

Daarom beslist de assetslijst: staat het id daarin, dan is het een spullenbak. De naam komt uit
`assets/names` (wat de speler hem zelf gaf, anders de typenaam) en de keten wordt omhoog gelopen tot
buiten de assets — dat is het station of de structuur eronder. Dat levert labels op als
*Jita IV - Moon 4 - Caldari Navy Assembly Plant — Hel Super Project*.

Lukt een structuurnaam niet, dan geeft ESI werkelijk 403 en mag dat character er niet aanmeren. Die
krijgt zijn id als label, zodat verschillende structuren niet onder één kopje samenvallen. Bij een
volgende verversing wordt het opnieuw geprobeerd, dus zodra de rechten terug zijn verschijnt de naam
vanzelf.
