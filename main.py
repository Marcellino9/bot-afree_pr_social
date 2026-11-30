
import subprocess
import time
from io import BytesIO
from PIL import ImageOps, ImageEnhance, Image
import pytesseract

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

from config import *
TELEPHONE_WIFI = "adb-320146647528-b8Jcj2._adb-tls-connect._tcp."


def adb(*args, device_id=TELEPHONE_WIFI, text=False):
    return subprocess.run(
        [ADB_PATH, "-s", device_id, *args],
        capture_output=True,
        text=text,
        check=True
    )




def get_screen_size(device_id=TELEPHONE_WIFI):
    """Récupère la résolution du téléphone sélectionné."""

    output = adb(
        "shell", "wm", "size",
        device_id=device_id,
        text=True
    ).stdout

    for line in output.splitlines():
        if "x" in line:
            width, height = line.split(":")[-1].strip().split("x")
            return int(width), int(height)

    raise RuntimeError("Impossible de lire la résolution.")



def click_percent(x_percent, y_percent):
    """Clique sur l'écran avec des coordonnées en pourcentage."""

    width, height = get_screen_size()

    x = round(width * x_percent / 100)
    y = round(height * y_percent / 100)

    # Sécurité : éviter les clics hors de l'écran
    x = max(0, min(x, width - 1))
    y = max(0, min(y, height - 1))

    print(f"Clic à X={x}, Y={y}")

    adb(
        "shell",
        "input",
        "tap",
        str(x),
        str(y)
    )

def swipe_left_to_right(y_percent, duration=500, start_x_percent=START_x_PERSENT, end_x_percent=END_x_PERSENT):
    width, height = get_screen_size()

    x1 = round(width * start_x_percent / 100)
    x2 = round(width * end_x_percent / 100)
    y = round(height * y_percent / 100)

    x1 = max(0, min(x1, width - 1))
    x2 = max(0, min(x2, width - 1))
    y = max(0, min(y, height - 1))

    print(f"Glissement horizontal : ({x1}, {y}) → ({x2}, {y})")
    adb("shell", "input", "swipe",
        str(x1), str(y), str(x2), str(y), str(duration))

def click_text_suivre():
    # 1. Capture l'écran du téléphone via ADB
    result = subprocess.run(
        [ADB_PATH, "exec-out", "screencap", "-p"],
        capture_output=True,
        check=True
    )

    # 2. Ouvre la capture comme image
    image = Image.open(BytesIO(result.stdout)).convert("RGB")
    image.save("debug_capture.png")
    image_width, image_height = image.size

    # 3. Recherche le texte avec Tesseract
    data = pytesseract.image_to_data(
        image,
        lang="fra",
        config="--psm 11",
        output_type=pytesseract.Output.DICT
    )


    # 4. Repère le mot « suivre »
    for i, word in enumerate(data["text"]):
        word = word.strip().casefold()
        print(f"Mot détecté : '{word}' (confiance {data['conf'][i]})")
        if word == "message":
            try:
                confidence = float(data["conf"][i])
            except (ValueError, TypeError):
                confidence = -1

            if confidence < 40:
                continue

            x = int(data["left"][i])
            y = int(data["top"][i])
            w = int(data["width"][i])
            h = int(data["height"][i])

            # Centre de la zone où le mot a été détecté
            centre_x = x + w // 2
            centre_y = y + h // 2

            # Convertit les coordonnées de l'image
            # vers la résolution utilisée par ADB
            screen_width, screen_height = get_screen_size()

            tap_x = round(centre_x * screen_width / image_width)
            tap_y = round(centre_y * screen_height / image_height)

            adb("shell", "input", "tap", str(tap_x -360), str(tap_y))
            print( f"« suivre » détecté (confiance {confidence:.0f} %). " f"Clic en X={tap_x}, Y={tap_y}")

    print("Le mot « suivre » n'a pas été détecté.")

def detecter_like(
    x_percent=92.7,
    y_percent=48.7,
    rayon=2.5,
    seuil=20
):
    # Capture de l'écran
    result = adb("exec-out", "screencap", "-p")

    image = Image.open(BytesIO(result.stdout)).convert("RGB")

    largeur, hauteur = image.size

    # Position du centre du cercle
    centre_x = round(largeur * x_percent / 100)
    centre_y = round(hauteur * y_percent / 100)

    # Dimensions de la zone à analyser
    rayon_x = round(largeur * rayon / 100)
    rayon_y = round(hauteur * rayon / 100)

    zone = image.crop((
        centre_x - rayon_x,
        centre_y - rayon_y,
        centre_x + rayon_x,
        centre_y + rayon_y
    ))

    # Analyse des couleurs
    pixels = zone.convert("HSV").getdata()

    total = len(pixels)
    pixels_orange = 0

    for h, s, v in pixels:
        if 5 <= h <= 45 and s >= 100 and v >= 80:
            pixels_orange += 1

    pourcentage = pixels_orange / total * 100

    print(f"Pourcentage orange : {pourcentage:.2f}%")

    if pourcentage >= seuil:
        print("❤️ Publication déjà likée")
        return True

    else:
        print("♡ Publication non likée")
        return False

