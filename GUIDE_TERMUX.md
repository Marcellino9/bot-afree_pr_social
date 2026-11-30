# Lancer le bot Afree sur le téléphone (sans ordinateur)

## Ce qu'il faut

- Le téléphone Android (Android 11 ou plus récent).
- Une connexion Wi-Fi **seulement au moment du lancement** (Internet pas nécessaire).
- 10 minutes pour l'installation, une seule fois.

---

## Installation (une seule fois)

1. **Installer les applis** depuis **F-Droid** (https://f-droid.org) :
   - **Termux**
   - **Termux:Widget** (pour avoir un bouton sur l'écran d'accueil)

   ⚠️ Ne pas prendre Termux sur le Play Store : cette version ne fonctionne plus.

2. **Activer les options pour les développeurs** :
   Paramètres > À propos du téléphone > appuyer **7 fois** sur « Numéro de build ».

3. **Copier le dossier du bot** dans le dossier **Téléchargements** du téléphone
   (par câble, Drive, WhatsApp… ce qui est le plus simple).

4. **Ouvrir Termux** et taper ces deux lignes (Entrée après chacune) :

   ```
   termux-setup-storage
   ```
   → appuyer sur **Autoriser**.

   ```
   bash ~/storage/downloads/"Bot pr social"/installer.sh
   ```
   (remplacer `Bot pr social` par le nom du dossier copié)

5. **Suivre les questions à l'écran.** À la fin, il demande d'associer le téléphone :
   - Connecter le Wi-Fi.
   - Paramètres > Options pour les développeurs > **Débogage sans fil** : activer.
   - Mettre **Termux et les Paramètres en écran partagé**.
   - Appuyer sur **« Associer l'appareil avec un code d'association »**.
   - Taper dans Termux le **port** (les chiffres après `:`) puis le **code à 6 chiffres**.

6. **Ajouter le bouton** : appui long sur l'écran d'accueil > Widgets >
   **Termux:Widget** > le poser. Le bouton **« Bot Afree »** apparaît dedans.

---

## Utilisation (chaque fois)

1. Appuyer sur le bouton **« Bot Afree »**
   (ou dans Termux : `bash ~/bot-afree/lancer.sh`).
2. **Juste après un redémarrage du téléphone**, il demande un port :
   - Wi-Fi allumé, **Débogage sans fil** activé.
   - Taper le port affiché sous « Adresse IP et port » (chiffres après `:`).
   - Ensuite, le Wi-Fi peut être coupé.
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
- Paramètres > Batterie > **Termux** : choisir « **Non restreint** »,
  sinon Android peut arrêter le bot.
- Si le bouton « Bot Afree » ne fait rien : Paramètres > Applis > **Termux** >
  autoriser « **Superposition sur d'autres applis** ».

## En cas de problème

| Message | Solution |
|---|---|
| `Connexion impossible` | Vérifier que le Débogage sans fil est activé et le port bien recopié. |
| Toujours `Connexion impossible` | Refaire l'association : `bash ~/bot-afree/installer.sh` |
| Le bot like au mauvais endroit | Le cœur n'est pas au même endroit sur ce téléphone : demander au développeur de régler `"like"` dans `config.py`. |
