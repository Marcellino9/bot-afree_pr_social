# config.py
import os

# Chemin vers ADB (Windows) ; ailleurs (Termux, Linux) : "adb" du PATH
ADB_PATH = (r"C:\Program Files\Android\sdk\platform-tools\adb.exe"
            if os.name == "nt" else "adb")

# Adresse du serveur d'abonnements (Vercel)
SERVEUR_LICENCE = "https://bot-afree-one.vercel.app"

# Sous Termux : secondes laissées pour ouvrir Afree avant de démarrer
DELAI_TERMUX = 10

# Paquet Android d'Afree (ex. "com.exemple.afree") ; None = détecté au démarrage
PACKAGE_AFREE = None

# Boutons d'Afree, boîtes (gauche, haut, droite, bas) en % : lus dans Afree au démarrage, sinon ces valeurs
BOUTON_LIKE = (85.7, 48.2, 96.9, 53.3)        # rond du cœur, mesuré sur un écran 1080x2400
BOUTON_ACTUALISER = (85.7, 5.8, 95.9, 10.3)   # bouton actualiser, même écran
NOMS_BOUTON_ACTUALISER = ("réessayer", "retry", "actualiser", "refresh", "recharger", "reload")
ONGLET_SHORTS = (0.0, 88.1, 33.3, 91.5)       # onglets sous le fil, même écran
ONGLET_VIDEOS = (33.3, 88.1, 66.7, 91.5)
ESSAIS_LECTURE_ECRAN = 2   # essais de lecture des positions au démarrage

# Vitesse du bot en secondes : trop bas, des likes sont manqués
PAUSE_APRES_LIKE = 0.1     # attente avant de vérifier que le cœur est orange
ESSAIS_LIKE = 3            # nouveaux clics si le like n'a pas été pris
CONFIRMATION_MAX = 1.0     # temps max de revérification du cœur avant de recliquer

# Détection du cœur orange (% de la zone du cœur)
SEUIL_ORANGE = 20          # à partir de ce %, la publication est likée
ORANGE_AMBIGU = (5, 25)    # entre ces %, le cœur est sans doute en pleine animation : nouvelle capture
RECAPTURES_AMBIGU = 2      # nouvelles captures au plus pour une valeur ambiguë
ATTENTE_RECAPTURE = 0.3    # secondes avant une nouvelle capture

# Écran verrouillé ou éteint
REVEIL_ECRAN = 30          # pendant la pause Afree fermée, l'écran est « touché » toutes les 30 s pour ne pas se verrouiller
ATTENTE_DEVERROUILLAGE = 3 # secondes entre deux vérifications quand on attend le déverrouillage

# ---- Comportement humain : chaque (min, max) est tiré au hasard à chaque fois ----

# Scroll : positions de départ et d'arrivée du pouce, en % de l'écran
SCROLL_X = (35, 65)
SCROLL_DEBUT_Y = (72, 85)
SCROLL_FIN_Y = (22, 35)

# Humeurs : une humeur tirée au hasard à chaque publication (détail des réglages à droite).
# Seule « rapide » est gardée ; pour en remettre une autre, ajouter une entrée avec sa chance.
HUMEURS = {
    "rapide": {
        "chance": 100,               # poids de l'humeur au moment d'en choisir une
        "regard": (0.1, 0.25),       # attente après le scroll (s), surtout courte
        "scroll_ms": (180, 280),     # durée du glissement du pouce (ms)
        "part_clic": 0.5,            # zone de clic : centre du cœur, part de sa taille
        "lecture": 0.02,             # chance de s'attarder sur une publication
        "duree_lecture": (1, 2.5),   # durée de l'arrêt (s), surtout courte
    },
}

# Petites pauses, Afree ouverte, après un nombre de likes au hasard
LIKES_AVANT_PAUSE = (40, 130)
DUREE_PAUSE = (3, 8)             # durée de la pause (s)

# Déjà likées d'affilée dans les Shorts : seuil au hasard, puis passage par l'onglet Vidéos,
# puis retour aux Shorts et pause Afree fermée ou actualisation du fil
MAX_DEJA_LIKEES = (5, 15)
CHANCE_PAUSE_AFREE_FERMEE = 0.2        # 20 % pause, 80 % actualisation
DUREE_PAUSE_AFREE_FERMEE = (180, 600)  # 3 à 10 min, écran gardé allumé
ATTENTE_ACTUALISATION = (2, 4)         # secondes laissées pour charger les nouvelles vidéos
PART_CLIC_ACTUALISER = 0.3             # zone de clic : centre du bouton, part de sa taille

