from django.apps import AppConfig

from bpbieb import __version__


class BpbiebConfig(AppConfig):
    name = "bpbieb"
    label = "bpbieb"
    verbose_name = f"Blueprint Bibliotheek v{__version__}"
