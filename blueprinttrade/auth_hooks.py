"""Hook into Alliance Auth — Blueprint Bibliotheek.

Eén menu-item; de drie onderdelen zijn tabbladen in de pagina zelf. LET OP bij
uitbreiden: AA bepaalt de identiteit van een menu-item met
`sha256(f"{klasse.__module__}.{klasse.__name__}")`, dus twee hooks die dezelfde
klasse teruggeven worden tot één item samengevouwen.
"""

from django.utils.translation import gettext_lazy as _

from allianceauth import hooks
from allianceauth.services.hooks import MenuItemHook, UrlHook

from blueprinttrade import urls


class BlueprintBiebMenuItem(MenuItemHook):
    def __init__(self):
        MenuItemHook.__init__(
            self,
            _("Blueprints"),
            "fas fa-scroll fa-fw",
            "blueprinttrade:index",
            order=1020,
            navactive=["blueprinttrade:"],
        )

    def render(self, request):
        if not request.user.has_perm("blueprinttrade.basic_access"):
            return ""

        # Badge met wat er op jóu ligt te wachten, zodat een aanvraag niet
        # ongezien blijft tot iemand toevallig de pagina opent.
        try:
            from allianceauth.eveonline.models import EveCharacter

            from blueprinttrade.models import Verzoek

            openstaand = Verzoek.objects.filter(
                status=Verzoek.OPEN,
                eigenaar__in=EveCharacter.objects.filter(
                    character_ownership__user=request.user),
            ).count()
            self.count = openstaand or None
        except Exception:  # noqa: BLE001 — nog niet gemigreerd
            self.count = None

        return MenuItemHook.render(self, request)


@hooks.register("menu_item_hook")
def register_menu():
    return BlueprintBiebMenuItem()


@hooks.register("url_hook")
def register_urls():
    return UrlHook(urls, "blueprinttrade", r"^blueprints/")
