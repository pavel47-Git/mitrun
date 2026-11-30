"""
Fichiers statiques en développement : chaque adresse produite par {% static %}
reçoit la date de modification du fichier (?v=1764470967). Dès qu'un CSS ou un JS
est modifié, son adresse change et le navigateur recharge la nouvelle version :
plus besoin de Ctrl + F5 pour voir une modification.
"""

import os

from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage


class VersionedStaticFilesStorage(StaticFilesStorage):
    def url(self, name):
        url = super().url(name)
        path = finders.find(name)
        if not path or isinstance(path, list):
            return url
        try:
            version = int(os.path.getmtime(path))
        except OSError:
            return url
        return f"{url}{'&' if '?' in url else '?'}v={version}"
