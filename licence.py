"""Vérification de l'abonnement auprès du serveur (sans dépendance externe)."""

import json
import os
import time
import urllib.error
import urllib.request

import config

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

        Arrête le programme (SystemExit) si aucun token valide n'est fourni.
        """
        if "TON-PROJET" in config.SERVEUR_LICENCE:
            raise SystemExit("Renseigne SERVEUR_LICENCE dans config.py.")

        for _ in range(ESSAIS):
            token = _lire_token()
            if not token:
                token = input("Colle ton token d'abonnement : ").strip()
                if not token:
                    continue
            try:
                rep = interroger(token)
            except OSError as e:
                raise SystemExit(f"❌ Serveur d'abonnement injoignable ({e}).\n"
                                 "Vérifie ta connexion Internet.")
            if rep.get("valide"):
                _enregistrer_token(token)
                print(f"✅ Abonnement valide jusqu'au {rep.get('expire_le')}"
                      f" ({rep.get('jours_restants')} j restants)")
                return cls(token)
            _oublier_token()
            print(f"❌ {rep.get('raison', 'Token refusé')}")
        raise SystemExit("Aucun abonnement valide. Contacte l'administrateur.")

    def encore_valide(self):
        """À appeler dans la boucle : revérifie toutes les heures.

        Serveur injoignable : on continue et on réessaie plus tard.
        """
        if time.monotonic() < self.prochaine_verif:
            return True
        try:
            rep = interroger(self.token)
        except OSError as e:
            print(f"⚠️ Vérification d'abonnement impossible ({e}), "
                  "nouvel essai dans 5 min")
            self.prochaine_verif = time.monotonic() + INTERVALLE_ERREUR
            return True
        if rep.get("valide"):
            self.prochaine_verif = time.monotonic() + INTERVALLE
            return True
        print(f"❌ {rep.get('raison', 'Abonnement invalide')}")
        _oublier_token()
        return False
