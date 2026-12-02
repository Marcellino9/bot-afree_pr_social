/**
 * Bot Afree pour AutoX.js — sans root, sans ordinateur, sans Wi-Fi.
 *
 * Même logique que main.py : scroll, détection du cœur orange, like.
 * Clics via le service d'accessibilité, captures via la capture d'écran
 * Android. Fonctionne en données mobiles, quelle que soit la barre de
 * navigation (3 boutons ou gestes).
 */

// ================= Réglages =================
var SERVEUR_LICENCE = "https://bot-afree-one.vercel.app"; // serveur d'abonnements
var NOM_APPLI = "Afree";          // nom affiché sous l'icône d'Afree
var PACKAGE_AFREE = null;         // ex. "com.exemple.afree" ; null = trouvé via le nom
var LIKE_X = 92.7, LIKE_Y = 48.7; // position du cœur, en % de l'écran
var RAYON = 2.5;                  // demi-taille de la zone analysée, en %
var SEUIL = 20;                   // % de pixels orange => publication déjà likée
var MAX_DEJA_LIKEES = 10;         // relance d'Afree après N déjà likées d'affilée (0 = jamais)
var PAS = 2;                      // analyse 1 pixel sur PAS (plus rapide)
// ============================================

/** Couleur RGB -> HSV sur 0-255 (même échelle que Pillow dans main.py). */
function rgbVersHsv(r, g, b) {
    var max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
    var h = 0;
    if (d !== 0) {
        if (max === r) h = (g - b) / d;
        else if (max === g) h = (b - r) / d + 2;
        else h = (r - g) / d + 4;
        h /= 6;
        if (h < 0) h += 1;
    }
    // Pillow tronque à l'entier inférieur
    return [Math.floor(h * 255), max === 0 ? 0 : Math.floor(d / max * 255), max];
}

/** % de pixels orange autour du cœur. */
function pourcentageOrange(img) {
    var l = img.getWidth(), h = img.getHeight();
    var cx = Math.round(l * LIKE_X / 100), cy = Math.round(h * LIKE_Y / 100);
    var rx = Math.round(l * RAYON / 100), ry = Math.round(h * RAYON / 100);
    var orange = 0, total = 0;

    for (var y = Math.max(0, cy - ry); y < Math.min(h, cy + ry); y += PAS) {
        for (var x = Math.max(0, cx - rx); x < Math.min(l, cx + rx); x += PAS) {
            var c = images.pixel(img, x, y);
            var hsv = rgbVersHsv(colors.red(c), colors.green(c), colors.blue(c));
            total++;
            if (hsv[0] >= 5 && hsv[0] <= 45 && hsv[1] >= 100 && hsv[2] >= 80) {
                orange++;
            }
        }
    }
    return total ? orange / total * 100 : 0;
}

// ---------------- Abonnement ----------------
var stockage = storages.create("bot_afree");
var HEURE = 3600 * 1000;

function estArret(e) {
    return /interrupt/i.test(String(e));
}

/** Demande au serveur si le token est valide. Lève une erreur si injoignable. */
function interrogerServeur(token) {
    var r = http.postJson(SERVEUR_LICENCE.replace(/\/$/, "") + "/api/verifier",
                          {token: token});
    if (r.statusCode !== 200) throw new Error("HTTP " + r.statusCode);
    return r.body.json();
}

/** Vérifie l'abonnement au lancement ; demande le token si besoin. */
function verifierAbonnement() {
    if (SERVEUR_LICENCE.indexOf("TON-PROJET") >= 0) {
        toast("Renseigne SERVEUR_LICENCE en haut du script");
        exit();
    }
    for (var essai = 0; essai < 3; essai++) {
        var token = stockage.get("token");
        if (!token) {
            token = dialogs.rawInput("Colle ton token d'abonnement", "");
            token = token ? String(token).trim() : "";
            if (!token) continue;
        }
        var rep;
        try {
            rep = interrogerServeur(token);
        } catch (e) {
            if (estArret(e)) throw e;
            toast("Serveur d'abonnement injoignable : vérifie Internet");
            exit();
        }
        if (rep.valide) {
            stockage.put("token", token);
            toast("Abonnement valide jusqu'au " + rep.expire_le);
            return token;
        }
        stockage.remove("token");
        toast(rep.raison || "Token refusé");
        sleep(2000);
    }
    toast("Aucun abonnement valide. Contacte l'administrateur.");
    exit();
}

