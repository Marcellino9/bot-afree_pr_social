"""Vérification de l'abonnement auprès du serveur (sans dépendance externe)."""

import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

import config
from affichage import info, journal

FICHIER_TOKEN = os.path.join(os.path.expanduser("~"), ".bot_afree_token")
INTERVALLE = 3600       # vérification toutes les heures
INTERVALLE_ERREUR = 300  # réessai après 5 min si le serveur ne répond pas
ESSAIS = 3


def interroger(token):
    """Demande au serveur si le token est valide. Lève OSError si injoignable."""
    requete = urllib.request.Request(
        config.SERVEUR_LICENCE.rstrip("/") + "/api/verifier",
        data=json.dumps({"token": token}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(requete, timeout=15) as reponse:
        try:
            return json.loads(reponse.read().decode())
        except ValueError as e:
            raise OSError(f"Réponse du serveur illisible : {e}") from e


def internet_ok():
    """True si le serveur d'abonnements est joignable (Internet présent)."""
    hote = urllib.parse.urlparse(config.SERVEUR_LICENCE).hostname
    try:
        socket.create_connection((hote, 443), timeout=5).close()
        return True
    except OSError:
        return False


def attendre_internet():
    """Bloque jusqu'au retour d'Internet. Retourne True s'il a fallu attendre."""
    if internet_ok():
        return False
    info("📡 Plus d'Internet. Le bot attend que la connexion revienne...")
    while not internet_ok():
        time.sleep(config.ATTENTE_RECONNEXION)
    info("📡 Internet revenu, le bot reprend.")
    return True


def _lire_token():
    try:
        with open(FICHIER_TOKEN, encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def _enregistrer_token(token):
    with open(FICHIER_TOKEN, "w", encoding="utf-8") as f:
        f.write(token)


def _oublier_token():
    try:
        os.remove(FICHIER_TOKEN)
    except OSError:
        pass


class Licence:
    def __init__(self, token):
        self.token = token
        self.prochaine_verif = time.monotonic() + INTERVALLE

    @classmethod
    def demarrer(cls):
        """Vérifie l'abonnement au lancement ; demande le token si besoin.

        Sans Internet (ou serveur indisponible), attend au lieu de quitter.
        Arrête le programme (SystemExit) si aucun token valide n'est fourni.
        """
        if "TON-PROJET" in config.SERVEUR_LICENCE:
            raise SystemExit("Renseigne SERVEUR_LICENCE dans config.py.")

        token = _lire_token()
        refus = 0
        serveur_annonce = False
        while refus < ESSAIS:
            if not token:
                token = input("Colle ton token d'abonnement : ").strip()
                if not token:
                    refus += 1
                    continue
            try:
                rep = interroger(token)
            except OSError as e:
                journal(f"Serveur d'abonnement injoignable : {e}")
                if not attendre_internet():
                    # Internet est là : c'est le serveur qui ne répond pas
                    if not serveur_annonce:
                        info("⏳ Le serveur d'abonnement ne répond pas. "
                             "Le bot réessaie tout seul...")
                        serveur_annonce = True
                    time.sleep(config.ATTENTE_RECONNEXION)
                continue
            if rep.get("valide"):
                _enregistrer_token(token)
                jours = rep.get("jours_restants")
                restants = (f" ({jours} jour{'s' if jours > 1 else ''} "
                            f"restant{'s' if jours > 1 else ''})"
                            if isinstance(jours, int) else "")
                info(f"✅ Abonnement valide jusqu'au {rep.get('expire_le')}"
                     f"{restants}")
                return cls(token)
            _oublier_token()
            info(f"❌ {rep.get('raison', 'Token refusé')}")
            token = None
            refus += 1
        raise SystemExit("❌ Aucun abonnement valide. "
                         "Contacte l'administrateur.")

    def encore_valide(self):
        """À appeler dans la boucle : revérifie toutes les heures.

        Serveur injoignable : on continue et on réessaie plus tard.
        """
        if time.monotonic() < self.prochaine_verif:
            return True
        try:
            rep = interroger(self.token)
        except OSError as e:
            journal(f"Vérification d'abonnement impossible ({e}), "
                    "nouvel essai dans 5 min")
            self.prochaine_verif = time.monotonic() + INTERVALLE_ERREUR
            return True
        if rep.get("valide"):
            journal("Abonnement revérifié : valide")
            self.prochaine_verif = time.monotonic() + INTERVALLE
            return True
        raison = rep.get("raison", "Abonnement invalide")
        journal(f"Abonnement refusé : {raison}")
        info(f"❌ Ton abonnement n'est plus valide ({raison.lower()}). "
             "Contacte l'administrateur pour le renouveler.")
        _oublier_token()
        return False
