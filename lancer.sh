#!/data/data/com.termux/files/usr/bin/bash
# Lance le bot Afree depuis Termux : connexion ADB, ouverture d'Afree, bot.
# Usage : bash lancer.sh   (ou le bouton « Bot Afree » de Termux:Widget)

cd "$(dirname "$(readlink -f "$0")")" || exit 1
ADRESSE="localhost:5555"

# Mise à jour automatique si le bot a été installé avec « git clone ».
# Pas de « git pull » : chaque distribution recrée l'historique de dona-kely
# (push -f), le pull échouerait toujours. On prend la version publiée telle
# quelle (le token est hors du dossier, dans ~/.bot_afree_token).
if [ -d .git ]; then
    if git fetch -q origin main 2>/dev/null \
            && git reset -q --hard FETCH_HEAD 2>/dev/null; then
        echo "Bot à jour."
    else
        echo "⚠️ Mise à jour impossible (pas d'Internet ?) :"
        echo "   la version actuelle est utilisée."
    fi
fi

connecte() {
    adb connect "$1" 2>&1 | grep -q "connected to" \
        && adb -s "$1" get-state 2>/dev/null | grep -q "^device$"
}

adb start-server >/dev/null 2>&1

if ! connecte "$ADRESSE"; then
    echo "Première connexion depuis le démarrage du téléphone."
    echo "1. Wi-Fi allumé."
    echo "2. Paramètres > Options pour les développeurs > Débogage sans fil : ACTIVER."
    echo "3. Regarde « Adresse IP et port » : 192.168.x.x:PORT"
    read -r -p "PORT (chiffres après les « : ») : " PORT

    if ! connecte "localhost:$PORT"; then
        echo "❌ Connexion impossible. Vérifie le port, ou refais l'installation"
        echo "   (bash ~/bot-afree/installer.sh) si le téléphone n'est pas associé."
        read -r -p "Entrée pour fermer..." _
        exit 1
    fi

    # Port fixe ; il se ferme si le Wi-Fi est coupé (le bot le rouvre alors)
    adb -s "localhost:$PORT" tcpip 5555 >/dev/null
    for _ in 1 2 3 4 5; do
        sleep 2
        connecte "$ADRESSE" && break
    done
    if ! connecte "$ADRESSE"; then
        echo "❌ Connexion sur $ADRESSE impossible. Réessaie."
        read -r -p "Entrée pour fermer..." _
        exit 1
    fi
    echo "✅ Connecté. Garde le Wi-Fi connecté (Internet pas nécessaire)."
fi

termux-wake-lock 2>/dev/null
echo "Pour arrêter le bot : reviens dans Termux et fais Ctrl+C"
echo "(ou ferme la notification Termux)."
python main.py termux
termux-wake-unlock 2>/dev/null