def clique_tache():
    # """cliquer sur une tâches"""

    # print("clique sur une tâche...")
    # click_percent(PREMIER_TACHE_X, PREMIER_TACHE_Y)
    # time.sleep(3)

    # print("clique sur commencer tâche...")
    # click_percent(COMENCER_TACHES_X, COMENCER_TACHES_Y)
    # time.sleep(3)

    # print("naviguer sur le lien de la tâche...")
    # click_percent(LIEN_X, LIEN_Y)
    # time.sleep(5)

    # # clique sur suivre : 
    # print("clique sur suivre...")
    # click_text_suivre() 
    # time.sleep(3)
    # #scroll puis clique pour changer d'interface 
 
    # swipe_left_to_right(y_percent=99)
    # time.sleep(3)

    # #  # clique sur vérifier mon abonnement : 
    # print("clique sur vérifier mon abonnement...")
    # click_percent(VERIFIER_ABONNEMENT_X, VERIFIER_ABONNEMENT_Y)        
    # time.sleep(3)

    # #clique sur tâche suivant 

    # click_percent(TACHE_SUIVANTE_X, TACHES_SUIVANTE_Y)        
    # time.sleep(3)
    # while(True) :
    #     print("clique sur commencer tâche...")
    #     click_percent(COMENCER_TACHES_X, COMENCER_TACHES_Y)
    #     time.sleep(3)
        
    #     print("naviguer sur le lien de la tâche...")
    #     click_percent(LIEN_X, LIEN_Y)
    #     time.sleep(6)
        
    #     # clique sur suivre : 
    #     print("clique sur suivre...")
    #     click_text_suivre()   
    #     time.sleep(3)
    #     #scroll puis clique pour changer d'interface 
         
    #     swipe_left_to_right(y_percent=99)
    #     time.sleep(3)
        
    #     #  # clique sur vérifier mon abonnement : 
    #     print("clique sur vérifier mon abonnement...")
    #     click_percent(VERIFIER_ABONNEMENT_X, VERIFIER_ABONNEMENT_Y)        
    #     time.sleep(6)
        
    #     #clique sur tâche suivant 
    #     print("clique sur tache suivante...")
    #     click_percent(TACHE_SUIVANTE_X, TACHES_SUIVANTE_Y)        
    #     time.sleep(3)
    i = 0
    y = 0
    while(True) :
        scroll_up()
        time.sleep(1)
        if detecter_like():
            print("Publication déjà likée, passage à la suivante...")
            i += 1
            print(f"Nombre de publications déjà likées = {i}")
            if i == 30:
                click_percent(afree_quite_x, afree_quite_y)
                time.sleep(3)
                click_percent(afree_quite_all_x, afree_quite_all_y)
                i = 0
                time.sleep(2)
                click_percent(afree_apk_x, afree_apk_y)
                time.sleep(3)
                
            continue
        else:
            # clique sur like
            click_percent(afree_x, afree_y)       
            y += 1
            print(f"Nombre de like = {y}")
            time.sleep(1)
    
    
    

    print("Action terminée.")
def scroll_up(
    x_percent=50,
    start_y_percent=80,
    end_y_percent=30,
    duration=600
):
    # Récupérer la résolution du téléphone
    width, height = get_screen_size()

    # Convertir les pourcentages en pixels
    x = round(width * x_percent / 100)
    y1 = round(height * start_y_percent / 100)
    y2 = round(height * end_y_percent / 100)

    # Sécuriser les coordonnées
    x = max(0, min(x, width - 1))
    y1 = max(0, min(y1, height - 1))
    y2 = max(0, min(y2, height - 1))

    print(f"Scroll vers le haut : ({x}, {y1}) → ({x}, {y2})")

    # Exécuter le scroll avec ADB
    adb(
        "shell", "input", "swipe",
        str(x), str(y1),
        str(x), str(y2),
        str(duration)
    )

if __name__ == "__main__":
    clique_tache()
