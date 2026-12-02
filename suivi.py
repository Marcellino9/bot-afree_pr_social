"""Suivi à distance : le bot donne de ses nouvelles au serveur d'abonnements.

Envoie l'état (marche, pause, arret), le nombre de likes et la durée depuis
le lancement : toutes les 5 minutes, et tout de suite quand l'état change.
Les envois se font en arrière-plan : sans Internet, le bot continue de liker
normalement.
"""

import json
import threading
import urllib.request

import affichage
import config
from affichage import journal

INTERVALLE = 300  # secondes entre deux nouvelles quand rien ne change
TIMEOUT = 10

_verrou = threading.Lock()
_reveil = threading.Event()
_token = None
_etat = None  # (état, détail) ; None tant que le bot n'a rien signalé
_fil = None


def _envoyer(token, etat, detail, timeout=TIMEOUT):
    requete = urllib.request.Request(
        config.SERVEUR_LICENCE.rstrip("/") + "/api/suivi",
        data=json.dumps({
            "token": token, "etat": etat, "detail": detail,
            "likes": affichage.likes,
            "duree": int(affichage.duree_marche()),
        }).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(requete, timeout=timeout):
            pass
    except (OSError, ValueError) as e:
        journal(f"Suivi : envoi impossible ({e})")


def _boucle():
    while True:
        _reveil.wait(INTERVALLE)
        _reveil.clear()
        with _verrou:
            token, etat = _token, _etat
        if token and etat:
            _envoyer(token, *etat)


def demarrer(token):
    """À appeler une fois l'abonnement vérifié."""
    global _token, _fil
    with _verrou:
        _token = token
    if _fil is None:
        _fil = threading.Thread(target=_boucle, daemon=True)
        _fil.start()


def signaler(etat, detail=""):
    """Nouvel état du bot ; envoyé tout de suite s'il a changé."""
    global _etat
    with _verrou:
        if _etat == (etat, detail):
            return
        _etat = (etat, detail)
    _reveil.set()


def arreter(detail=""):
    """Le bot s'arrête : prévient le serveur avant de quitter (sans
    attendre plus de quelques secondes)."""
    global _etat
    with _verrou:
        token = _token
        _etat = ("arret", detail)
    if token:
        _envoyer(token, "arret", detail, timeout=5)
