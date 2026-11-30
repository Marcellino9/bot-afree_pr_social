# Bot Afree

Bot qui like automatiquement les publications sur Afree.
Un **token d'abonnement** est nécessaire : demande-le à l'administrateur.

## Installation sur le téléphone

Deux possibilités, choisis-en une :

| | AutoX.js (recommandé) | Termux |
|---|---|---|
| Wi-Fi nécessaire | Non (données mobiles OK) | Quelques secondes après chaque redémarrage du téléphone |
| Mise à jour | Retélécharger le fichier | Automatique |
| Guide | [GUIDE_AUTOXJS.md](GUIDE_AUTOXJS.md) | [GUIDE_TERMUX.md](GUIDE_TERMUX.md) |

### Termux en bref

```
pkg install -y git
git clone https://github.com/Marcellino9/bot-afree_pr_social ~/bot-afree
bash ~/bot-afree/installer.sh
```
Puis lancer avec le bouton **Bot Afree** ou `bash ~/bot-afree/lancer.sh`.

### AutoX.js en bref

Installer AutoX.js, puis télécharger
[autoxjs/bot_afree.js](https://raw.githubusercontent.com/Marcellino9/bot-afree_pr_social/main/autoxjs/bot_afree.js)
et l'ouvrir avec AutoX.js.

---

*Administration des abonnements : voir [GUIDE_SERVEUR.md](GUIDE_SERVEUR.md).*
