"""Bot Afree : fait défiler le fil et like les publications non likées via ADB."""

import os
import re
import socket
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from PIL import Image

import affichage
import config
import licence
import suivi
from affichage import info, journal

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EST_TERMUX = "TERMUX_VERSION" in os.environ

# Erreurs « téléphone injoignable / commande ratée » : le bot se répare
ERREURS_ADB = (subprocess.SubprocessError, RuntimeError, OSError)


def executer_adb(*args, text=False, check=True):
    """Lance une commande ADB, avec une durée max pour ne jamais rester figé."""
    try:
        return subprocess.run(
            [config.ADB_PATH, *args],
            capture_output=True,
            text=text,
            check=check,
            timeout=config.TIMEOUT_ADB,
        )
    except FileNotFoundError:
        raise SystemExit(f"ADB introuvable ({config.ADB_PATH}) : "
                         "vérifie ADB_PATH dans config.py.")


class Telephone:
    """Pilote un téléphone Android via ADB, avec des coordonnées en %."""

    def __init__(self, device_id):
        self.device_id = device_id
        # La résolution ne change pas : on la lit une seule fois.
        self.largeur, self.hauteur = self._lire_resolution()
        # Capture rapide (format brut) : (largeur, hauteur, taille en-tête)
        self._brut = self._calibrer_capture_brute()

    def adb(self, *args, text=False):
        return executer_adb("-s", self.device_id, *args, text=text)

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
        journal(f"Clic à X={x}, Y={y}")
        self.adb("shell", "input", "tap", str(x), str(y))

    def scroller(self, x_pct=50, debut_y_pct=80, fin_y_pct=30,
                 duree_ms=config.DUREE_SCROLL_MS):
        """Fait défiler le fil vers la publication suivante."""
        x, y1 = self._en_pixels(x_pct, debut_y_pct)
        _, y2 = self._en_pixels(x_pct, fin_y_pct)
        journal(f"Scroll : ({x}, {y1}) → ({x}, {y2})")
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

    def _calibrer_capture_brute(self):
        """Prépare la capture brute (sans PNG), beaucoup plus rapide.

        Retourne (largeur, hauteur, taille de l'en-tête), ou None si le
        téléphone ne fournit pas un format exploitable (→ capture PNG).
        """
        try:
            donnees = self.adb("exec-out", "screencap").stdout
        except (subprocess.SubprocessError, OSError):
            return None
        if len(donnees) < 16:
            return None
        largeur, hauteur, fmt = struct.unpack_from("<III", donnees)
        if fmt != 1:  # 1 = RGBA_8888
            return None
        for entete in (16, 12):  # 16 octets depuis Android 9, 12 avant
            if len(donnees) == entete + largeur * hauteur * 4:
                return largeur, hauteur, entete
        return None

    def capture_zone(self, x_pct, y_pct, rayon_pct):
        """Retourne seulement la zone autour de (x %, y %) (image PIL).

        Ne transfère que les lignes utiles de l'écran, au lieu d'une
        capture PNG complète.
        """
        if self._brut:
            largeur, hauteur, entete = self._brut
            y1 = max(0, round(hauteur * (y_pct - rayon_pct) / 100))
            y2 = min(hauteur, round(hauteur * (y_pct + rayon_pct) / 100))
            debut = entete + y1 * largeur * 4
            taille = (y2 - y1) * largeur * 4
            donnees = self.adb(
                "exec-out",
                f"screencap | tail -c +{debut + 1} | head -c {taille}").stdout
            if len(donnees) == taille:
                bande = Image.frombytes("RGBA", (largeur, y2 - y1), donnees)
                x1 = max(0, round(largeur * (x_pct - rayon_pct) / 100))
                x2 = min(largeur, round(largeur * (x_pct + rayon_pct) / 100))
                return bande.crop((x1, 0, x2, y2 - y1)).convert("RGB")
            journal("Capture rapide impossible : passage en capture PNG.")
            self._brut = None

        image = self.capture()
        largeur, hauteur = image.size
        return image.crop((
            round(largeur * (x_pct - rayon_pct) / 100),
            round(hauteur * (y_pct - rayon_pct) / 100),
            round(largeur * (x_pct + rayon_pct) / 100),
            round(hauteur * (y_pct + rayon_pct) / 100),
        ))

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
    sortie = executer_adb("devices", text=True).stdout
    return [ligne.split("\t")[0] for ligne in sortie.splitlines()[1:]
            if ligne.endswith("\tdevice")]


