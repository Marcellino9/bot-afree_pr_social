# Lancer le bot Afree sur le téléphone (sans ordinateur)

## Ce qu'il faut

- Le téléphone Android (Android 11 ou plus récent).
- Une connexion Wi-Fi **pendant que le bot tourne** (Internet pas nécessaire dessus).
- 10 minutes pour l'installation, une seule fois.

---

## Installation (une seule fois)

1. **Installer les applis** depuis **F-Droid** (https://f-droid.org) :
   - **Termux**
   - **Termux:Widget** (pour avoir un bouton sur l'écran d'accueil)
   - **Termux:API** (pour être prévenu par une vibration si le bot est en pause)

   ⚠️ Ne pas prendre Termux sur le Play Store : cette version ne fonctionne plus.

2. **Activer les options pour les développeurs** :
   Paramètres > À propos du téléphone > appuyer **7 fois** sur « Numéro de build ».

3. *(rien à copier : le bot est téléchargé à l'étape suivante)*

4. **Ouvrir Termux** et copier-coller ces lignes (Entrée après chacune) :

   ```
   pkg install -y git
   git clone https://github.com/Antsatianafifa/dona-kely ~/bot-afree
   bash ~/bot-afree/installer.sh
   ```

   Le bot se **met à jour tout seul** à chaque lancement.

5. **Suivre les questions à l'écran.** À la fin, il demande d'associer le téléphone
   (pas besoin d'écran partagé) :
   - Connecter le Wi-Fi.
   - Paramètres > Applis > **Termux:API** : autoriser
     « **Superposition sur d'autres applis** ».
   - Paramètres > Options pour les développeurs > **Débogage sans fil** : activer.
   - Appuyer sur **« Associer l'appareil avec un code d'association »**.
     **Retenir le port** (chiffres après `:`) **et le code à 6 chiffres**.
   - Une petite boîte s'ouvre par-dessus : taper le **code**. Si elle ne
     s'ouvre pas : descendre les notifications et appuyer sur
     **« Saisir le code »** (notification « Bot Afree : association »).
     Le port n'est demandé que si le bot ne le trouve pas tout seul.
   - Un message « Téléphone associé » confirme. ⚠️ Ne pas fermer la
     fenêtre d'association avant d'avoir tapé le code.

6. **Ajouter le bouton** : appui long sur l'écran d'accueil > Widgets >
   **Termux:Widget** > le poser. Le bouton **« Bot Afree »** apparaît dedans.

7. **Rallumage automatique du Débogage sans fil** (recommandé) :
   quand le Wi-Fi se coupe, le téléphone éteint le Débogage sans fil et le
   bot se met en pause. L'appli **MacroDroid** peut le rallumer toute seule,
   et le bot repart sans qu'on touche au téléphone. Voir
   [Rallumage automatique avec MacroDroid](#rallumage-automatique-avec-macrodroid)
   plus bas.

---

## Utilisation (chaque fois)

1. Appuyer sur le bouton **« Bot Afree »**
   (ou dans Termux : `bash ~/bot-afree/lancer.sh`).
2. **Juste après un redémarrage du téléphone**, il demande un port :
   - Wi-Fi allumé, **Débogage sans fil** activé.
   - Taper le port affiché sous « Adresse IP et port » (chiffres après `:`).
   - Garder ensuite le Wi-Fi connecté (Internet pas nécessaire dessus).
3. **La première fois**, coller le **token d'abonnement** reçu de
   l'administrateur (appui long dans Termux > Coller), puis Entrée.
   Il est mémorisé pour les fois suivantes.
4. **Afree s'ouvre toute seule** et le bot commence à liker.

Internet est nécessaire pour vérifier l'abonnement (données mobiles OK).

**Pour arrêter** : ouvrir Termux et faire **Ctrl + C**
(ou dans la notification Termux : **Exit**).

---

## Conseils

- Laisser **l'écran allumé** pendant que le bot tourne.
- Garder le **Wi-Fi connecté** (Internet pas nécessaire dessus). S'il se
  coupe, le Débogage sans fil s'éteint. Avec **MacroDroid** (voir plus bas),
  il se rallume tout seul quand le Wi-Fi revient. Sans MacroDroid, ou si
  ça n'a pas marché, le téléphone **vibre** et affiche « Bot Afree en
  pause » : appuyer sur la notification, rallumer le **Débogage sans fil**,
  et le bot repart tout seul.
- Paramètres > Batterie > **Termux** : choisir « **Non restreint** »,
  sinon Android peut arrêter le bot.
- Si le bouton « Bot Afree » ne fait rien : Paramètres > Applis > **Termux** >
  autoriser « **Superposition sur d'autres applis** ».

## Rallumage automatique avec MacroDroid

À faire une seule fois. Après ça, une coupure Wi-Fi ne bloque plus le bot :
il reprend tout seul en moins d'une minute environ.

### 1. Installer MacroDroid

Depuis le **Play Store** : **MacroDroid** (gratuit).

### 2. Donner l'autorisation à MacroDroid

1. Lancer le bot avec le bouton **« Bot Afree »**.
2. Quand il travaille, l'arrêter dans Termux : **Ctrl + C**.
3. Copier-coller cette ligne dans Termux, puis Entrée :

   ```
   adb -s localhost:5555 shell pm grant com.arlosoft.macrodroid android.permission.WRITE_SECURE_SETTINGS
   ```

   **Si rien ne s'affiche**, c'est réussi.

### 3. Créer la règle dans MacroDroid

Ouvrir MacroDroid > **Ajouter une macro** (bouton **+**).

- **Déclencheurs** > **+** > **Changement d'état Wi-Fi** >
  **Connecté au réseau** > choisir son réseau Wi-Fi
  (ou « N'importe quel réseau »).
- **Actions** > **+** > **Attendre avant l'action suivante** > **5 secondes**.
- **Actions** > **+** > **Paramètre système** (*System Setting*) :
  - type : **Global**
  - nom : `adb_wifi_enabled`
  - valeur : `1`
- Nommer la macro (ex. « Rallumer débogage ») et **enregistrer**.

Astuce : la **loupe 🔍** permet de retrouver un déclencheur ou une action
par son nom.

### 4. Empêcher Android d'arrêter MacroDroid

Paramètres > Applications > **MacroDroid** > Batterie > **Non restreinte**.

### 5. Vérifier que ça marche

1. Éteindre le **Débogage sans fil** à la main.
2. Couper le **Wi-Fi**, attendre 5 secondes, le rallumer.
3. Attendre une dizaine de secondes : le **Débogage sans fil** doit s'être
   rallumé tout seul.

### Réglage conseillé en plus

Paramètres > Options pour les développeurs > activer **« Désactiver le
délai d'expiration des autorisations ADB »**. Sinon, au bout de 7 jours
sans connexion, le téléphone oublie l'association et il faut refaire
l'installation.

---

## En cas de problème

| Message | Solution |
|---|---|
| `Connexion impossible` | Vérifier que le Débogage sans fil est activé et le port bien recopié. |
| Toujours `Connexion impossible` | Refaire l'association : `bash ~/bot-afree/installer.sh` |
| Le Débogage sans fil ne se rallume pas tout seul | Vérifier dans MacroDroid que la macro est activée, refaire l'étape 2 (autorisation) et l'étape 4 (batterie). |
| Le bot like au mauvais endroit | Le cœur n'est pas au même endroit sur ce téléphone : demander au développeur de régler `"like"` dans `config.py`. |
