"""Serveur d'abonnements du bot Afree.

- API  : POST /api/verifier  {"token": "..."}  → le bot vérifie son abonnement.
- Admin: interface web protégée par mot de passe (liste, création,
         renouvellement, suspension, nouveau token, suppression).

Variables d'environnement :
    ADMIN_PASSWORD  mot de passe de l'interface admin (obligatoire)
    SECRET_KEY      clé secrète des sessions (obligatoire en production)
    DATABASE_URL    base Postgres (Vercel + Neon). Absente : SQLite local.
    BOT_DB          chemin de la base SQLite locale (défaut : abonnes.db)
"""

import hashlib
import hmac
import math
import os
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import (Flask, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)

DOSSIER = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("BOT_DB", os.path.join(DOSSIER, "abonnes.db"))
DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
SECRET_KEY = os.environ.get("SECRET_KEY")
JOURS_MAX = 3650
BIENTOT = 3  # jours restants à partir desquels on alerte

if os.environ.get("VERCEL") and not (SECRET_KEY and DATABASE_URL):
    # Sur Vercel, ni les fichiers ni une clé aléatoire ne survivent
    raise RuntimeError("Définir SECRET_KEY et DATABASE_URL dans Vercel.")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=SECRET_KEY or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",  # bloque les formulaires venant d'autres sites
)


# ---------------------------------------------------------------- Base
SCHEMA = """
CREATE TABLE IF NOT EXISTS abonnes (
    id                   {id_auto},
    nom                  TEXT NOT NULL,
    contact              TEXT NOT NULL DEFAULT '',
    token_hash           TEXT NOT NULL UNIQUE,
    token_fin            TEXT NOT NULL,      -- 4 derniers caractères
    cree_le              TEXT NOT NULL,
    expire_le            TEXT NOT NULL,
    suspendu             INTEGER NOT NULL DEFAULT 0,
    derniere_utilisation TEXT
);
"""


class Base:
    """Connexion Postgres (DATABASE_URL) ou SQLite, avec des requêtes en « ? »."""

    schema_pret = False  # table créée une fois par démarrage

    def __init__(self):
        self.pg = bool(DATABASE_URL)
        if self.pg:
            import psycopg
            from psycopg.rows import dict_row
            self.conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
            id_auto = "SERIAL PRIMARY KEY"
        else:
            self.conn = sqlite3.connect(DB_PATH)
            self.conn.row_factory = sqlite3.Row
            id_auto = "INTEGER PRIMARY KEY AUTOINCREMENT"
        if not Base.schema_pret:
            self.conn.execute(SCHEMA.format(id_auto=id_auto))
            self.conn.commit()
            Base.schema_pret = True

    def execute(self, sql, params=()):
        if self.pg:
            sql = sql.replace("?", "%s")
        return self.conn.execute(sql, params)

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()


def db():
    if "db" not in g:
        g.db = Base()
    return g.db


@app.teardown_appcontext
def fermer_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


# ---------------------------------------------------------------- Outils
def maintenant():
    return datetime.now(timezone.utc)


def lire_date(texte):
    return datetime.fromisoformat(texte) if texte else None


def hacher(token):
    return hashlib.sha256(token.encode()).hexdigest()


def nouveau_token():
    """Retourne (token en clair, hash, 4 derniers caractères)."""
    token = "AFR-" + secrets.token_urlsafe(18)
    return token, hacher(token), token[-4:]


def jours_restants(expire_le):
    return math.ceil((expire_le - maintenant()).total_seconds() / 86400)


def statut(abonne):
    """(code, libellé) : suspendu, expire, bientot, actif."""
    if abonne["suspendu"]:
        return "suspendu", "Suspendu"
    restants = jours_restants(lire_date(abonne["expire_le"]))
    if restants <= 0:
        return "expire", "Expiré"
    if restants <= BIENTOT:
        return "bientot", f"Expire dans {restants} j"
    return "actif", f"Actif ({restants} j)"


def lire_jours(defaut=30):
    try:
        jours = int(request.form.get("jours", defaut))
    except ValueError:
        return None
    return jours if 1 <= jours <= JOURS_MAX else None


def admin_requis(vue):
    @wraps(vue)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return vue(*args, **kwargs)
    return wrapper


@app.template_filter("date_fr")
def date_fr(texte):
    d = lire_date(texte)
    return d.strftime("%d/%m/%Y") if d else "—"


# ---------------------------------------------------------------- API bot
@app.post("/api/verifier")
def api_verifier():
    donnees = request.get_json(silent=True) or {}
    token = str(donnees.get("token", "")).strip()
    abonne = db().execute("SELECT * FROM abonnes WHERE token_hash = ?",
                          (hacher(token),)).fetchone() if token else None

    if abonne is None:
        return jsonify(valide=False, raison="Token inconnu")

    db().execute("UPDATE abonnes SET derniere_utilisation = ? WHERE id = ?",
                 (maintenant().isoformat(timespec="seconds"), abonne["id"]))
    db().commit()

    expire_le = lire_date(abonne["expire_le"])
    reponse = {"expire_le": expire_le.strftime("%d/%m/%Y"),
               "jours_restants": max(0, jours_restants(expire_le))}
    if abonne["suspendu"]:
        return jsonify(valide=False, raison="Abonnement suspendu", **reponse)
    if expire_le <= maintenant():
        return jsonify(valide=False, raison="Abonnement expiré", **reponse)
    return jsonify(valide=True, **reponse)