/** Revérifie toutes les heures ; serveur injoignable = on continue. */
function abonnementEncoreValide(etat) {
    if (Date.now() < etat.prochaineVerif) return true;
    try {
        var rep = interrogerServeur(etat.token);
    } catch (e) {
        if (estArret(e)) throw e;
        log("Vérification d'abonnement impossible, nouvel essai dans 5 min");
        etat.prochaineVerif = Date.now() + 5 * 60 * 1000;
        return true;
    }
    if (rep.valide) {
        etat.prochaineVerif = Date.now() + HEURE;
        return true;
    }
    stockage.remove("token");
    toast(rep.raison || "Abonnement invalide");
    return false;
}
// --------------------------------------------

function ouvrirAfree(pkg) {
    app.launchPackage(pkg);
    sleep(5000);
}

/** Sans root, impossible de forcer l'arrêt : on sort d'Afree puis on la rouvre. */
function relancerAfree(pkg) {
    log("Relance d'Afree...");
    for (var i = 0; i < 3; i++) {
        back();
        sleep(500);
    }
    home();
    sleep(2000);
    ouvrirAfree(pkg);
}

function main() {
    // 0. Abonnement
    var abonnement = {token: verifierAbonnement(), prochaineVerif: Date.now() + HEURE};

    // 1. Autorisations (demandées une seule fois)
    toast("Active l'accessibilité pour AutoX.js si demandé");
    auto.waitFor();

    var pkg = PACKAGE_AFREE || app.getPackageName(NOM_APPLI);
    if (!pkg) {
        toast("Appli « " + NOM_APPLI + " » introuvable : vérifie NOM_APPLI");
        exit();
    }
    if (!requestScreenCapture()) {
        toast("Capture d'écran refusée : le bot ne peut pas voir le cœur");
        exit();
    }

    // 2. Ouverture d'Afree
    toast("Bot Afree démarré");
    ouvrirAfree(pkg);
    var img = captureScreen();
    var largeur = img.getWidth(), hauteur = img.getHeight();
    var likeX = Math.round(largeur * LIKE_X / 100);
    var likeY = Math.round(hauteur * LIKE_Y / 100);
    var scrollX = Math.round(largeur * 0.5);
    log("Écran " + largeur + "x" + hauteur + ", appli " + pkg);

    // 3. Boucle principale
    var likes = 0, dejaLikees = 0;
    while (true) {
        if (!abonnementEncoreValide(abonnement)) {
            log("Bot arrêté. Total de likes : " + likes);
            exit();
        }
        try {
            if (currentPackage() !== pkg) {
                log("Afree n'est plus à l'écran : réouverture");
                ouvrirAfree(pkg);
            }

            swipe(scrollX, Math.round(hauteur * 0.8),
                  scrollX, Math.round(hauteur * 0.3), 600);
            sleep(1000);

            var pourcentage = pourcentageOrange(captureScreen());
            log("Pourcentage orange : " + pourcentage.toFixed(2) + "%");

            if (pourcentage >= SEUIL) {
                dejaLikees++;
                log("Déjà likée (" + dejaLikees + " d'affilée)");
                if (MAX_DEJA_LIKEES > 0 && dejaLikees >= MAX_DEJA_LIKEES) {
                    relancerAfree(pkg);
                    dejaLikees = 0;
                }
            } else {
                click(likeX, likeY);
                likes++;
                dejaLikees = 0;
                log("Like n°" + likes);
                sleep(1000);
            }
        } catch (e) {
            // Arrêt du script demandé : on laisse passer
            if (estArret(e)) throw e;
            log("Erreur : " + e + " → nouvel essai dans 5 s");
            sleep(5000);
        }
    }
}

main();
