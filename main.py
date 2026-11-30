"""Bot Afree : fait défiler le fil et like les publications non likées via ADB."""

import os
import re
import subprocess
import sys
import time
from io import BytesIO

from PIL import Image

import config
import licence

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EST_TERMUX = "TERMUX_VERSION" in os.environ


class Telephone:
    """Pilote un téléphone Android via ADB, avec des coordonnées en %."""

    def __init__(self, device_id):
        self.device_id = device_id
        # La résolution ne change pas : on la lit une seule fois.
        self.largeur, self.hauteur = self._lire_resolution()

    def adb(self, *args, text=False):
        return subprocess.run(
            [config.ADB_PATH, "-s", self.device_id, *args],
            capture_output=True,
            text=text,
            check=True,
        )

    def _lire_resolution(self):
        sortie = self.adb("shell", "wm", "size", text=True).stdout
        for ligne in sortie.splitlines():
            if "x" in ligne:
                largeur, hauteur = ligne.split(":")[-1].strip().split("x")
                return int(largeur), int(hauteur)
        raise RuntimeError("Impossible de lire la résolution.")

    def _en_pixels(self, x_pct, y_pct):
        """Convertit des % en pixels, bornés à l'écran."""
        x = round(self.largeur * x_pct / 100)
        y = round(self.hauteur * y_pct / 100)
        return (
            max(0, min(x, self.largeur - 1)),
            max(0, min(y, self.hauteur - 1)),
        )

    def cliquer(self, x_pct, y_pct):
        x, y = self._en_pixels(x_pct, y_pct)
        print(f"Clic à X={x}, Y={y}")
        self.adb("shell", "input", "tap", str(x), str(y))

    def scroller(self, x_pct=50, debut_y_pct=80, fin_y_pct=30, duree_ms=600):
        """Fait défiler le fil vers la publication suivante."""
        x, y1 = self._en_pixels(x_pct, debut_y_pct)
        _, y2 = self._en_pixels(x_pct, fin_y_pct)
        print(f"Scroll : ({x}, {y1}) → ({x}, {y2})")
        self.adb("shell", "input", "swipe",
                 str(x), str(y1), str(x), str(y2), str(duree_ms))

    def capture(self):
        """Retourne une capture de l'écran (image PIL)."""
        donnees = self.adb("exec-out", "screencap", "-p").stdout
        if not donnees.startswith(PNG_SIGNATURE):
            raise RuntimeError(
                f"ADB n'a pas renvoyé une image PNG valide "
                f"({len(donnees)} octets reçus)."
            )
        return Image.open(BytesIO(donnees)).convert("RGB")

    def app_au_premier_plan(self):
        """Retourne le paquet de l'appli affichée (ou None)."""
        sortie = self.adb("shell", "dumpsys", "window", text=True).stdout
        m = re.search(r"mCurrentFocus=Window\{\S+ u\d+ ([\w.]+)/", sortie)
        if not m:  # format des Android plus récents
            sortie = self.adb("shell", "dumpsys", "activity", "activities",
                              text=True).stdout
            m = re.search(
                r"ResumedActivity[:=]\s*ActivityRecord\{\S+ u\d+ ([\w.]+)/",
                sortie)
        return m.group(1) if m else None

    def chercher_package(self, mot):
        """Retourne le seul paquet installé contenant `mot` (ou None)."""
        sortie = self.adb("shell", "pm", "list", "packages", text=True).stdout
        trouves = [ligne.split(":", 1)[1].strip()
                   for ligne in sortie.splitlines()
                   if ligne.startswith("package:") and mot in ligne.lower()]
        return trouves[0] if len(trouves) == 1 else None


def appareils_connectes():
    """Liste les identifiants ADB des téléphones connectés et autorisés."""
    sortie = subprocess.run([config.ADB_PATH, "devices"], capture_output=True,
                            text=True, check=True).stdout
    return [ligne.split("\t")[0] for ligne in sortie.splitlines()[1:]
            if ligne.endswith("\tdevice")]


def choisir_telephone(argument=None):
    """Retourne (id ADB, options) à partir d'un nom de config.TELEPHONES,
    d'un identifiant ADB, ou du seul téléphone connecté si aucun argument."""
    if argument is None:
        connectes = appareils_connectes()
        if len(connectes) != 1:
            print("Téléphones connectés :", ", ".join(connectes) or "aucun")
            raise SystemExit(
                "Précise le téléphone : python main.py <nom|id>\n"
                f"Noms connus : {', '.join(config.TELEPHONES)}")
        argument = connectes[0]

    for nom, profil in config.TELEPHONES.items():
        if argument in (nom, profil["id"]):
            options = {k: v for k, v in profil.items() if k != "id"}
            return profil["id"], options

    # Téléphone inconnu : réglages par défaut
    return argument, {"relancer_apres": config.MAX_DEJA_LIKEES}


