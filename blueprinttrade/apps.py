from django.apps import AppConfig

from blueprinttrade import __version__


class BpbiebConfig(AppConfig):
    name = "blueprinttrade"
    label = "blueprinttrade"
    verbose_name = f"Blueprint Bibliotheek v{__version__}"
