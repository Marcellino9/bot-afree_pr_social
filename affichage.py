"""Messages pour l'utilisateur dans Termux ; détails techniques dans bot.log.

Chaque message est une ligne précédée de l'heure, pour suivre le bot :
    14:02:18  ⬇️  Scroll → ❤️  Like n°1

- info()        : phrase simple affichée à l'écran (et notée dans bot.log)
- journal()     : détail technique, seulement dans bot.log
- publication() : une ligne par publication (« Scroll → résultat »)
"""

import logging
import os
import time
from logging.handlers import RotatingFileHandler

import config

FICHIER_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "bot.log")

_log = logging.getLogger("bot_afree")
_log.setLevel(logging.DEBUG)
_log.propagate = False
try:
    # 2 Mo max, puis l'ancien fichier devient bot.log.1 (un seul gardé)
    _fichier = RotatingFileHandler(FICHIER_LOG, maxBytes=2_000_000,
                                   backupCount=1, encoding="utf-8",
                                   delay=True)
    _fichier.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    _log.addHandler(_fichier)
except OSError:
    _log.addHandler(logging.NullHandler())

# Bilan affiché tous les BILAN_TOUS_LES likes
BILAN_TOUS_LES = 10

_debut = time.monotonic()
likes = 0


def _ecrire(texte):
    """Affiche le texte précédé de l'heure ; les lignes suivantes d'un
    message sur plusieurs lignes sont alignées sous la première."""
    heure = time.strftime("%H:%M:%S")
    marge = "\n" + " " * (len(heure) + 2)
    print(f"{heure}  {texte.replace(chr(10), marge)}", flush=True)


def info(message):
    """Message pour l'utilisateur."""
    _log.info(message)
    _ecrire(message)


def journal(message):
    """Détail technique : seulement dans bot.log (sauf AFFICHAGE_DETAILLE)."""
    _log.info(message)
    if getattr(config, "AFFICHAGE_DETAILLE", False):
        _ecrire(f"   {message}")


def journal_exception(message):
    """À appeler dans un « except » : note l'erreur et sa trace complète."""
    _log.exception(message)


def pluriel(nombre, mot):
    return f"{nombre} {mot}{'s' if nombre > 1 else ''}"


def _duree(secondes):
    minutes = int(secondes) // 60
    if minutes < 1:
        return "moins d'une minute"
    if minutes < 60:
        return f"{minutes} min"
    heures, minutes = divmod(minutes, 60)
    return f"{heures} h {minutes:02d} min"


def duree_marche():
    """Secondes depuis le lancement du bot."""
    return time.monotonic() - _debut


def publication(resultat):
    """Une ligne par publication : « ⬇️  Scroll → résultat »."""
    info(f"⬇️  Scroll → {resultat}")


def ajouter_like():
    global likes
    likes += 1
    publication(f"❤️  Like n°{likes}")
    if likes % BILAN_TOUS_LES == 0:
        info(f"📊 {pluriel(likes, 'like')} en "
             f"{_duree(time.monotonic() - _debut)}")


def arret():
    """Message de fin, avec le total de likes."""
    info(f"⏹️  Bot arrêté. {pluriel(likes, 'like')} au total.")
