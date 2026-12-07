"""Bot Afree : fait défiler le fil et like les publications non likées via ADB."""

import os
import random
import re
import socket
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from PIL import Image, ImageChops, ImageStat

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
        self._shell = None  # shell ADB gardé ouvert pour les clics rapides (cliquer_vite)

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

    def cliquer_vite(self, x_pct, y_pct):
        """Clic envoyé à un shell ADB gardé ouvert : le bot n'attend pas qu'il soit fait
        (les clics restent dans l'ordre). Si ce shell est fermé, clic normal."""
        x, y = self._en_pixels(x_pct, y_pct)
        journal(f"Clic rapide à X={x}, Y={y}")
        try:
            if self._shell is None or self._shell.poll() is not None:
                self._shell = subprocess.Popen(
                    [config.ADB_PATH, "-s", self.device_id, "shell"],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._shell.stdin.write(f"input tap {x} {y}\n".encode())
            self._shell.stdin.flush()
        except (OSError, ValueError):
            self._shell = None
            self.adb("shell", "input", "tap", str(x), str(y))

    def scroller(self, duree_ms, debut_y=config.SCROLL_DEBUT_Y,
                 fin_y=config.SCROLL_FIN_Y):
        """Fait défiler comme un pouce, de debut_y à fin_y (%) : position, inclinaison et durée au hasard."""
        x_pct = au_hasard(config.SCROLL_X)
        x1, y1 = self._en_pixels(x_pct, au_hasard(debut_y))
        x2, y2 = self._en_pixels(x_pct + random.uniform(-4, 4),
                                 au_hasard(fin_y))
        duree_ms = round(au_hasard(duree_ms))
        journal(f"Scroll : ({x1}, {y1}) → ({x2}, {y2}) en {duree_ms} ms")
        self.adb("shell", "input", "swipe",
                 str(x1), str(y1), str(x2), str(y2), str(duree_ms))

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
        """Prépare la capture brute, plus rapide : (largeur, hauteur, en-tête), ou None (→ PNG)."""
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

    def capture_zone(self, boite):
        """Retourne la zone boite (gauche, haut, droite, bas en %) en ne transférant que les lignes utiles."""
        gauche, haut, droite, bas = boite
        if self._brut:
            largeur, hauteur, entete = self._brut
            y1 = max(0, round(hauteur * haut / 100))
            y2 = min(hauteur, round(hauteur * bas / 100))
            debut = entete + y1 * largeur * 4
            taille = (y2 - y1) * largeur * 4
            donnees = self.adb(
                "exec-out",
                f"screencap | tail -c +{debut + 1} | head -c {taille}").stdout
            if len(donnees) == taille:
                bande = Image.frombytes("RGBA", (largeur, y2 - y1), donnees)
                x1 = max(0, round(largeur * gauche / 100))
                x2 = min(largeur, round(largeur * droite / 100))
                return bande.crop((x1, 0, x2, y2 - y1)).convert("RGB")
            journal("Capture rapide impossible : passage en capture PNG.")
            self._brut = None

        image = self.capture()
        largeur, hauteur = image.size
        return image.crop((
            round(largeur * gauche / 100), round(hauteur * haut / 100),
            round(largeur * droite / 100), round(hauteur * bas / 100),
        ))

    def lire_ecran(self):
        """Retourne la description de l'écran (XML d'uiautomator), ou None si Android n'y arrive pas."""
        fichier = "/data/local/tmp/bot_afree_ui.xml"
        sortie = self.adb("shell", "uiautomator", "dump", fichier, text=True).stdout
        if "dumped" not in sortie.lower():  # ex. « could not get idle state »
            journal(f"Lecture de l'écran impossible : {sortie.strip()}")
            return None
        xml = self.adb("exec-out", "cat", fichier, text=True).stdout
        self.adb("shell", "rm", "-f", fichier)
        return xml

    def ecran_verrouille(self):
        """True si l'écran est éteint ou verrouillé (écran de verrouillage affiché)."""
        alimentation = self.adb("shell", "dumpsys", "power", text=True).stdout
        if re.search(r"mWakefulness=(Asleep|Dozing)", alimentation):
            return True
        fenetres = self.adb("shell", "dumpsys", "window", text=True).stdout
        return bool(re.search(r"(mDreamingLockscreen|mShowingLockscreen|isStatusBarKeyguard|mKeyguardShowing)=true",
                              fenetres))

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
    """Attend que le téléphone réponde à ADB ; True s'il a fallu se reconnecter."""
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
            # Coupure longue : le Débogage sans fil est à rallumer à la main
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
                # Port fixe fermé (Wi-Fi coupé) : nouveau port du Débogage sans fil, 1 essai sur 3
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
    """Lance une commande Termux:API (avec durée max) ; False si l'appli n'est pas là."""
    if not EST_TERMUX:
        return False
    try:
        return subprocess.run(commande, capture_output=True,
                              timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def notifier(titre, texte, action=OUVRIR_OPTIONS_DEV):
    """Notification qui vibre ; appuyer dessus lance action, par défaut les options développeurs (Termux:API)."""
    return _termux_api(
        "termux-notification", "--id", ID_NOTIFICATION,
        "--title", titre, "--content", texte,
        "--priority", "high", "--vibrate", "500,300,500", "--sound",
        *(("--action", action) if action else ()))


def retirer_notification():
    _termux_api("termux-notification-remove", ID_NOTIFICATION)


def est_local(device_id):
    """True si le bot tourne sur le téléphone lui-même (Termux)."""
    return EST_TERMUX and device_id.split(":")[0] in ("localhost", "127.0.0.1")


def ports_debogage_sans_fil():
    """Ports possibles du Débogage sans fil (changent avec le Wi-Fi) : mDNS, sinon ports ouverts."""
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
    """Ports TCP ouverts sur le téléphone, plage où se trouve le Débogage sans fil."""
    def ouvert(port):
        with socket.socket() as s:
            s.settimeout(0.2)
            return s.connect_ex(("127.0.0.1", port)) == 0

    ports = range(debut, fin + 1)
    with ThreadPoolExecutor(max_workers=200) as pool:
        return [p for p, ok in zip(ports, pool.map(ouvert, ports)) if ok]


def rouvrir_port_fixe(device_id):
    """Se connecte au nouveau port du Débogage sans fil puis rouvre le port fixe (adb tcpip)."""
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
    """Retourne (id ADB, options) : nom de config.TELEPHONES, id ADB, ou seul téléphone connecté."""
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


PART_ZONE_COEUR = 0.5  # zone analysée pour l'orange : le centre du rond du cœur (50 % de sa taille)


def sous_boite(boite, part):
    """Boîte de même centre que boite (gauche, haut, droite, bas), réduite à part de sa taille."""
    gauche, haut, droite, bas = boite
    cx, cy = (gauche + droite) / 2, (haut + bas) / 2
    dx, dy = (droite - gauche) * part / 2, (bas - haut) * part / 2
    return cx - dx, cy - dy, cx + dx, cy + dy


def point_dans(boite, part):
    """Point au hasard dans la partie centrale (part de la taille) de boite : le clic reste dans le bouton."""
    gauche, haut, droite, bas = sous_boite(boite, part)
    return random.uniform(gauche, droite), random.uniform(haut, bas)


# Description des boutons j'aime et commentaires : « , 46 », précédé de l'icône sur une vidéo ouverte
RE_COMPTEUR = r"[-]?,\s*[\d\s.,]*[kKmM]?"


def noeuds_ecran(xml):
    """Éléments de la description de l'écran, dans l'ordre du haut vers le bas ([] si illisible)."""
    try:
        return list(ET.fromstring(xml).iter("node"))
    except ET.ParseError as e:
        journal(f"Description de l'écran illisible : {e}")
        return []


def boite_noeud(noeud):
    """Boîte (gauche, haut, droite, bas) en pixels d'un élément, ou None."""
    m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", noeud.get("bounds", ""))
    return tuple(int(v) for v in m.groups()) if m else None


def cliquables(xml):
    """[(élément, boîte en pixels)] des éléments cliquables de l'écran."""
    return [(n, boite_noeud(n)) for n in noeuds_ecran(xml)
            if n.get("clickable") == "true" and boite_noeud(n)]


def en_pct(b, largeur, hauteur):
    return (b[0] / largeur * 100, b[1] / hauteur * 100, b[2] / largeur * 100, b[3] / hauteur * 100)


def trouver_boutons(xml, largeur, hauteur):
    """Cherche le cœur, le bouton actualiser et les onglets dans la description de l'écran ; boîtes en %."""
    boutons = cliquables(xml)
    trouves = {}

    # Cœur : le plus haut des boutons « , nombre » de la colonne de droite (commentaires = le suivant)
    coeurs = [b for n, b in boutons
              if re.fullmatch(RE_COMPTEUR, n.get("content-desc", ""))
              and b[0] > largeur * 0.7]
    if coeurs:
        x1, y1, x2, _ = min(coeurs, key=lambda b: b[1])
        trouves["like"] = en_pct((x1, y1, x2, y1 + (x2 - x1)), largeur, hauteur)  # le rond, sans le compteur

    # Actualiser : par son nom, sinon le bouton du coin en haut à droite
    noms = config.NOMS_BOUTON_ACTUALISER
    actualiser = [b for n, b in boutons if n.get("content-desc", "").strip().lower() in noms]
    if not actualiser:
        actualiser = [b for n, b in boutons if n.get("class") == "android.widget.Button"
                      and b[0] > largeur * 0.7 and b[3] < hauteur * 0.2]
    if actualiser:
        trouves["actualiser"] = en_pct(min(actualiser, key=lambda b: b[1]), largeur, hauteur)

    # Onglets Shorts et Vidéos, sous le fil
    for cle, noms_onglet in (("shorts", ("shorts",)), ("videos", ("vidéos", "videos"))):
        onglets = [b for n, b in boutons if n.get("content-desc", "").strip().lower() in noms_onglet]
        if onglets:
            trouves[cle] = en_pct(onglets[0], largeur, hauteur)
    return trouves


FICHIER_ECRAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ecran_sans_bouton.xml")


def lire_positions(tel, boutons):
    """Lit les positions du cœur et du bouton actualiser dans Afree ; garde boutons (config) en secours."""
    xml = None
    for essai in range(config.ESSAIS_LECTURE_ECRAN):
        if essai:
            time.sleep(1)
        try:
            xml = tel.lire_ecran()
        except ERREURS_ADB as e:
            journal(f"Lecture de l'écran impossible : {e}")
            xml = None
        trouves = trouver_boutons(xml, tel.largeur, tel.hauteur) if xml else {}
        if len(trouves) == len(boutons):
            break
    for nom in boutons:
        if nom in trouves:
            journal(f"Bouton {nom} trouvé : " + ", ".join(f"{v:.1f}" for v in trouves[nom]))
        else:
            journal(f"Bouton {nom} non trouvé : position de config.py utilisée")
    if xml and len(trouves) < len(boutons):
        # Description de l'écran gardée pour comprendre pourquoi le bouton manque
        try:
            with open(FICHIER_ECRAN, "w", encoding="utf-8") as f:
                f.write(xml)
            journal(f"Description de l'écran enregistrée dans {FICHIER_ECRAN}")
        except OSError as e:
            journal(f"Description de l'écran non enregistrée : {e}")
    return {**boutons, **trouves}


def au_hasard(bornes):
    """Valeur au hasard entre (min, max), toutes aussi probables."""
    return random.uniform(*bornes)


def court_le_plus_souvent(bornes):
    """Valeur entre (min, max), surtout proche du min, comme un temps de réaction humain."""
    mini, maxi = bornes
    return mini + (maxi - mini) * random.random() ** 2


def entier_au_hasard(bornes):
    """Entier entre (min, max) inclus ; un nombre seul est gardé tel quel."""
    if isinstance(bornes, int):
        return bornes
    return random.randint(*bornes)


def humeur_au_hasard():
    """Rythme de cette publication : une humeur de config.HUMEURS, tirée selon sa chance."""
    noms = list(config.HUMEURS)
    poids = [config.HUMEURS[n]["chance"] for n in noms]
    nom = random.choices(noms, weights=poids)[0]
    journal(f"Humeur : {nom}")
    return config.HUMEURS[nom]


def petite_pause():
    """Pause avec Afree ouverte, de DUREE_PAUSE secondes."""
    duree = au_hasard(config.DUREE_PAUSE)
    journal(f"Petite pause de {duree:.0f} s")
    info(f"☕ Petite pause de {duree:.0f} s")
    time.sleep(duree)


class Pauses:
    """Compte les likes (Shorts et Vidéos) et fait une petite pause tous les LIKES_AVANT_PAUSE."""

    def __init__(self):
        self.restants = entier_au_hasard(config.LIKES_AVANT_PAUSE)

    def like_fait(self, entree="⬇️  Scroll"):
        affichage.ajouter_like(entree)
        self.restants -= 1
        if self.restants <= 0:
            petite_pause()
            self.restants = entier_au_hasard(config.LIKES_AVANT_PAUSE)


def pourcentage_orange(zone, debug_path=None):
    """Part (en %) de pixels orange dans l'image zone du cœur."""
    if debug_path:
        zone.save(debug_path)

    # Teinte PIL sur 0-255 : 5-45 ≈ orange / jaune
    hsv = zone.convert("HSV").tobytes()  # octets H, S, V à la suite
    orange = sum(1 for i in range(0, len(hsv), 3)
                 if 5 <= hsv[i] <= 45 and hsv[i + 1] >= 100
                 and hsv[i + 2] >= 80)
    pourcentage = orange / (len(hsv) // 3) * 100

    journal(f"Pourcentage orange : {pourcentage:.2f}%")
    return pourcentage


def coeur_orange(tel, coeur, debug_path=None):
    """True si le cœur (boîte en %) est orange ; nouvelle capture si la valeur est ambiguë (animation)."""
    bas, haut = config.ORANGE_AMBIGU
    for essai in range(1 + config.RECAPTURES_AMBIGU):
        if essai:
            journal("Valeur ambiguë : nouvelle capture")
            time.sleep(config.ATTENTE_RECAPTURE)
        pourcentage = pourcentage_orange(
            tel.capture_zone(sous_boite(coeur, PART_ZONE_COEUR)), debug_path)
        if not bas < pourcentage < haut:
            break
    return pourcentage >= config.SEUIL_ORANGE


def confirmer_like(tel, coeur):
    """Après un clic : True dès que le cœur est orange, revérifié jusqu'à CONFIRMATION_MAX s."""
    time.sleep(config.PAUSE_APRES_LIKE)
    limite = time.monotonic() + config.CONFIRMATION_MAX
    while True:
        if coeur_orange(tel, coeur):
            return True
        if time.monotonic() >= limite:
            return False


def liker(tel, coeur, part_clic):
    """Clique au hasard dans le cœur (part_clic de sa taille), réessaie ; True si le like est pris."""
    for essai in range(1 + config.ESSAIS_LIKE):
        tel.cliquer(*point_dans(coeur, part_clic))
        if confirmer_like(tel, coeur):
            return True
        journal(f"Like non pris en compte (essai {essai + 1})")
    return False


def actualiser_fil(tel, bouton):
    """Clique sur le bouton actualiser d'Afree puis laisse charger les nouvelles vidéos."""
    info("🔄 Que des publications déjà likées : actualisation du fil...")
    tel.cliquer(*point_dans(bouton, config.PART_CLIC_ACTUALISER))
    time.sleep(au_hasard(config.ATTENTE_ACTUALISATION))


def ouvrir_afree(tel, package, message_pret="✅ Afree est prête"):
    """Ouvre Afree (ou la ramène au premier plan) via ADB."""
    info("⏳ Afree en cours de démarrage...")
    tel.adb("shell", "monkey", "-p", package,
            "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(5)
    info(message_pret)
    suivi.signaler("marche")


def relancer_afree(tel, package, raison="🔄 Afree redémarre..."):
    """Ferme puis rouvre Afree via ADB, sans cliquer sur l'interface ; affiche raison avant."""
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


def attendre_deverrouillage(tel):
    """Écran éteint ou verrouillé : le rallume, sinon attend qu'on le déverrouille ; True s'il l'était."""
    if not tel.ecran_verrouille():
        return False
    journal("Écran éteint ou verrouillé")
    tel.adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    tel.adb("shell", "wm", "dismiss-keyguard")  # suffit s'il n'y a pas de code
    time.sleep(1)
    if tel.ecran_verrouille():
        info("🔒 Écran verrouillé : déverrouille le téléphone, le bot reprendra tout seul")
        notifier("Bot Afree en pause", "Écran verrouillé : déverrouille le téléphone", action=None)
        suivi.signaler("pause", "écran verrouillé")
        while tel.ecran_verrouille():
            time.sleep(config.ATTENTE_DEVERROUILLAGE)
        retirer_notification()
    journal("Écran déverrouillé")
    return True


def garder_ecran_allume(tel):
    """Touche Maj envoyée au téléphone : compte comme une activité, l'écran ne se met pas en veille."""
    try:
        tel.adb("shell", "input", "keyevent", "KEYCODE_SHIFT_LEFT")
    except ERREURS_ADB as e:
        journal(f"Écran non réveillé : {e}")


def pause_afree_fermee(tel, package):
    """Ferme Afree, attend 3 à 10 min en gardant l'écran allumé, puis la rouvre."""
    duree = au_hasard(config.DUREE_PAUSE_AFREE_FERMEE)
    reprise = time.strftime("%H:%M", time.localtime(time.time() + duree))
    journal(f"Pause de {duree:.0f} s, Afree fermée")
    info(f"☕ Pause de {duree / 60:.0f} min (Afree fermée), "
         f"reprise vers {reprise}")
    suivi.signaler("pause", f"pause de {duree / 60:.0f} min")
    tel.adb("shell", "am", "force-stop", package)

    # Mise en veille de l'écran allongée le temps de la pause (marche sur batterie), puis remise
    reglage = ("system", "screen_off_timeout")
    avant = None
    try:
        avant = tel.adb("shell", "settings", "get", *reglage,
                        text=True).stdout.strip()
        tel.adb("shell", "settings", "put", *reglage,
                str(round((duree + 120) * 1000)))
    except ERREURS_ADB as e:
        journal(f"Écran non gardé allumé : {e}")
    try:
        fin = time.monotonic() + duree
        while True:
            reste = fin - time.monotonic()
            if reste <= 0:
                break
            time.sleep(min(reste, config.REVEIL_ECRAN))
            garder_ecran_allume(tel)
    finally:
        if avant is not None:
            if not avant.isdigit():  # valeur illisible : 1 min par défaut
                avant = "60000"
            try:
                tel.adb("shell", "settings", "put", *reglage, avant)
            except ERREURS_ADB as e:
                journal(f"Réglage de l'écran non remis : {e}")
    attendre_deverrouillage(tel)
    ouvrir_afree(tel, package, "✅ Afree est prête, le bot reprend")


def fil_deja_like(tel, package, bouton_actualiser):
    """Trop de publications déjà likées : pause Afree fermée ou actualisation du fil, au hasard."""
    if package and random.random() < config.CHANCE_PAUSE_AFREE_FERMEE:
        pause_afree_fermee(tel, package)
    else:
        actualiser_fil(tel, bouton_actualiser)


# ---- Onglet Vidéos ----

# Les vignettes sont repérées sur une capture (environ 0,2 s) et non en lisant l'écran
# avec uiautomator (2 à 5 s). La marge gauche (avant 4 % de la largeur) est toujours le fond :
# une ligne qui en diffère sur une bonne part de sa largeur est occupée (image ou texte).
COLONNES_LISTE = 54        # points testés par ligne (un tous les 20 px sur 1080)
PART_LIGNE_OCCUPEE = 0.25  # part des points différents du fond pour qu'une ligne soit occupée
ECART_FOND = 30            # écart de couleur (somme R+V+B) au-delà duquel un point n'est pas le fond
ECART_EMPREINTE = 6        # écart moyen (0-255) en dessous duquel deux vignettes sont la même
TROU_MAX = 8               # lignes de fond tolérées dans une vignette (image avec une bande unie)


def vignettes_capture(image):
    """Vignettes entières visibles sur la capture de ZONE_LISTE_VIDEOS, de haut en bas :
    [(empreinte, boîte en % de l'écran)]. L'empreinte reconnaît une vignette déjà ouverte."""
    largeur, hauteur = image.size
    points = image.resize((COLONNES_LISTE, hauteur), Image.NEAREST)
    pas = largeur / COLONNES_LISTE
    fond_x = int(largeur * 0.03 / pas)                       # dans la marge gauche
    gauche, droite = int(largeur * 0.06 / pas), int(largeur * 0.94 / pas)
    # Tout est calculé par Pillow d'un coup (une boucle Python point par point prend 0,3 s et plus
    # sur le téléphone) : écart de chaque point au fond de sa ligne, R+V+B (plafonné à 255)
    fond = points.crop((fond_x, 0, fond_x + 1, hauteur)).resize((droite - gauche, hauteur), Image.NEAREST)
    r, v, b = ImageChops.difference(points.crop((gauche, 0, droite, hauteur)), fond).split()
    differents = ImageChops.add(ImageChops.add(r, v), b).point(lambda e: 255 if e > ECART_FOND else 0)
    # Part des points différents par ligne : moyenne de chaque ligne (0 à 255)
    parts = differents.resize((1, hauteur), Image.BOX).getdata()
    occupees = [p >= 255 * PART_LIGNE_OCCUPEE for p in parts]

    # Suites de lignes occupées (petits trous tolérés)
    blocs, debut, trou = [], None, 0
    for y, occupee in enumerate(occupees + [False] * (TROU_MAX + 1)):
        if occupee:
            if debut is None:
                debut = y
            trou = 0
        elif debut is not None:
            trou += 1
            if trou > TROU_MAX:
                blocs.append((debut, y - trou + 1))
                debut, trou = None, 0

    haut_pct, bas_pct = config.ZONE_LISTE_VIDEOS
    hauteur_ecran_px = hauteur / (bas_pct - haut_pct) * 100
    vignettes = []
    mini, maxi = config.HAUTEUR_VIGNETTE
    for y1, y2 in blocs:
        if not mini <= (y2 - y1) / hauteur_ecran_px * 100 <= maxi:
            continue  # texte, vignette coupée (traitée après un défilement) ou vidéo ouverte
        empreinte = image.crop((0, y1, largeur, y2)).convert("L").resize((32, 16))
        boite = (6, haut_pct + y1 / hauteur * (bas_pct - haut_pct),
                 94, haut_pct + y2 / hauteur * (bas_pct - haut_pct))
        vignettes.append((empreinte, boite))
    return vignettes


def deja_vue(empreinte, vues):
    """True si l'empreinte ressemble à celle d'une vignette déjà ouverte."""
    return any(ecart(empreinte, autre) <= ECART_EMPREINTE for autre in vues)


def liste_videos_affichee(xml):
    """True si l'écran montre la liste de l'onglet Vidéos (onglet sélectionné)."""
    return any(n.get("content-desc", "").strip().lower() in ("vidéos", "videos")
               and n.get("selected") == "true" for n in noeuds_ecran(xml))


def boutons_page_video(xml, largeur, hauteur):
    """Sur une vidéo ouverte : {"like", "fermer"} en % (like absent : ce n'est pas une vidéo ouverte)."""
    boutons = cliquables(xml)
    trouves = {}
    # Cœur : le premier des boutons « , nombre » (commentaires = celui de droite)
    compteurs = [b for n, b in boutons
                 if re.fullmatch(RE_COMPTEUR, n.get("content-desc", "")) and b[0] < largeur * 0.7]
    if compteurs:
        trouves["like"] = en_pct(min(compteurs, key=lambda b: (b[1], b[0])), largeur, hauteur)
    fermer = [b for _, b in boutons if b[0] > largeur * 0.85 and b[3] < hauteur * 0.12]
    if fermer:
        trouves["fermer"] = en_pct(min(fermer, key=lambda b: b[1]), largeur, hauteur)
    return trouves


def lire_ecran_essais(tel):
    """Description de l'écran, en réessayant (ESSAIS_LECTURE_ECRAN) ; None si Android n'y arrive pas."""
    for essai in range(config.ESSAIS_LECTURE_ECRAN):
        if essai:
            time.sleep(1)
        xml = tel.lire_ecran()
        if xml:
            return xml
    return None


ECART_IMAGES = 12  # écart moyen (0-255) entre deux captures au-delà duquel l'écran a changé


def ecart(image_a, image_b):
    """Écart moyen (0-255) entre deux captures de la même zone."""
    moyennes = ImageStat.Stat(ImageChops.difference(image_a, image_b)).mean
    return sum(moyennes) / len(moyennes)


def zone_dans_capture(tel, capture, haut_capture, boite):
    """Découpe boite (en % de l'écran) dans une capture qui commence à haut_capture (%) :
    mêmes pixels que tel.capture_zone(boite), sans nouvelle capture."""
    gauche, haut, droite, bas = boite
    decalage = round(tel.hauteur * haut_capture / 100)
    return capture.crop((round(tel.largeur * gauche / 100), round(tel.hauteur * haut / 100) - decalage,
                         round(tel.largeur * droite / 100), round(tel.hauteur * bas / 100) - decalage))


def orange_zone(zone):
    """% d'orange au centre de la zone du cœur (comme coeur_orange, sans nouvelle capture)."""
    largeur, hauteur = zone.size
    marge_x, marge_y = largeur * (1 - PART_ZONE_COEUR) / 2, hauteur * (1 - PART_ZONE_COEUR) / 2
    return pourcentage_orange(zone.crop((round(marge_x), round(marge_y),
                                         round(largeur - marge_x), round(hauteur - marge_y))))


CONTRASTE_CROIX = 15  # écart-type (0-255) de la zone de la croix au-delà duquel la croix est affichée


def croix_visible(tel):
    """True si la croix d'une vidéo ouverte est à l'écran (zone unie : autre page, ex. profil du créateur)."""
    contraste = ImageStat.Stat(tel.capture_zone(config.BOUTON_FERMER_VIDEO).convert("L")).stddev[0]
    journal(f"Contraste de la croix : {contraste:.1f}")
    return contraste > CONTRASTE_CROIX


def onglets_affiches(xml):
    """True si l'écran montre les onglets Shorts / Vidéos (et non une page ouverte par-dessus)."""
    return any(n.get("content-desc", "").strip().lower() in ("shorts", "vidéos", "videos")
               for n in noeuds_ecran(xml))


def enregistrer_ecran(tel, fichier, image=None):
    """Garde ce que le bot voyait (image donnée, sinon capture de l'écran entier) pour comprendre un imprévu."""
    try:
        (image if image is not None else tel.capture()).save(fichier)
        journal(f"Écran enregistré dans {fichier}")
    except ERREURS_ADB as e:
        journal(f"Écran non enregistré : {e}")


def traiter_video(tel, vignette, liste, rythme, pauses):
    """Ouvre la vidéo, la like si besoin, la referme, au rythme des Shorts.

    liste : la zone du cœur telle qu'elle est sur la liste (découpée dans la capture de la liste).
    Retourne (résultat, liste_revenue) : résultat "deja", "likee", "refusee" (Afree n'a pas pris
    le like), "echec" ou "pas_ouverte", liste_revenue False si le retour à la liste n'a pas été vu
    (la liste doit être relue).
    Pas de lecture d'écran (une vidéo en lecture la bloque 15 s) ni d'attente fixe : les clics
    partent sans attendre (tel.cliquer_vite) et le bot capture la zone du cœur toutes les
    INTERVALLE_CAPTURE_VIDEO (des captures sans arrêt ralentissent le téléphone et les clics).
    """
    debut = time.monotonic()
    coeur = config.BOUTON_LIKE_VIDEO
    intervalle = config.INTERVALLE_CAPTURE_VIDEO
    tel.cliquer_vite(*point_dans(vignette, rythme["part_clic"]))

    # Ouverture : la zone du cœur quitte la liste. Orange franc = déjà likée, tout de suite ;
    # sinon on attend deux captures pareilles (fin de l'animation) avant de cliquer,
    # car un clic sur un cœur pas encore affiché pourrait retirer un like.
    limite = debut + config.OUVERTURE_VIDEO_MAX
    precedente, resultat, page = None, None, None
    while time.monotonic() < limite:
        zone = tel.capture_zone(coeur)
        if ecart(zone, liste) <= ECART_IMAGES:
            time.sleep(intervalle)
            continue  # encore la liste
        page = zone
        orange = orange_zone(zone)
        if orange >= config.ORANGE_AMBIGU[1]:
            resultat = "deja"
            break
        if precedente is not None and ecart(zone, precedente) <= ECART_IMAGES:
            resultat = "deja" if orange >= config.SEUIL_ORANGE else "a_liker"
            break
        precedente = zone
        time.sleep(intervalle)
    ouverte = time.monotonic() - debut
    if resultat is None:
        if precedente is None:
            journal("Vidéo non ouverte : l'écran n'a pas changé")
            return "pas_ouverte", False
        journal("La zone du cœur ne se fige pas")
        resultat = "echec"  # rien n'est cliqué : un clic au hasard pourrait retirer un like
    elif resultat == "a_liker":
        resultat = "refusee"
        for essai in range(1 + config.ESSAIS_LIKE_VIDEO):
            tel.cliquer_vite(*point_dans(coeur, rythme["part_clic"]))
            fin_essai = time.monotonic() + config.CONFIRMATION_LIKE_VIDEO
            while time.monotonic() < fin_essai:
                time.sleep(intervalle)
                page = tel.capture_zone(coeur)
                if orange_zone(page) >= config.SEUIL_ORANGE:
                    resultat = "likee"
                    break
            if resultat == "likee":
                break
            journal(f"Like non pris en compte (essai {essai + 1})")
            if not croix_visible(tel):
                # Le clic a ouvert autre chose : le profil du créateur (mise en page de cette vidéo
                # différente). Retour à la vidéo, sans recliquer au même endroit.
                journal("Page de la vidéo quittée (profil du créateur ?) : retour en arrière")
                tel.adb("shell", "input", "keyevent", "KEYCODE_BACK")
                fin_retour = time.monotonic() + config.FERMETURE_VIDEO_MAX
                while time.monotonic() < fin_retour and not croix_visible(tel):
                    time.sleep(intervalle)
                page = tel.capture_zone(coeur)
                break
        if resultat == "refusee":
            enregistrer_ecran(tel, "debug_video.png")  # la vidéo, pour voir où est son cœur
    decide = time.monotonic() - debut

    # Fermeture : la liste revient (zone du cœur comme sur la liste). Si la zone quitte la vidéo
    # pour un autre écran stable (liste qui a bougé...), inutile d'attendre : la liste sera relue.
    tel.cliquer_vite(*point_dans(config.BOUTON_FERMER_VIDEO, 0.5))
    revenue, precedente = False, None
    limite = time.monotonic() + config.FERMETURE_VIDEO_MAX
    while time.monotonic() < limite:
        time.sleep(intervalle)
        zone = tel.capture_zone(coeur)
        if ecart(zone, liste) <= ECART_IMAGES:
            revenue = True
            break
        if page is not None and ecart(zone, page) > ECART_IMAGES:
            if precedente is not None and ecart(zone, precedente) <= ECART_IMAGES:
                break
            precedente = zone
    if not revenue:
        journal("Retour à la liste non vu : elle sera relue")
    journal(f"Vidéo traitée en {(time.monotonic() - debut) * 1000:.0f} ms "
            f"(ouverte à {ouverte * 1000:.0f}, décidée à {decide * 1000:.0f})")
    if resultat == "likee":
        pauses.like_fait("🎬 Vidéo")  # après la fermeture : une petite pause se fait sur la liste
    return resultat, revenue


def parcourir_videos(tel, package, boutons, abonnement, pauses):
    """Onglet Vidéos : ouvre les vidéos une à une, like celles qui ne le sont pas, puis revient aux Shorts.

    Une capture par écran de liste repère les vignettes : toutes ses nouvelles vidéos sont traitées
    à la suite, puis la liste défile. La lecture d'écran (lente) ne sert qu'en cas d'imprévu.
    Retourne "shorts" (de retour sur les Shorts), "relance" (Afree relancée) ou "arret" (abonnement fini).
    """
    info("🎬 Shorts déjà likés : passage à l'onglet Vidéos")
    tel.cliquer(*point_dans(boutons["videos"], config.PART_CLIC_ONGLET))
    time.sleep(au_hasard(config.ATTENTE_ONGLET))

    vues = []  # empreintes des vignettes déjà ouvertes
    seuil = entier_au_hasard(config.MAX_DEJA_LIKEES_VIDEOS)
    # deja : déjà likées d'affilée ; refus : likes refusés par Afree d'affilée ;
    # blocages : vidéo non ouverte, liste introuvable... d'affilée (une vidéo ouverte les remet à 0)
    compte = {"deja": 0, "refus": 0, "blocages": 0}

    def noter(resultat):
        """Compte le résultat d'une vidéo ; "relance" si Afree a dû être relancée."""
        if resultat == "deja":
            compte["deja"] += 1
            compte["refus"] = compte["blocages"] = 0
            journal(f"Déjà likée ({compte['deja']} d'affilée, seuil {seuil})")
            affichage.publication("☑️  Déjà likée", "🎬 Vidéo")
        elif resultat == "likee":
            compte["deja"] = compte["refus"] = compte["blocages"] = 0
        elif resultat == "refusee":
            # La vidéo s'est ouverte mais Afree n'a pas pris le like : vidéo suivante
            compte["blocages"] = 0
            compte["refus"] += 1
            journal(f"Vidéo : like refusé ({compte['refus']} d'affilée)")
            affichage.publication("⏭️  Like refusé, vidéo suivante", "🎬 Vidéo")
            if compte["refus"] >= config.REFUS_LIKE_AVANT_RELANCE:
                retablir_afree(tel, package)  # Afree rouvre sur les Shorts
                return "relance"
        elif attendre_deverrouillage(tel):
            if package:
                ouvrir_afree(tel, package, "✅ Écran déverrouillé, le bot reprend")
            compte["blocages"] = 0
        else:
            compte["blocages"] += 1
            journal(f"Vidéo : blocage ({compte['blocages']} d'affilée)")
            affichage.publication(
                f"⚠️  Afree ne répond pas ({compte['blocages']} sur {config.BLOCAGES_AVANT_RELANCE})",
                "🎬 Vidéo")
            if (compte["blocages"] >= config.BLOCAGES_AVANT_RELANCE
                    or not licence.internet_ok()):
                retablir_afree(tel, package)  # Afree rouvre sur les Shorts
                return "relance"
        return None

    sans_nouvelle = 0
    while compte["deja"] < seuil:
        if not abonnement.encore_valide():
            return "arret"
        rythme = humeur_au_hasard()
        debut = time.monotonic()
        # Aucune vignette : les images sont peut-être encore en chargement, on recapture
        for essai in range(1 + config.RECAPTURES_LISTE):
            if essai:
                time.sleep(config.ATTENTE_RECAPTURE_LISTE)
            debut_capture = time.monotonic()
            capture = tel.capture_zone((0, config.ZONE_LISTE_VIDEOS[0], 100, config.ZONE_LISTE_VIDEOS[1]))
            duree_capture = time.monotonic() - debut_capture
            vignettes = vignettes_capture(capture)
            if vignettes:
                break
        liste = zone_dans_capture(tel, capture, config.ZONE_LISTE_VIDEOS[0], config.BOUTON_LIKE_VIDEO)
        nouvelles = [v for v in vignettes if not deja_vue(v[0], vues)]
        journal(f"Liste : {len(vignettes)} vignettes, {len(nouvelles)} nouvelles "
                f"({time.monotonic() - debut:.2f} s, dont capture {duree_capture:.2f} s)")
        xml = None
        if not vignettes:
            enregistrer_ecran(tel, "debug_liste.png", capture)
            # Aucune vignette : fin de liste, vidéo restée ouverte, fenêtre... : lecture de l'écran
            xml = lire_ecran_essais(tel)
        if not vignettes and not (xml and liste_videos_affichee(xml)):
            # Ni la liste ni lisible : vidéo restée ouverte, fenêtre surgissante...
            journal("Liste des vidéos introuvable")
            if xml and "like" in boutons_page_video(xml, tel.largeur, tel.hauteur):
                tel.adb("shell", "input", "keyevent", "KEYCODE_BACK")  # vidéo restée ouverte
            elif xml and not onglets_affiches(xml):
                journal("Autre page ouverte (profil du créateur ?) : retour en arrière")
                tel.adb("shell", "input", "keyevent", "KEYCODE_BACK")
                time.sleep(1)
            elif not xml:
                # Écran illisible : sans doute une vidéo en lecture restée ouverte, on tente la croix
                tel.cliquer(*point_dans(config.BOUTON_FERMER_VIDEO, 0.5))
                time.sleep(1)
            if noter("echec") == "relance":
                return "relance"
            continue

        if not nouvelles:
            sans_nouvelle += 1
            if sans_nouvelle > config.SCROLLS_SANS_NOUVELLE_VIDEO:
                journal("Fin de la liste des vidéos")
                break
        else:
            sans_nouvelle = 0
        tout_bon = True
        for empreinte, vignette in nouvelles:
            if compte["deja"] >= seuil:
                break
            if not abonnement.encore_valide():
                return "arret"
            vues.append(empreinte)
            journal(f"Vidéo : vignette de {vignette[1]:.0f} à {vignette[3]:.0f} % de la hauteur")
            resultat, revenue = traiter_video(tel, vignette, liste, rythme, pauses)
            if noter(resultat) == "relance":
                return "relance"
            if resultat == "pas_ouverte":
                vues.remove(empreinte)  # elle sera retentée
                time.sleep(config.ATTENTE_VIDEO_NON_OUVERTE)
            if not revenue or resultat not in ("deja", "likee", "refusee"):
                tout_bon = False  # la liste a pu bouger : relire l'écran avant de toucher une vignette
                break
        if tout_bon and compte["deja"] < seuil:
            tel.scroller(config.SCROLL_LISTE_MS, config.SCROLL_LISTE_DEBUT_Y,
                         config.SCROLL_LISTE_FIN_Y)
            time.sleep(au_hasard(config.ATTENTE_APRES_SCROLL_LISTE))

    info("↩️  Retour aux Shorts")
    tel.cliquer(*point_dans(boutons["shorts"], config.PART_CLIC_ONGLET))
    time.sleep(au_hasard(config.ATTENTE_ONGLET))
    return "shorts"


def lancer(device_id, relancer_apres=None, debug_coeur=False,
           like=config.BOUTON_LIKE, actualiser=config.BOUTON_ACTUALISER):
    """Boucle principale : scroll, détection du like, clic (options : voir config.TELEPHONES)."""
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

    # Positions du cœur, du bouton actualiser et des onglets, lues dans Afree (config.py en secours)
    boutons = lire_positions(tel, {"like": like, "actualiser": actualiser,
                                   "shorts": config.ONGLET_SHORTS,
                                   "videos": config.ONGLET_VIDEOS})
    coeur = boutons["like"]

    scroller_avant = False  # False : la publication à l'écran (haut du fil) n'a pas encore été vue
    deja_likees = 0  # d'affilée
    echecs_like = 0  # publications d'affilée où le like n'a pas pris
    pauses = Pauses()
    seuil_deja_likees = entier_au_hasard(relancer_apres) if relancer_apres \
        else None
    suivi.signaler("marche")
    try:
        while True:
            if not abonnement.encore_valide():
                arreter_bot("abonnement expiré")
                break
            try:
                debut = time.monotonic()
                rythme = humeur_au_hasard()
                if scroller_avant:
                    tel.scroller(rythme["scroll_ms"])
                scroller_avant = True
                time.sleep(court_le_plus_souvent(rythme["regard"]))
                if random.random() < rythme["lecture"]:
                    # On s'attarde sur cette publication
                    lecture = court_le_plus_souvent(rythme["duree_lecture"])
                    journal(f"Lecture de la publication ({lecture:.1f} s)")
                    time.sleep(lecture)
                debug_path = "debug_coeur.png" if debug_coeur else None

                if coeur_orange(tel, coeur, debug_path):
                    deja_likees += 1
                    journal(f"Déjà likée ({deja_likees} d'affilée, "
                            f"seuil {seuil_deja_likees})")
                    affichage.publication("☑️  Déjà likée")
                    if seuil_deja_likees and deja_likees >= seuil_deja_likees:
                        # Onglet Vidéos, puis retour aux Shorts : actualisation ou pause Afree fermée
                        if parcourir_videos(tel, package, boutons, abonnement,
                                            pauses) == "shorts":
                            fil_deja_like(tel, package, boutons["actualiser"])
                        scroller_avant = False
                        deja_likees = 0
                        echecs_like = 0
                        seuil_deja_likees = entier_au_hasard(relancer_apres)
                elif liker(tel, coeur, rythme["part_clic"]):
                    pauses.like_fait()
                    deja_likees = 0
                    echecs_like = 0
                elif attendre_deverrouillage(tel):
                    # Like raté car l'écran était verrouillé : Afree ramenée devant, même publication revue
                    if package:
                        ouvrir_afree(tel, package, "✅ Écran déverrouillé, le bot reprend")
                    scroller_avant = False
                    echecs_like = 0
                else:
                    # Afree sans doute bloquée (pas d'Internet, fenêtre surgissante...) : on la relance
                    echecs_like += 1
                    journal(f"Like impossible ({echecs_like} publication(s)"
                            " d'affilée)")
                    affichage.publication(
                        f"⚠️  Afree ne répond pas ({echecs_like} sur "
                        f"{config.ECHECS_LIKE_AVANT_RELANCE})")
                    if (echecs_like >= config.ECHECS_LIKE_AVANT_RELANCE
                            or not licence.internet_ok()):
                        retablir_afree(tel, package)
                        scroller_avant = False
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
    """Lance le bot et le relance après une erreur imprévue, sauf Ctrl+C ou abonnement fini."""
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
    # python main.py [nom de config.TELEPHONES | id ADB] ; sans argument : le seul connecté
    device_id, options = choisir_telephone(sys.argv[1] if len(sys.argv) > 1
                                           else None)
    lancer_sans_arret(device_id, **options)
