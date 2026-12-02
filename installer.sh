#!/data/data/com.termux/files/usr/bin/bash
# Installation du bot Afree dans Termux (à lancer une seule fois).
# Usage : bash installer.sh

set -e
SOURCE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/bot-afree"

echo "=== 1/4 Installation des outils (quelques minutes) ==="
# upgrade : tout mettre à jour ensemble, sinon adb peut ne plus démarrer
# (« CANNOT LINK EXECUTABLE » : adb plus récent que la bibliothèque libc++)
pkg update -y
pkg upgrade -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold"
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
echo "1. Connecte-toi à un Wi-Fi (Internet pas nécessaire)."
echo "2. Paramètres > Options pour les développeurs > Débogage sans fil : ACTIVER."
echo "3. Mets cet écran et les Paramètres en ÉCRAN PARTAGÉ."
echo "4. Appuie sur « Associer l'appareil avec un code d'association »."
echo "   Il affiche une adresse 192.168.x.x:PORT et un code à 6 chiffres."
echo
read -r -p "PORT d'association (chiffres après les « : ») : " PORT
read -r -p "Code à 6 chiffres : " CODE
if ! adb pair "localhost:$PORT" "$CODE"; then
    echo "❌ Association ratée : vérifie le port et le code, puis relance :"
    echo "   bash ~/bot-afree/installer.sh"
    exit 1
fi

echo
echo "✅ Installation terminée."
echo "Pour lancer le bot : bouton « Bot Afree » ou « bash ~/bot-afree/lancer.sh »."
