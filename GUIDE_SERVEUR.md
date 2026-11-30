# Serveur d'abonnements — mise en ligne sur Vercel

Le serveur (`serveur/`) fournit :
- l'**interface admin** : liste des abonnés, échéances, renouvellement,
  suspension, nouveau token, suppression ;
- l'**API** que le bot appelle pour vérifier le token.

Le paiement se fait à la main : l'admin encaisse, puis crée ou renouvelle l'abonné.

---

## Mise en ligne (une seule fois)

1. **Mettre le projet sur GitHub** (dépôt privé conseillé).

2. **Vercel** (https://vercel.com) > **Add New… > Project** > importer le dépôt.
   - **Root Directory** : `serveur`
   - Framework : laisser la détection automatique (Flask / Python).

3. **Base de données** — Vercel n'enregistre pas de fichiers, il faut une base :
   projet Vercel > **Storage** > **Create Database** > **Neon (Postgres)** >
   offre gratuite > **Connect** au projet.
   Vercel ajoute tout seul la variable `DATABASE_URL`.

4. **Variables** : projet > **Settings > Environment Variables** :

   | Nom | Valeur |
   |---|---|
   | `ADMIN_PASSWORD` | le mot de passe admin (long, unique) |
   | `SECRET_KEY` | une longue suite aléatoire, par ex. le résultat de `python -c "import secrets; print(secrets.token_hex(32))"` |

5. **Deployments** > **Redeploy**.

6. Ouvrir `https://<projet>.vercel.app` et se connecter avec `ADMIN_PASSWORD`.

7. Mettre cette adresse dans le bot :
   - `SERVEUR_LICENCE` dans `config.py` (version Termux / PC) ;
   - `SERVEUR_LICENCE` en haut de `autoxjs/bot_afree.js` (version AutoX.js).

---

## Utilisation au quotidien

- **Nouvel abonné** : nom, contact, durée en jours > **Créer**.
  Le token s'affiche **une seule fois** : le copier et l'envoyer à l'abonné.
- **Renouveler** : choisir le nombre de jours > **Renouveler**.
  Les jours s'ajoutent à l'échéance (ou à aujourd'hui si elle est déjà passée).
- **Suspendre** : bloque le bot de l'abonné tout de suite (au plus 1 h).
- **Nouveau token** : si l'abonné a perdu son token ou l'a partagé ;
  l'ancien ne marche plus.

Le bot vérifie le token au démarrage puis toutes les heures.

---

## Tester en local (facultatif)

```
pip install -r serveur/requirements.txt
set ADMIN_PASSWORD=test        (Windows)   |   export ADMIN_PASSWORD=test  (Linux/Termux)
python serveur/app.py
```
Puis ouvrir http://127.0.0.1:5000 — sans `DATABASE_URL`, une base SQLite
`serveur/abonnes.db` est utilisée.
