"""Views — Blueprint Bibliotheek."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Case, Count, IntegerField, Max, Value, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from esi.decorators import token_required

from . import __version__, esi, meldingen
from .models import Blueprint, Instellingen, Locatie, Verzoek
from .tasks import ververs_character


def _basis(request, actief):
    """Wat elke pagina nodig heeft: welk tabblad, en hoeveel er op je wacht."""
    mijn_chars = esi.characters(request.user)
    ids = [c.character_id for c in mijn_chars]

    return {
        "actief": actief,
        # Hangt achter de stylesheet-URL, anders blijft de browser na een
        # nieuwe versie de oude CSS gebruiken.
        "versie": __version__,
        "mijn_characters": mijn_chars,
        "heeft_token": bool([c for c in ids if esi.token_for(c)]),
        # Badge op het tabblad: aanvragen die op jóu wachten.
        "te_doen": Verzoek.objects.filter(
            eigenaar__character_id__in=ids, status=Verzoek.OPEN).count(),
    }


@login_required
@permission_required("blueprinttrade.basic_access")
def bibliotheek(request) -> HttpResponse:
    """Alle blueprints van alle leden, doorzoekbaar."""
    instellingen = Instellingen.load()
    zoek = (request.GET.get("q") or "").strip()
    eigenaar = (request.GET.get("eigenaar") or "").strip()
    locatie = (request.GET.get("locatie") or "").strip()

    # Sorteren op locatie zodat `regroup` in de template kopjes kan maken.
    # Drie sleutels, in deze volgorde en niet anders:
    #   1. naamloze locaties achteraan — anders begint de pagina met wat je
    #      juist níet kunt thuisbrengen;
    #   2. de naam;
    #   3. het locatie-id, want álle naamloze structuren delen dezelfde lege
    #      naam. Zonder dit staan ze door elkaar, en omdat `regroup` alleen
    #      opeenvolgende rijen samenneemt krijgt dezelfde structuur dan om de
    #      haverklap een nieuw kopje.
    qs = (Blueprint.objects
          .select_related("eve_type", "character", "locatie")
          .annotate(naamloos=Case(When(locatie__naam="", then=Value(1)),
                                  When(locatie__isnull=True, then=Value(1)),
                                  default=Value(0), output_field=IntegerField()))
          .order_by("naamloos", "locatie__naam", "locatie_id",
                    "eve_type__name", "-material_efficiency", "-time_efficiency"))
    if not instellingen.toon_kopieen:
        qs = qs.exclude(quantity=-2)
    if zoek:
        qs = qs.filter(eve_type__name__icontains=zoek)
    if eigenaar:
        qs = qs.filter(character__character_id=eigenaar)
    if locatie:
        qs = qs.filter(locatie__pk=locatie)

    # Verzoeken die ik zelf al lopen heb, zodat de knop kan omschakelen naar
    # "al aangevraagd" in plaats van dat je er twee stuurt.
    lopend = set(Verzoek.objects
                 .filter(aanvrager=request.user, status__in=Verzoek.LOPEND)
                 .values_list("blueprint_id", flat=True))

    ctx = _basis(request, "bibliotheek")
    ctx.update({
        "blueprints": qs[:500],
        # Op je eigen blueprints hoort geen knop te staan. Hem tonen en de
        # aanvraag dan weigeren met "die is van jezelf" is geen foutmelding
        # maar een knop die nooit had moeten bestaan.
        "eigen_ids": {c.character_id for c in ctx["mijn_characters"]},
        "aantal": qs.count(),
        "zoek": zoek,
        "gekozen_eigenaar": eigenaar,
        "gekozen_locatie": locatie,
        "locaties": (Locatie.objects
                     .filter(blueprints__isnull=False)
                     .annotate(n=Count("blueprints"))
                     .order_by("naam")
                     .distinct()),
        "eigenaren": (Blueprint.objects
                      .values("character__character_id", "character__character_name")
                      .annotate(n=Count("id"))
                      .order_by("character__character_name")),
        # Uit dezelfde queryset als de lijst. Over álles tellen gaf "23
        # blueprints · 63 verschillende soorten", en dat leest als een fout.
        "soorten": qs.values("eve_type").distinct().count(),
        "lopend": lopend,
        "toont_kopieen": instellingen.toon_kopieen,
    })
    return render(request, "blueprinttrade/bibliotheek.html", ctx)


@login_required
@permission_required("blueprinttrade.basic_access")
def mijn(request) -> HttpResponse:
    """Je eigen blueprints, en de knop om te koppelen of te verversen."""
    ids = [c.character_id for c in esi.characters(request.user)]
    qs = (Blueprint.objects
          .filter(character__character_id__in=ids)
          .select_related("eve_type", "character")
          .order_by("character__character_name", "eve_type__name"))

    ctx = _basis(request, "mijn")
    ctx.update({
        "blueprints": qs,
        "aantal": qs.count(),
        "laatst": qs.aggregate(t=Max("bijgewerkt"))["t"],
        # Per character of er een token ligt: anders zie je een lege lijst en
        # weet je niet of dat "geen blueprints" of "niet gekoppeld" betekent.
        "per_character": [
            {"character": c,
             "gekoppeld": bool(esi.token_for(c.character_id)),
             "aantal": qs.filter(character__character_id=c.character_id).count()}
            for c in esi.characters(request.user)
        ],
    })
    return render(request, "blueprinttrade/mijn.html", ctx)


@login_required
@permission_required("blueprinttrade.basic_access")
def verzoeken(request) -> HttpResponse:
    """Twee lijsten: wat jij vroeg, en wat er aan jou gevraagd is."""
    ids = [c.character_id for c in esi.characters(request.user)]

    ctx = _basis(request, "verzoeken")
    ctx.update({
        "aan_mij": (Verzoek.objects
                    .filter(eigenaar__character_id__in=ids)
                    .select_related("eve_type", "eigenaar", "aanvrager")),
        "door_mij": (Verzoek.objects
                     .filter(aanvrager=request.user)
                     .select_related("eve_type", "eigenaar")),
    })
    return render(request, "blueprinttrade/verzoeken.html", ctx)


@login_required
@permission_required("blueprinttrade.basic_access")
@require_POST
def aanvragen(request, blueprint_id: int) -> HttpResponse:
    """Een kopie aanvragen bij de eigenaar."""
    blueprint = get_object_or_404(
        Blueprint.objects.select_related("eve_type", "character"), pk=blueprint_id)

    if not blueprint.is_origineel:
        messages.error(request, _("Van een kopie kun je geen kopie laten trekken."))
        return redirect("blueprinttrade:bibliotheek")

    if blueprint.character.character_id in [c.character_id for c in esi.characters(request.user)]:
        messages.info(request, _("Die is van jezelf."))
        return redirect("blueprinttrade:bibliotheek")

    if Verzoek.objects.filter(blueprint=blueprint, aanvrager=request.user,
                              status__in=Verzoek.LOPEND).exists():
        messages.info(request, _("Je hebt hier al een aanvraag voor lopen."))
        return redirect("blueprinttrade:verzoeken")

    verzoek = Verzoek.objects.create(
        blueprint=blueprint,
        eve_type=blueprint.eve_type,
        eigenaar=blueprint.character,
        aanvrager=request.user,
        aantal=max(1, min(int(request.POST.get("aantal") or 1), 100)),
        runs=max(1, min(int(request.POST.get("runs") or 1), 10_000)),
        notitie=(request.POST.get("notitie") or "").strip()[:2000],
    )
    meldingen.nieuw_verzoek(verzoek)
    messages.success(request, _("Aanvraag verstuurd naar %(naam)s.")
                     % {"naam": blueprint.character.character_name})
    return redirect("blueprinttrade:verzoeken")


@login_required
@permission_required("blueprinttrade.basic_access")
@require_POST
def afhandelen(request, verzoek_id: int, actie: str) -> HttpResponse:
    """Goedkeuren, afwijzen of afmelden — alleen door de eigenaar."""
    verzoek = get_object_or_404(
        Verzoek.objects.select_related("eve_type", "eigenaar", "aanvrager"), pk=verzoek_id)
    toegestaan = {"goedkeuren": Verzoek.GOEDGEKEURD,
                  "afwijzen": Verzoek.AFGEWEZEN,
                  "geleverd": Verzoek.GELEVERD}

    if actie not in toegestaan or not verzoek.mag_afhandelen(request.user):
        messages.error(request, _("Dat mag je niet."))
        return redirect("blueprinttrade:verzoeken")

    verzoek.status = toegestaan[actie]
    verzoek.reactie = (request.POST.get("reactie") or "").strip()[:2000]
    verzoek.afgehandeld = timezone.now()
    verzoek.save()
    meldingen.status_gewijzigd(verzoek)
    messages.success(request, _("Aanvraag %(status)s.") % {"status": verzoek.get_status_display().lower()})
    return redirect("blueprinttrade:verzoeken")


@login_required
@permission_required("blueprinttrade.basic_access")
@require_POST
def intrekken(request, verzoek_id: int) -> HttpResponse:
    """Je eigen aanvraag terugtrekken."""
    verzoek = get_object_or_404(Verzoek, pk=verzoek_id, aanvrager=request.user)
    if verzoek.is_lopend:
        verzoek.status = Verzoek.INGETROKKEN
        verzoek.afgehandeld = timezone.now()
        verzoek.save()
    return redirect("blueprinttrade:verzoeken")


@login_required
@permission_required("blueprinttrade.basic_access")
@require_POST
def verversen(request) -> HttpResponse:
    """Nu ophalen in plaats van wachten op de periodieke taak."""
    aantal = 0
    for character in esi.characters(request.user):
        if esi.token_for(character.character_id):
            ververs_character(character.character_id)   # direct, niet via de queue
            aantal += 1

    if aantal:
        messages.success(request, _("%(n)s character(s) opnieuw opgehaald.") % {"n": aantal})
    else:
        messages.warning(request, _("Nog geen enkel character gekoppeld."))
    return redirect("blueprinttrade:mijn")


@login_required
@permission_required("blueprinttrade.basic_access")
@token_required(scopes=[esi.SCOPE])
def koppelen(request, token) -> HttpResponse:
    """Character koppelen zodat we z'n blueprints mogen lezen."""
    ververs_character(token.character_id)
    messages.success(request, _("%(naam)s is gekoppeld en opgehaald.")
                     % {"naam": token.character_name})
    return redirect("blueprinttrade:mijn")
