"""Messages pour l'utilisateur dans Termux ; détails techniques dans bot.log.

- info()    : phrase simple affichée à l'écran (et notée dans bot.log)
- journal() : détail technique, seulement dans bot.log
- statut()  : ligne « ❤️ 127 likes · en marche depuis 1 h 12 min », mise
              à jour sur place au lieu d'ajouter une ligne par publication
"""

import logging
import os
import sys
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

_EFFACER_LIGNE = "\r\033[K"
_TERMINAL = sys.stdout.isatty()
_debut = time.monotonic()
_statut_affiche = False  # la ligne de statut est actuellement à l'écran
_statut_actif = False    # le bot tourne : on réaffiche le statut après un message
likes = 0


def _ecrire(texte):
    global _statut_affiche
    if _statut_affiche:
        sys.stdout.write(_EFFACER_LIGNE)
        _statut_affiche = False
    print(texte, flush=True)


def info(message):
    """Message pour l'utilisateur."""
    _log.info(message)
    _ecrire(message)
    if _statut_actif:
        statut()


def journal(message):
    """Détail technique : seulement dans bot.log (sauf AFFICHAGE_DETAILLE)."""
    _log.info(message)
    if getattr(config, "AFFICHAGE_DETAILLE", False):
        _ecrire(f"   {message}")
        if _statut_actif:
            statut()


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


def statut():
    """Affiche (ou met à jour) la ligne de statut."""
    global _statut_affiche, _statut_actif
    _statut_actif = True
    if not _TERMINAL:
        return
    texte = (f"❤️ {pluriel(likes, 'like')} · en marche depuis "
             f"{_duree(time.monotonic() - _debut)}")
    sys.stdout.write(_EFFACER_LIGNE + texte)
    sys.stdout.flush()
    _statut_affiche = True


def ajouter_like():
    global likes
    likes += 1
    _log.info(f"Like n°{likes}")
    statut()


def arret():
    """Message de fin, avec le total de likes."""
    global _statut_actif
    _statut_actif = False
    info(f"⏹️  Bot arrêté. {pluriel(likes, 'like')} au total.")
