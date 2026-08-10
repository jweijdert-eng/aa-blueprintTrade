# Blueprint Bibliotheek

Alliance Auth-plugin die de **persoonlijke blueprints** van je leden op één plek verzamelt, zodat
iedereen kan zien wie wat heeft — en er een kopie van kan aanvragen bij de eigenaar.

## Wat het doet

Drie tabbladen:

- **Bibliotheek** — alle blueprints van alle leden die hun character gekoppeld hebben, doorzoekbaar
  op naam en te filteren op eigenaar. Per regel de ME, TE en het aantal runs, en een knop om een
  kopie te vragen. Kopieën staan er standaard niet bij (van een kopie kun je er toch geen trekken);
  aan te zetten in de admin.
- **Mijn blueprints** — wat er van jou in staat, welke van je characters gekoppeld zijn, en een knop
  om nu op te halen in plaats van te wachten op de periodieke taak.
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

Eén permissie: `blueprinttrade.basic_access` — de bibliotheek zien en kopieën aanvragen. Geef die aan de
state of groep die er bij mag.

Eén scope: `esi-characters.read_blueprints.v1`. Leden koppelen zelf via de knop op *Mijn blueprints*;
er is geen director-token nodig. Wie niet koppelt staat er simpelweg niet in.

De Discord-webhook stel je in onder *Admin → Blueprint Bibliotheek → Instellingen*.

## Goed om te weten

- De blueprints staan in de database, niet live uit ESI: je moet erop kunnen zoeken over alle leden
  heen, en dat kan niet met een ESI-call per paginaweergave. De periodieke taak houdt ze bij.
- Rijen worden **bijgewerkt op `item_id`**, niet gewist en opnieuw aangemaakt — aan een blueprint
  kunnen verzoeken hangen. Wat niet meer in ESI zit wordt daarna opgeruimd.
- Een verzoek bewaart het type en de eigenaar los van de blueprint, zodat de geschiedenis leesbaar
  blijft als die blueprint verkocht of verplaatst wordt.
- Alleen de eigenaar van een blueprint kan een verzoek erop afhandelen.