def detecter_like(image, x_pct=config.LIKE_X, y_pct=config.LIKE_Y,
                  rayon=2.5, seuil=20, debug_path=None):
    """Retourne True si le cœur est orange (publication déjà likée)."""
    largeur, hauteur = image.size
    centre_x = round(largeur * x_pct / 100)
    centre_y = round(hauteur * y_pct / 100)
    rayon_x = round(largeur * rayon / 100)
    rayon_y = round(hauteur * rayon / 100)

    zone = image.crop((centre_x - rayon_x, centre_y - rayon_y,
                       centre_x + rayon_x, centre_y + rayon_y))
    if debug_path:
        zone.save(debug_path)

    # Teinte PIL sur 0-255 : 5-45 ≈ orange / jaune
    hsv = zone.convert("HSV").tobytes()  # octets H, S, V à la suite
    orange = sum(1 for i in range(0, len(hsv), 3)
                 if 5 <= hsv[i] <= 45 and hsv[i + 1] >= 100
                 and hsv[i + 2] >= 80)
    pourcentage = orange / (len(hsv) // 3) * 100

    print(f"Pourcentage orange : {pourcentage:.2f}%")
    return pourcentage >= seuil


def ouvrir_afree(tel, package):
    """Ouvre Afree (ou la ramène au premier plan) via ADB."""
    tel.adb("shell", "monkey", "-p", package,
            "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(5)


def relancer_afree(tel, package):
    """Ferme puis rouvre Afree via ADB.

    Indépendant de la barre de navigation (3 boutons ou gestes) et du
    fabricant : aucun clic sur l'interface du système.
    """
    print(f"Relance de {package}...")
    tel.adb("shell", "am", "force-stop", package)
    time.sleep(2)
    ouvrir_afree(tel, package)


def lancer(device_id, relancer_apres=None, debug_coeur=False,
           like=(config.LIKE_X, config.LIKE_Y)):
    """Boucle principale : scroll, détection du like, clic si besoin.

    relancer_apres : nombre de publications déjà likées d'affilée avant de
                     relancer Afree (None = jamais).
    debug_coeur    : sauvegarde la zone du cœur dans debug_coeur.png.
    like           : position (x %, y %) du bouton cœur.
    """
    like_x, like_y = like
    abonnement = licence.Licence.demarrer()
    tel = Telephone(device_id)
    print(f"Téléphone {device_id} : {tel.largeur}x{tel.hauteur}")

    # Afree : config, sinon recherche dans les applis installées
    package = config.PACKAGE_AFREE or tel.chercher_package("afree")

    if EST_TERMUX:
        # Termux est à l'écran : il faut amener Afree devant
        if package:
            print(f"Ouverture d'Afree ({package})...")
            ouvrir_afree(tel, package)
        else:
            print(f"Ouvre Afree : démarrage dans {config.DELAI_TERMUX} s...")
            time.sleep(config.DELAI_TERMUX)

    if relancer_apres:
        if not package:
            package = tel.app_au_premier_plan()
            if package == "com.termux":  # Afree n'a pas été ouverte à temps
                package = None
        if package:
            print(f"Appli relancée en cas de blocage : {package}")
        else:
            print("⚠️ Appli au premier plan introuvable : relance désactivée."
                  " Renseigne PACKAGE_AFREE dans config.py.")
            relancer_apres = None

    likes = 0
    deja_likees = 0  # d'affilée
    try:
        while True:
            if not abonnement.encore_valide():
                print(f"Bot arrêté. Total de likes : {likes}")
                break
            try:
                tel.scroller()
                time.sleep(1)
                image = tel.capture()
                debug_path = "debug_coeur.png" if debug_coeur else None

                if detecter_like(image, like_x, like_y, debug_path=debug_path):
                    deja_likees += 1
                    print(f"❤️ Déjà likée ({deja_likees} d'affilée)")
                    if relancer_apres and deja_likees >= relancer_apres:
                        relancer_afree(tel, package)
                        deja_likees = 0
                else:
                    tel.cliquer(like_x, like_y)
                    likes += 1
                    deja_likees = 0
                    print(f"♡ → ❤️ Like n°{likes}")
                    time.sleep(1)

            except (subprocess.CalledProcessError, RuntimeError, OSError) as e:
                # Téléphone déconnecté, capture ratée... on réessaie.
                print(f"Erreur : {e} → nouvel essai dans 5 s...")
                time.sleep(5)
    except KeyboardInterrupt:
        print(f"\nArrêt demandé. Total de likes : {likes}")


if __name__ == "__main__":
    # python main.py            → le seul téléphone connecté
    # python main.py wifi       → un téléphone de config.TELEPHONES
    # python main.py <id ADB>   → n'importe quel téléphone
    device_id, options = choisir_telephone(sys.argv[1] if len(sys.argv) > 1
                                           else None)
    lancer(device_id, **options)