def telephone_joignable(device_id):
    try:
        return device_id in appareils_connectes()
    except ERREURS_ADB:
        return False


def attendre_telephone(device_id):
    """Bloque jusqu'à ce que le téléphone réponde de nouveau à ADB.

    Retourne True s'il a fallu se reconnecter.
    """
    if telephone_joignable(device_id):
        return False
    journal(f"Téléphone {device_id} injoignable par ADB : reconnexion")
    local = est_local(device_id)
    tentative = 0
    pause_annoncee = False
    prochaine_alerte = time.monotonic() + config.ALERTE_APRES
    alerte_envoyee = False
    while True:
        if time.monotonic() >= prochaine_alerte:
            # Coupure qui dure : il faut sans doute rallumer le Débogage
            # sans fil à la main (le bot n'a pas le droit de le faire).
            if notifier("Bot Afree en pause",
                        "Rallume le Débogage sans fil (appuie ici)"):
                journal("Notification « Bot Afree en pause » envoyée")
            alerte_envoyee = True
            prochaine_alerte = time.monotonic() + config.RAPPEL_ALERTE
        try:
            executer_adb("start-server", check=False)
            if ":" in device_id:  # connecté par le réseau (ex. localhost:5555)
                executer_adb("disconnect", device_id, check=False)
                executer_adb("connect", device_id, check=False)
                # Le port fixe s'est fermé (Wi-Fi coupé) : on passe par le
                # nouveau port du Débogage sans fil, une fois sur trois
                # (la recherche du port prend quelques secondes).
                if (tentative % 3 == 0 and est_local(device_id)
                        and not telephone_joignable(device_id)):
                    rouvrir_port_fixe(device_id)
        except subprocess.SubprocessError:
            pass
        if telephone_joignable(device_id):
            journal("Téléphone reconnecté")
            suivi.signaler("marche")
            if pause_annoncee:
                info("▶️  Débogage sans fil retrouvé, le bot reprend." if local
                     else "▶️  Téléphone retrouvé, le bot reprend.")
            if alerte_envoyee:
                retirer_notification()
            return True
        if not pause_annoncee:
            info("⏸️  Le bot est en pause : le Débogage sans fil est éteint.\n"
                 "    → Rallume-le : Paramètres > Options pour les "
                 "développeurs > Débogage sans fil" if local else
                 "⏸️  Le bot est en pause : le téléphone ne répond plus.\n"
                 "    → Vérifie le câble USB ou le Wi-Fi.")
            suivi.signaler("pause", "Débogage sans fil éteint" if local
                           else "téléphone injoignable")
            pause_annoncee = True
        tentative += 1
        time.sleep(config.ATTENTE_RECONNEXION)


ID_NOTIFICATION = "bot_afree"
OUVRIR_OPTIONS_DEV = ("am start -a "
                      "android.settings.APPLICATION_DEVELOPMENT_SETTINGS")


