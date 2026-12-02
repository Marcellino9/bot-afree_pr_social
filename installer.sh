#!/data/data/com.termux/files/usr/bin/bash
# Installation du bot Afree dans Termux (à lancer une seule fois).
# Usage : bash installer.sh

set -e
SOURCE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/bot-afree"

echo "=== 1/4 Installation des outils (quelques minutes) ==="
pkg update -y
pkg install -y python python-pillow android-tools git termux-api

echo
echo "=== 2/4 Copie du bot dans $DEST ==="
if [ "$SOURCE" != "$DEST" ]; then
    mkdir -p "$DEST"
    cp "$SOURCE"/*.py "$SOURCE"/*.sh "$DEST"/
    chmod +x "$DEST"/*.sh
fi
# Dossier cloné avec git : on ne touche à rien (sinon les mises à jour échouent)

echo
echo "=== 3/4 Bouton sur l'écran d'accueil (appli Termux:Widget) ==="
mkdir -p "$HOME/.shortcuts"
cat > "$HOME/.shortcuts/Bot Afree" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
bash "$DEST/lancer.sh"
EOF
chmod +x "$HOME/.shortcuts/Bot Afree"
echo "OK : ajoute le widget « Termux:Widget » sur l'écran d'accueil."

echo
echo "=== 4/4 Association du téléphone avec lui-même ==="
# La fenêtre d'association des Paramètres se ferme si on passe sur Termux,
# et les Paramètres masquent les fenêtres flottantes : le code se tape donc
# dans une petite boîte (Termux:API) ouverte depuis une notification.
# Le port est trouvé tout seul (annonce mDNS d'ADB) quand c'est possible.
NOTIF=bot-afree-association
DRAPEAU="$HOME/.bot-afree-saisie"

# Boîte de saisie de chiffres ; affiche les chiffres tapés (rien si annulé)
dialogue() {
    timeout 300 termux-dialog text -n -t "$1" 2>/dev/null | python -c '
import json, sys
try:
    r = json.load(sys.stdin)
except ValueError:
    sys.exit()
if r.get("code") == -1:
    print("".join(c for c in r.get("text", "") if c.isdigit()))'
}

# Port de la fenêtre d'association ouverte (rien si introuvable)
port_association() {
    adb mdns services 2>/dev/null \
        | grep -o '_adb-tls-pairing\._tcp\.\?[[:space:]]\+[^[:space:]]*:[0-9]\+' \
        | grep -o '[0-9]\+$' | head -n 1
}

notifier() {
    termux-notification --id "$NOTIF" --title "Bot Afree : association" \
        --content "$1" --priority high --ongoing \
        --button1 "Saisir le code" --button1-action "touch '$DRAPEAU'" \
        2>/dev/null || true
}

# Attend l'appui sur « Saisir le code », ou l'ouverture d'une fenêtre
# d'association sur un autre port que $1. Échec après 10 minutes.
attendre_saisie() {
    for _ in $(seq 300); do
        [ -e "$DRAPEAU" ] && return 0
        p=$(port_association)
        [ -n "$p" ] && [ "$p" != "$1" ] && return 0
        sleep 2
    done
    return 1
}

echo "1. Connecte-toi à un Wi-Fi (Internet pas nécessaire)."
echo "2. Paramètres > Applis > Termux:API : autorise « Superposition sur"
echo "   d'autres applis » (pour la boîte où taper le code)."
echo "3. Paramètres > Options pour les développeurs > Débogage sans fil : ACTIVER."
echo "4. Appuie sur « Associer l'appareil avec un code d'association »."
echo "5. Une boîte s'ouvre pour taper le code à 6 chiffres. Sinon : descends"
echo "   les notifications et appuie sur « Saisir le code » (Bot Afree)."
echo
echo "En attente de la fenêtre d'association (10 minutes maximum)..."

adb kill-server >/dev/null 2>&1 || true
ADB_MDNS_OPENSCREEN=1 adb start-server >/dev/null 2>&1 || true
rm -f "$DRAPEAU"
notifier "Ouvre « Associer l'appareil avec un code », puis appuie sur « Saisir le code »."

ASSOCIE=0
DERNIER_PORT=""
for _ in 1 2 3; do
    attendre_saisie "$DERNIER_PORT" || break
    rm -f "$DRAPEAU"
    PORT=$(port_association)
    if [ -z "$PORT" ]; then
        PORT=$(dialogue "PORT d'association (chiffres après les « : »)")
    fi
    DERNIER_PORT="$PORT"
    CODE=$(dialogue "Code d'association à 6 chiffres")
    if [ -z "$PORT" ] || [ -z "$CODE" ]; then
        echo "Saisie annulée."
        notifier "Saisie annulée : appuie sur « Saisir le code » pour réessayer."
        continue
    fi
    echo "Association sur le port $PORT..."
    if adb pair "localhost:$PORT" "$CODE" 2>&1 | tee /dev/stderr \
            | grep -qi "successfully paired"; then
        ASSOCIE=1
        break
    fi
    echo "Association ratée."
    notifier "Association ratée : rouvre la fenêtre d'association, puis « Saisir le code »."
done

termux-notification-remove "$NOTIF" 2>/dev/null || true
rm -f "$DRAPEAU"

if [ "$ASSOCIE" != 1 ]; then
    # Dernier recours : saisie dans Termux (écran partagé nécessaire)
    echo
    echo "Saisie dans Termux (Termux et les Paramètres en écran partagé) :"
    read -r -p "PORT d'association (chiffres après les « : ») : " PORT
    read -r -p "Code à 6 chiffres : " CODE
    if ! adb pair "localhost:$PORT" "$CODE"; then
        echo "❌ Association ratée : vérifie le port et le code, puis relance :"
        echo "   bash ~/bot-afree/installer.sh"
        exit 1
    fi
fi
termux-toast "Téléphone associé" 2>/dev/null || true

echo
echo "✅ Installation terminée."
echo "Pour lancer le bot : bouton « Bot Afree » ou « bash ~/bot-afree/lancer.sh »."
