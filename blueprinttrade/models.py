"""Modellen — Blueprint Bibliotheek."""

from django.contrib.auth.models import User
from django.db import models
from django.utils.translation import gettext_lazy as _


class General(models.Model):
    """Bestaat alleen om de permissie aan op te hangen; slaat zelf niets op."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = (
            ("basic_access", _("Kan de blueprint-bibliotheek zien en kopieën aanvragen")),
        )


class Locatie(models.Model):
    """Waar een blueprint ligt. Eén keer opzoeken, daarna hergebruiken.

    Een `location_id` kan drie dingen zijn: een NPC-station, een spelers-
    structuur, of het item-id van een container of schip. Dat laatste is via
    ESI niet op te lossen zonder de assets erbij te halen; die vallen terug op
    de hangar-vlag.
    """

    STATION = "station"
    STRUCTUUR = "structuur"
    ANDERS = "anders"

    id = models.BigIntegerField(primary_key=True)
    naam = models.CharField(_("Naam"), max_length=200, blank=True)
    soort = models.CharField(_("Soort"), max_length=16, default=ANDERS)
    bijgewerkt = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Locatie")
        verbose_name_plural = _("Locaties")
        ordering = ["naam"]

    def __str__(self) -> str:
        return self.naam or f"#{self.id}"


class Blueprint(models.Model):
    """Eén blueprint uit de hangar van één character.

    Wordt bijgewerkt op `item_id` en niet weggegooid-en-opnieuw-aangemaakt: aan
    een blueprint kunnen verzoeken hangen, en die mogen niet verdwijnen omdat de
    verversingstaak toevallig langsloopt.
    """

    character = models.ForeignKey(
        "eveonline.EveCharacter", on_delete=models.CASCADE,
        related_name="blueprinttrade_blueprints", verbose_name=_("Eigenaar"),
    )
    item_id = models.BigIntegerField(_("Item-id"), unique=True)
    eve_type = models.ForeignKey(
        "eveuniverse.EveType", on_delete=models.CASCADE,
        related_name="+", verbose_name=_("Blueprint"),
    )
    # ESI: -1 = origineel, -2 = kopie, groter dan 0 = een stapel originelen.
    quantity = models.IntegerField(_("Aantal"), default=-1)
    runs = models.IntegerField(_("Runs"), default=-1)
    material_efficiency = models.PositiveSmallIntegerField(_("ME"), default=0)
    time_efficiency = models.PositiveSmallIntegerField(_("TE"), default=0)
    location_flag = models.CharField(_("Plek"), max_length=64, blank=True)
    location_id = models.BigIntegerField(_("Locatie-id"), default=0)
    locatie = models.ForeignKey(
        Locatie, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="blueprints", verbose_name=_("Locatie"),
    )
    bijgewerkt = models.DateTimeField(_("Bijgewerkt"), auto_now=True)

    class Meta:
        verbose_name = _("Blueprint")
        verbose_name_plural = _("Blueprints")
        ordering = ["eve_type__name", "-material_efficiency"]
        indexes = [
            models.Index(fields=["eve_type"]),
            models.Index(fields=["character"]),
        ]

    def __str__(self) -> str:
        return f"{self.eve_type.name} ({self.character.character_name})"

    @property
    def is_origineel(self) -> bool:
        """Alleen van een origineel kun je een kopie laten trekken."""
        return self.quantity != -2

    @property
    def runs_label(self) -> str:
        return "∞" if self.runs < 0 else str(self.runs)

    @property
    def soort_label(self) -> str:
        return "BPO" if self.is_origineel else "BPC"

    # De balkjes in de tabel worden afgezet tegen het maximum van het spel —
    # ME gaat tot 10, TE tot 20. Een volle balk betekent dus "helemaal
    # onderzocht"; op 100 schalen zou ME 10 een streepje van niets geven.
    @property
    def me_deel(self) -> int:
        return min(100, round(self.material_efficiency / 10 * 100))

    @property
    def te_deel(self) -> int:
        return min(100, round(self.time_efficiency / 20 * 100))

    @property
    def plek(self) -> str:
        """Waar het ligt, in mensentaal.

        Zonder opgeloste naam valt het terug op de hangar-vlag: "Hangar" zegt
        nog altijd meer dan een kaal item-id van een container.
        """
        if self.locatie and self.locatie.naam:
            return self.locatie.naam
        # Naamloze structuren toch uit elkaar houden. Zonder dit vallen ze
        # allemaal samen onder "Hangar" en lijkt het één plek.
        if self.locatie and self.locatie.soort == Locatie.STRUCTUUR:
            return str(_("Structuur #%(id)s (geen toegang)")) % {"id": self.locatie_id}
        if self.location_flag:
            return self.location_flag.replace("Corp", "Corp ").replace("_", " ")
        return str(_("Onbekende locatie"))


class Verzoek(models.Model):
    """Iemand vraagt de eigenaar om een kopie."""

    OPEN = "open"
    GOEDGEKEURD = "goedgekeurd"
    AFGEWEZEN = "afgewezen"
    GELEVERD = "geleverd"
    INGETROKKEN = "ingetrokken"
    STATUSSEN = [
        (OPEN, _("Open")),
        (GOEDGEKEURD, _("Goedgekeurd")),
        (AFGEWEZEN, _("Afgewezen")),
        (GELEVERD, _("Geleverd")),
        (INGETROKKEN, _("Ingetrokken")),
    ]
    LOPEND = (OPEN, GOEDGEKEURD)

    # De blueprint mag verdwijnen (verkocht, weggegooid) zonder het verzoek mee
    # te slepen, dus SET_NULL. Wat je nodig hebt om het verzoek te lezen staat
    # er los bij: type en eigenaar zijn een momentopname.
    blueprint = models.ForeignKey(
        Blueprint, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="verzoeken", verbose_name=_("Blueprint"),
    )
    eve_type = models.ForeignKey(
        "eveuniverse.EveType", on_delete=models.CASCADE,
        related_name="+", verbose_name=_("Blueprint"),
    )
    eigenaar = models.ForeignKey(
        "eveonline.EveCharacter", on_delete=models.CASCADE,
        related_name="blueprinttrade_verzoeken", verbose_name=_("Eigenaar"),
    )
    aanvrager = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name="blueprinttrade_verzoeken", verbose_name=_("Aanvrager"),
    )
    aantal = models.PositiveIntegerField(_("Aantal kopieën"), default=1)
    runs = models.PositiveIntegerField(_("Runs per kopie"), default=1)
    notitie = models.TextField(_("Toelichting"), blank=True)
    reactie = models.TextField(_("Reactie van de eigenaar"), blank=True)
    status = models.CharField(_("Status"), max_length=16, choices=STATUSSEN, default=OPEN)
    aangemaakt = models.DateTimeField(_("Aangevraagd"), auto_now_add=True)
    afgehandeld = models.DateTimeField(_("Afgehandeld"), null=True, blank=True)

    class Meta:
        verbose_name = _("Verzoek")
        verbose_name_plural = _("Verzoeken")
        ordering = ["-aangemaakt"]

    def __str__(self) -> str:
        return f"{self.eve_type.name} → {self.aanvrager}"

    @property
    def is_lopend(self) -> bool:
        return self.status in self.LOPEND

    def mag_afhandelen(self, user) -> bool:
        """Alleen de eigenaar van de blueprint beslist over een verzoek."""
        return getattr(self.eigenaar.character_ownership, "user_id", None) == user.pk

    @property
    def eigenaar_user(self):
        """De AA-gebruiker achter het eigenaar-character, of None."""
        try:
            return self.eigenaar.character_ownership.user
        except Exception:  # noqa: BLE001 — character zonder eigenaar
            return None


class Instellingen(models.Model):
    """Eén rij met de instellingen van de plugin."""

    discord_webhook = models.URLField(
        _("Discord-webhook"), blank=True, max_length=500,
        help_text=_("Kanaal → Integraties → Webhooks. Leeg = geen Discord-meldingen."),
    )
    toon_kopieen = models.BooleanField(
        _("Kopieën ook tonen"), default=False,
        help_text=_("Uit: alleen originelen in de bibliotheek. Van een kopie kun je "
                    "toch geen kopie laten trekken."),
    )

    class Meta:
        verbose_name = _("Instellingen")
        verbose_name_plural = _("Instellingen")

    def __str__(self) -> str:
        return str(_("Instellingen"))

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "Instellingen":
        instelling, _aangemaakt = cls.objects.get_or_create(pk=1)
        return instelling
