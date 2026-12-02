# config.py
import os

# Chemin vers ADB (Windows) ; ailleurs (Termux, Linux) : "adb" du PATH
ADB_PATH = (r"C:\Program Files\Android\sdk\platform-tools\adb.exe"
            if os.name == "nt" else "adb")

# Adresse du serveur d'abonnements (Vercel)
SERVEUR_LICENCE = "https://bot-afree-one.vercel.app"

# Sous Termux : secondes laissées pour ouvrir Afree avant de démarrer
DELAI_TERMUX = 10

# Nom du paquet Android d'Afree (ex. "com.exemple.afree").
# None = détecté automatiquement au démarrage (Afree doit être ouverte).
PACKAGE_AFREE = None

# Coordonnées par défaut en % de l'écran (mesurées sur un écran 480x854)
LIKE_X, LIKE_Y = 92.7, 48.7  # bouton cœur (445, 416)

# Vitesse du bot (en secondes). Trop bas : likes manqués ; trop rapide
# peut aussi paraître suspect à Afree.
DUREE_SCROLL_MS = 250      # durée du glissement vers la publication suivante
PAUSE_APRES_SCROLL = 0.1   # attente que la publication soit bien en place
PAUSE_APRES_LIKE = 0.1     # attente avant de vérifier que le cœur est orange
ESSAIS_LIKE = 3            # nouveaux clics si le like n'a pas été pris
# Temps max pendant lequel on revérifie le cœur avant de recliquer
# (évite de retirer un like qui s'affichait simplement avec du retard)
CONFIRMATION_MAX = 1.0

# Nombre de publications déjà likées d'affilée avant de relancer Afree
MAX_DEJA_LIKEES = 30

# Auto-réparation : le bot se remet en marche tout seul
# Publications d'affilée où le like ne passe pas avant de relancer Afree
ECHECS_LIKE_AVANT_RELANCE = 2
# Secondes entre deux tentatives quand Internet ou le téléphone est coupé
ATTENTE_RECONNEXION = 10
# Durée max d'une commande ADB (évite que le bot reste figé)
TIMEOUT_ADB = 30
# Port fixe ouvert par lancer.sh (adb tcpip) ; rouvert tout seul si le
# Wi-Fi a été coupé puis reconnecté
PORT_FIXE_ADB = 5555
# Téléphone injoignable depuis ce nombre de secondes : notification qui
# vibre pour rallumer le Débogage sans fil (appli Termux:API), puis rappel
ALERTE_APRES = 30
RAPPEL_ALERTE = 300

# Affichage dans Termux : False = messages simples pour l'utilisateur
# (les détails techniques vont dans bot.log) ; True = tout afficher (dev)
AFFICHAGE_DETAILLE = False

# Téléphones connus. Options possibles par téléphone :
#   "id"             : identifiant ADB (voir `adb devices`)  — obligatoire
#   "relancer_apres" : nb de déjà likées d'affilée avant relance (None = jamais)
#   "debug_coeur"    : True pour sauvegarder la zone du cœur (debug_coeur.png)
#   "like"           : (x %, y %) si le cœur n'est pas au même endroit
TELEPHONES = {
    "wifi": {
        "id": "adb-320146647528-b8Jcj2._adb-tls-connect._tcp.",
        "relancer_apres": MAX_DEJA_LIKEES,
    },
    # Le téléphone connecté à lui-même depuis Termux (adb tcpip 5555)
    "termux": {
        "id": "localhost:5555",
        "relancer_apres": MAX_DEJA_LIKEES,
    },
    "usb": {
        "id": "R58Y80147VZ",
        "relancer_apres": None,
        "debug_coeur": True,
    },
}
