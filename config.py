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

# Nombre de publications déjà likées d'affilée avant de relancer Afree
MAX_DEJA_LIKEES = 30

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
