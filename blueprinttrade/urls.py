"""App URLs — Blueprint Bibliotheek."""

from django.urls import path

from blueprinttrade import views

app_name = "blueprinttrade"

urlpatterns = [
    path("", views.bibliotheek, name="index"),
    path("bibliotheek/", views.bibliotheek, name="bibliotheek"),
    path("mijn/", views.mijn, name="mijn"),
    path("verzoeken/", views.verzoeken, name="verzoeken"),
    path("aanvragen/<int:blueprint_id>/", views.aanvragen, name="aanvragen"),
    # Intrekken vóór de algemene actie-route: anders vangt <str:actie> hem op
    # en komt je eigen aanvraag terugtrekken bij de eigenaar-afhandeling terecht.
    path("verzoek/<int:verzoek_id>/intrekken/", views.intrekken, name="intrekken"),
    path("verzoek/<int:verzoek_id>/<str:actie>/", views.afhandelen, name="afhandelen"),
    path("verversen/", views.verversen, name="verversen"),
    path("koppelen/", views.koppelen, name="koppelen"),
]