# ---------------------------------------------------------------- Admin
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        mdp = request.form.get("mot_de_passe", "")
        if ADMIN_PASSWORD and hmac.compare_digest(mdp.encode(),
                                                  ADMIN_PASSWORD.encode()):
            session.clear()
            session["admin"] = True
            return redirect(url_for("liste"))
        time.sleep(1)  # ralentit les essais au hasard
        flash("Mot de passe incorrect.", "erreur")
    return render_template("login.html",
                           sans_mdp=not ADMIN_PASSWORD)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@admin_requis
def liste():
    abonnes = db().execute(
        "SELECT * FROM abonnes ORDER BY expire_le").fetchall()
    lignes = [(a, *statut(a)) for a in abonnes]
    compte = {code: sum(1 for _, c, _ in lignes if c == code)
              for code in ("actif", "bientot", "expire", "suspendu")}
    return render_template("liste.html", lignes=lignes, compte=compte,
                           nouveau=session.pop("nouveau_token", None))


@app.post("/abonnes")
@admin_requis
def creer():
    nom = request.form.get("nom", "").strip()[:100]
    contact = request.form.get("contact", "").strip()[:100]
    jours = lire_jours()
    if not nom or jours is None:
        flash("Nom obligatoire et durée entre 1 et "
              f"{JOURS_MAX} jours.", "erreur")
        return redirect(url_for("liste"))

    token, token_hash, fin = nouveau_token()
    debut = maintenant()
    db().execute(
        "INSERT INTO abonnes (nom, contact, token_hash, token_fin, cree_le,"
        " expire_le) VALUES (?, ?, ?, ?, ?, ?)",
        (nom, contact, token_hash, fin, debut.isoformat(timespec="seconds"),
         (debut + timedelta(days=jours)).isoformat(timespec="seconds")))
    db().commit()
    session["nouveau_token"] = {"nom": nom, "token": token}
    return redirect(url_for("liste"))


def charger(abonne_id):
    abonne = db().execute("SELECT * FROM abonnes WHERE id = ?",
                          (abonne_id,)).fetchone()
    if abonne is None:
        flash("Abonné introuvable.", "erreur")
    return abonne


@app.post("/abonnes/<int:abonne_id>/renouveler")
@admin_requis
def renouveler(abonne_id):
    abonne, jours = charger(abonne_id), lire_jours()
    if abonne and jours is None:
        flash(f"Durée entre 1 et {JOURS_MAX} jours.", "erreur")
    elif abonne:
        # On prolonge depuis l'échéance si elle n'est pas passée, sinon depuis aujourd'hui
        base = max(lire_date(abonne["expire_le"]), maintenant())
        nouvelle = base + timedelta(days=jours)
        db().execute("UPDATE abonnes SET expire_le = ? WHERE id = ?",
                     (nouvelle.isoformat(timespec="seconds"), abonne_id))
        db().commit()
        flash(f"{abonne['nom']} renouvelé jusqu'au "
              f"{nouvelle.strftime('%d/%m/%Y')}.", "ok")
    return redirect(url_for("liste"))


@app.post("/abonnes/<int:abonne_id>/suspendre")
@admin_requis
def suspendre(abonne_id):
    abonne = charger(abonne_id)
    if abonne:
        db().execute("UPDATE abonnes SET suspendu = ? WHERE id = ?",
                     (0 if abonne["suspendu"] else 1, abonne_id))
        db().commit()
        flash(f"{abonne['nom']} "
              f"{'réactivé' if abonne['suspendu'] else 'suspendu'}.", "ok")
    return redirect(url_for("liste"))


@app.post("/abonnes/<int:abonne_id>/token")
@admin_requis
def regenerer(abonne_id):
    abonne = charger(abonne_id)
    if abonne:
        token, token_hash, fin = nouveau_token()
        db().execute("UPDATE abonnes SET token_hash = ?, token_fin = ?"
                     " WHERE id = ?", (token_hash, fin, abonne_id))
        db().commit()
        session["nouveau_token"] = {"nom": abonne["nom"], "token": token}
    return redirect(url_for("liste"))


@app.post("/abonnes/<int:abonne_id>/supprimer")
@admin_requis
def supprimer(abonne_id):
    abonne = charger(abonne_id)
    if abonne:
        db().execute("DELETE FROM abonnes WHERE id = ?", (abonne_id,))
        db().commit()
        flash(f"{abonne['nom']} supprimé.", "ok")
    return redirect(url_for("liste"))


if __name__ == "__main__":
    # Test en local uniquement : python app.py
    app.run(debug=False)