def _termux_api(*commande):
    """Lance une commande Termux:API ; False si l'appli n'est pas là.

    Durée max : sans l'appli Termux:API, ces commandes peuvent rester
    bloquées.
    """
    if not EST_TERMUX:
        return False
    try:
        return subprocess.run(commande, capture_output=True,
                              timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def notifier(titre, texte):
    """Notification qui vibre et sonne ; appuyer dessus ouvre les options
    pour les développeurs. Nécessite l'appli Termux:API."""
    return _termux_api(
        "termux-notification", "--id", ID_NOTIFICATION,
        "--title", titre, "--content", texte,
        "--priority", "high", "--vibrate", "500,300,500", "--sound",
        "--action", OUVRIR_OPTIONS_DEV)


def retirer_notification():
    _termux_api("termux-notification-remove", ID_NOTIFICATION)


def est_local(device_id):
    """True si le bot tourne sur le téléphone lui-même (Termux)."""
    return EST_TERMUX and device_id.split(":")[0] in ("localhost", "127.0.0.1")


def ports_debogage_sans_fil():
    """Ports possibles du Débogage sans fil sur ce téléphone.

    Ce port change à chaque fois que le Wi-Fi se reconnecte. On le cherche
    d'abord via mDNS (annonce d'ADB), sinon en testant les ports ouverts.
    """
    ports = []
    try:
        sortie = executer_adb("mdns", "services", text=True,
                              check=False).stdout
        ports = [int(p) for p in re.findall(
            r"_adb-tls-connect\._tcp\.?\s+[\w.:\[\]-]+:(\d+)", sortie)]
    except subprocess.SubprocessError:
        pass
    if not ports:
        ports = ports_locaux_ouverts()
    # Ni le port fixe ni le serveur ADB
    return [p for p in dict.fromkeys(ports)
            if p != config.PORT_FIXE_ADB and p != 5037]


def ports_locaux_ouverts(debut=30000, fin=65535):
    """Ports TCP ouverts sur le téléphone (le Débogage sans fil est dans
    cette plage). Quelques secondes : un port fermé répond tout de suite."""
    def ouvert(port):
        with socket.socket() as s:
            s.settimeout(0.2)
            return s.connect_ex(("127.0.0.1", port)) == 0

    ports = range(debut, fin + 1)
    with ThreadPoolExecutor(max_workers=200) as pool:
        return [p for p, ok in zip(ports, pool.map(ouvert, ports)) if ok]


def rouvrir_port_fixe(device_id):
    """Se connecte au nouveau port du Débogage sans fil puis rouvre le port
    fixe (adb tcpip), comme lancer.sh au démarrage. Le téléphone est déjà
    associé : pas besoin de code."""
    for port in ports_debogage_sans_fil():
        adresse = f"localhost:{port}"
        executer_adb("connect", adresse, check=False)
        if not telephone_joignable(adresse):
            executer_adb("disconnect", adresse, check=False)
            continue
        journal(f"Débogage sans fil trouvé sur le port {port} : "
                f"réouverture du port {config.PORT_FIXE_ADB}")
        executer_adb("-s", adresse, "tcpip", str(config.PORT_FIXE_ADB),
                     check=False)
        for _ in range(5):
            time.sleep(2)
            executer_adb("connect", device_id, check=False)
            if telephone_joignable(device_id):
                return True
        return False
    return False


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


RAYON_COEUR = 2.5  # demi-taille de la zone analysée autour du cœur, en %


def detecter_like(zone, seuil=20, debug_path=None):
    """Retourne True si le cœur est orange (publication déjà likée).

    zone : image de la zone du cœur (Telephone.capture_zone).
    """
    if debug_path:
        zone.save(debug_path)

    # Teinte PIL sur 0-255 : 5-45 ≈ orange / jaune
    hsv = zone.convert("HSV").tobytes()  # octets H, S, V à la suite
    orange = sum(1 for i in range(0, len(hsv), 3)
                 if 5 <= hsv[i] <= 45 and hsv[i + 1] >= 100
                 and hsv[i + 2] >= 80)
    pourcentage = orange / (len(hsv) // 3) * 100

    journal(f"Pourcentage orange : {pourcentage:.2f}%")
    return pourcentage >= seuil


def confirmer_like(tel, x_pct, y_pct):
    """Après un clic : True dès que le cœur est orange.

    Revérifie jusqu'à config.CONFIRMATION_MAX secondes, pour ne pas
    recliquer (et retirer le like) si le cœur change avec du retard.
    """
    time.sleep(config.PAUSE_APRES_LIKE)
    limite = time.monotonic() + config.CONFIRMATION_MAX
    while True:
        if detecter_like(tel.capture_zone(x_pct, y_pct, RAYON_COEUR)):
            return True
        if time.monotonic() >= limite:
            return False


def liker(tel, x_pct, y_pct):
    """Clique sur le cœur et vérifie ; retourne True si le like est pris.

    Le tap peut être perdu si la publication bougeait encore : on réessaie
    config.ESSAIS_LIKE fois.
    """
    for essai in range(1 + config.ESSAIS_LIKE):
        tel.cliquer(x_pct, y_pct)
        if confirmer_like(tel, x_pct, y_pct):
            return True
        journal(f"Like non pris en compte (essai {essai + 1})")
    return False


def ouvrir_afree(tel, package, message_pret="✅ Afree est prête"):
    """Ouvre Afree (ou la ramène au premier plan) via ADB."""
    info("⏳ Afree en cours de démarrage...")
    tel.adb("shell", "monkey", "-p", package,
            "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(5)
    info(message_pret)
    suivi.signaler("marche")


def relancer_afree(tel, package, raison="🔄 Afree redémarre..."):
    """Ferme puis rouvre Afree via ADB.

    Indépendant de la barre de navigation (3 boutons ou gestes) et du
    fabricant : aucun clic sur l'interface du système.
    raison : phrase affichée à l'utilisateur avant la relance.
    """
    journal(f"Relance de {package}")
    info(raison)
    suivi.signaler("pause", "Afree redémarre")
    tel.adb("shell", "am", "force-stop", package)
    time.sleep(2)
    ouvrir_afree(tel, package, "✅ Afree est prête, le bot reprend")


def retablir_afree(tel, package, raison="🔄 Afree redémarre..."):
    """Remet Afree en état de marche : attend Internet, puis la relance."""
    licence.attendre_internet()
    if package:
        relancer_afree(tel, package, raison)
    else:
        journal("Paquet d'Afree inconnu : relance impossible "
                "(renseigner PACKAGE_AFREE dans config.py)")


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
    suivi.demarrer(abonnement.token)

    # Téléphone : on attend qu'il réponde s'il est déconnecté
    while True:
        try:
            tel = Telephone(device_id)
            break
        except ERREURS_ADB as e:
            journal(f"Erreur : {e}")
            attendre_telephone(device_id)
            time.sleep(config.ATTENTE_RECONNEXION)
    journal(f"Téléphone {device_id} : {tel.largeur}x{tel.hauteur}")

    # Afree : config, sinon recherche dans les applis installées
    package = config.PACKAGE_AFREE or tel.chercher_package("afree")

    if EST_TERMUX and package:
        # Termux est à l'écran : il faut amener Afree devant
        info("▶️  Bot démarré")
        ouvrir_afree(tel, package, "✅ Afree est prête, c'est parti !")
    elif EST_TERMUX:
        info(f"👉 Ouvre Afree maintenant : le bot démarre dans "
             f"{config.DELAI_TERMUX} secondes...")
        time.sleep(config.DELAI_TERMUX)
        info("▶️  Bot démarré.")
    else:
        info("▶️  Bot démarré.")

    # Le paquet sert à relancer Afree en cas de blocage
    if not package:
        package = tel.app_au_premier_plan()
        if package == "com.termux":  # Afree n'a pas été ouverte à temps
            package = None
    if package:
        journal(f"Appli relancée en cas de blocage : {package}")
    else:
        journal("Appli au premier plan introuvable : relance désactivée "
                "(renseigner PACKAGE_AFREE dans config.py)")
        info("⚠️  Afree introuvable : le bot ne pourra pas la redémarrer si "
             "elle se bloque.")
        relancer_apres = None

    deja_likees = 0  # d'affilée
    echecs_like = 0  # publications d'affilée où le like n'a pas pris
    suivi.signaler("marche")
    try:
        while True:
            if not abonnement.encore_valide():
                arreter_bot("abonnement expiré")
                break
            try:
                debut = time.monotonic()
                tel.scroller()
                time.sleep(config.PAUSE_APRES_SCROLL)
                debug_path = "debug_coeur.png" if debug_coeur else None

                if detecter_like(tel.capture_zone(like_x, like_y, RAYON_COEUR),
                                 debug_path=debug_path):
                    deja_likees += 1
                    journal(f"Déjà likée ({deja_likees} d'affilée)")
                    affichage.publication("☑️  Déjà likée")
                    if relancer_apres and deja_likees >= relancer_apres:
                        relancer_afree(tel, package,
                                       "🔄 Que des publications déjà likées : "
                                       "Afree redémarre pour en charger de "
                                       "nouvelles...")
                        deja_likees = 0
                elif liker(tel, like_x, like_y):
                    affichage.ajouter_like()
                    deja_likees = 0
                    echecs_like = 0
                else:
                    # Afree est sans doute bloquée (pas d'Internet, écran
                    # d'erreur, fenêtre surgissante...) : on la relance.
                    echecs_like += 1
                    journal(f"Like impossible ({echecs_like} publication(s)"
                            " d'affilée)")
                    affichage.publication(
                        f"⚠️  Afree ne répond pas ({echecs_like} sur "
                        f"{config.ECHECS_LIKE_AVANT_RELANCE})")
                    if (echecs_like >= config.ECHECS_LIKE_AVANT_RELANCE
                            or not licence.internet_ok()):
                        retablir_afree(tel, package)
                        echecs_like = 0
                        deja_likees = 0
                journal(f"Publication traitée en "
                        f"{time.monotonic() - debut:.1f} s")

            except ERREURS_ADB as e:
                journal(f"Erreur : {e}")
                if attendre_telephone(device_id):
                    # Reconnecté : Afree a pu se bloquer entre-temps
                    try:
                        retablir_afree(tel, package)
                    except ERREURS_ADB as e2:
                        journal(f"Erreur : {e2}")
                else:
                    # Erreur passagère (capture ratée...) : on réessaie
                    time.sleep(5)
    except KeyboardInterrupt:
        arreter_bot()


def arreter_bot(raison=""):
    """Message de fin dans Termux, et prévient le serveur de suivi."""
    affichage.arret()
    suivi.arreter(raison)


def lancer_sans_arret(device_id, **options):
    """Lance le bot et le redémarre tout seul après une erreur imprévue.

    S'arrête seulement sur Ctrl+C ou si l'abonnement n'est plus valide.
    """
    while True:
        try:
            lancer(device_id, **options)
            return
        except KeyboardInterrupt:
            arreter_bot()
            return
        except Exception:  # noqa: BLE001 - le bot ne doit pas mourir
            affichage.journal_exception("Erreur inattendue")
            info(f"⚠️  Un problème inattendu est survenu. Le bot redémarre "
                 f"dans {config.ATTENTE_RECONNEXION} secondes...")
            suivi.signaler("pause", "redémarrage après une erreur")
            try:
                time.sleep(config.ATTENTE_RECONNEXION)
            except KeyboardInterrupt:
                arreter_bot()
                return


if __name__ == "__main__":
    # python main.py            → le seul téléphone connecté
    # python main.py wifi       → un téléphone de config.TELEPHONES
    # python main.py <id ADB>   → n'importe quel téléphone
    device_id, options = choisir_telephone(sys.argv[1] if len(sys.argv) > 1
                                           else None)
    lancer_sans_arret(device_id, **options)