# Onglet Vidéos : liste de vidéos, chacune ouverte pour la liker puis refermée
MAX_DEJA_LIKEES_VIDEOS = (10, 15)      # déjà likées d'affilée avant le retour aux Shorts
BOUTON_LIKE_VIDEO = (19.1, 54.0, 36.2, 58.4)    # pastille du cœur d'une vidéo ouverte (écran 1080x2400)
BOUTON_FERMER_VIDEO = (89.8, 5.3, 95.9, 8.1)    # croix en haut à droite, même écran
ATTENTE_ONGLET = (2, 3)                # secondes après un changement d'onglet
OUVERTURE_VIDEO_MAX = 2.0              # secondes max pour voir la vidéo s'ouvrir (le bot n'attend que le nécessaire :
FERMETURE_VIDEO_MAX = 3.0              # il capture le cœur en boucle) ; secondes max pour voir la liste revenir
INTERVALLE_CAPTURE_VIDEO = 0.15        # secondes entre deux captures du cœur (soulage le téléphone)
ESSAIS_LIKE_VIDEO = 2                  # nouveaux clics si le like n'est pas pris (au-delà : vidéo suivante)
CONFIRMATION_LIKE_VIDEO = 1.5          # secondes laissées à chaque clic pour voir le cœur orange
REFUS_LIKE_AVANT_RELANCE = 5           # likes refusés d'affilée avant de relancer Afree
BLOCAGES_AVANT_RELANCE = 3             # vidéo non ouverte, liste introuvable... d'affilée avant de relancer Afree
ATTENTE_VIDEO_NON_OUVERTE = 1.0        # secondes avant de relire la liste si une vidéo ne s'ouvre pas
RECAPTURES_LISTE = 3                   # nouvelles captures de la liste si aucune vignette (images en chargement)
ATTENTE_RECAPTURE_LISTE = 0.5          # secondes entre ces captures
PART_CLIC_ONGLET = 0.4                 # zone de clic : centre de l'onglet, part de sa taille
SCROLL_LISTE_DEBUT_Y = (74, 80)        # défilement de la liste : environ une vidéo (32 % de l'écran)
SCROLL_LISTE_FIN_Y = (44, 50)
SCROLL_LISTE_MS = (300, 400)
ATTENTE_APRES_SCROLL_LISTE = (0.3, 0.5)  # secondes laissées à la liste pour s'arrêter avant la capture
ZONE_LISTE_VIDEOS = (5.75, 88.0)       # haut et bas (%) de la liste : capturée pour y repérer les vignettes
HAUTEUR_VIGNETTE = (21, 30)            # % de l'écran : une vignette entière en fait 23 sur le Redmi
                                       # (plus petite : coupée ou texte ; plus grande : vidéo ouverte)
SCROLLS_SANS_NOUVELLE_VIDEO = 3        # défilements sans nouvelle vidéo : fin de la liste, retour aux Shorts

# Auto-réparation : le bot se remet en marche tout seul
ECHECS_LIKE_AVANT_RELANCE = 2  # Shorts : publications d'affilée sans like avant relance
ATTENTE_RECONNEXION = 10       # secondes entre deux essais si Internet ou téléphone coupé
TIMEOUT_ADB = 30               # durée max d'une commande ADB (évite un bot figé)
PORT_FIXE_ADB = 5555           # port ouvert par lancer.sh, rouvert après une coupure Wi-Fi
ALERTE_APRES = 30              # secondes injoignable avant la notification qui vibre
RAPPEL_ALERTE = 300            # secondes entre deux rappels de cette notification

# Affichage Termux : False = messages simples (détails dans bot.log) ; True = tout
AFFICHAGE_DETAILLE = False

# Téléphones connus : options "id" (obligatoire), "relancer_apres", "debug_coeur", "like", "actualiser"
TELEPHONES = {
    "wifi": {
        "id": "adb-320146647528-b8Jcj2._adb-tls-connect._tcp.",
        "relancer_apres": MAX_DEJA_LIKEES,  # (min, max), nombre fixe, ou None = jamais
    },
    # Le téléphone connecté à lui-même depuis Termux (adb tcpip 5555)
    "termux": {
        "id": "localhost:5555",
        "relancer_apres": MAX_DEJA_LIKEES,
    },
    "usb": {
        "id": "R58Y80147VZ",
        "relancer_apres": None,
        "debug_coeur": True,  # sauvegarde la zone du cœur dans debug_coeur.png
    },
}
