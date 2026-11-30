# Bot Afree sur le téléphone — sans ordinateur, sans Wi-Fi

Fonctionne en **données mobiles**, sans root, sur Android 7 ou plus récent.

---

## Installation (une seule fois)

1. **Installer AutoX.js** : télécharger le fichier `.apk` depuis la page officielle
   https://github.com/kkevsekk1/AutoX/releases (prendre la dernière version,
   fichier se terminant par `.apk`), puis l'ouvrir et **Installer**
   (autoriser « sources inconnues » si le téléphone le demande).

2. **Copier le bot** : mettre le fichier `bot_afree.js` dans le dossier de scripts
   d'AutoX.js (le chemin est indiqué dans AutoX.js > Paramètres), ou l'ouvrir
   depuis le gestionnaire de fichiers avec **AutoX.js**.

3. **Android 13 et plus** — débloquer l'accessibilité :
   Paramètres > Applis > **AutoX.js** > menu **⋮** en haut à droite >
   **« Autoriser les paramètres restreints »**.

4. **Batterie** : Paramètres > Applis > **AutoX.js** > Batterie >
   **« Non restreint »** (sinon Android peut arrêter le bot).

5. *(Pratique)* Dans AutoX.js, sur le script : menu > **« Créer un raccourci »**
   pour avoir un bouton **Bot Afree** sur l'écran d'accueil.

---

## Lancer le bot

1. Appuyer sur le bouton **Bot Afree** (ou ouvrir AutoX.js et appuyer sur ▶
   à côté de `bot_afree`).
2. **La première fois**, une fenêtre demande le **token d'abonnement** :
   coller le token reçu de l'administrateur, puis **OK**.
   Il est mémorisé : plus besoin de le recoller tant que l'abonnement est valide.
3. **La première fois**, le téléphone ouvre l'Accessibilité :
   activer **AutoX.js**, puis revenir en arrière.
4. Une fenêtre demande l'autorisation de **capturer l'écran** :
   choisir **« Tout l'écran »** puis **« Démarrer »**.
5. **Afree s'ouvre toute seule** et le bot commence à liker.

Le bot a besoin d'**Internet** (données mobiles OK) pour vérifier l'abonnement.
Quand l'abonnement expire, le bot s'arrête : demander un renouvellement à
l'administrateur (le même token redevient valide).

## Arrêter le bot

- Dans la notification AutoX.js, ou dans AutoX.js > onglet des scripts en cours > **Stop**.
- Plus simple : AutoX.js > Paramètres > activer
  **« Arrêter les scripts avec le bouton Volume + »**, puis appuyer sur **Volume +**.

---

## Conseils

- Laisser **l'écran allumé** pendant que le bot tourne.
- L'interface d'AutoX.js peut être en anglais : les noms des menus peuvent
  légèrement différer.

## En cas de problème

| Problème | Solution |
|---|---|
| « Token inconnu » / « Abonnement expiré » / « suspendu » | Contacter l'administrateur. |
| « Serveur d'abonnement injoignable » | Vérifier la connexion Internet. |
| « Appli Afree introuvable » | Le nom sous l'icône n'est pas exactement « Afree » : corriger `NOM_APPLI` en haut du fichier. |
| Impossible d'activer l'accessibilité | Faire l'étape 3 de l'installation (paramètres restreints). |
| Le bot like au mauvais endroit | Le cœur n'est pas au même endroit sur ce téléphone : régler `LIKE_X` / `LIKE_Y` en haut du fichier (en % de l'écran). |
| Le bot s'arrête tout seul | Vérifier l'étape 4 (batterie « Non restreint »). |
