"""Robot Mini Camion : publie les réels et les stories sur Instagram. Aucune dépendance."""
import io, json, os, random, re, subprocess, sys, time, urllib.parse, urllib.request, zipfile
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

CLE = os.environ.get("IG_TOKEN", "").strip()
# Les clés qui commencent par IG passent par Instagram, les autres par Facebook.
IG = os.environ.get("IG_BASE") or ("https://graph.instagram.com/v23.0" if CLE.startswith("IG") else "https://graph.facebook.com/v23.0")
DRIVE = os.environ.get("DRIVE_BASE", "https://drive.usercontent.google.com/download")
RAW = os.environ.get("RAW_BASE", "https://raw.githubusercontent.com")
COMPTE, COMPTE_ID = "minicamionrcfrance", "17841448707720271"
DEBUT, FIN = date(2027, 1, 1), date(2027, 1, 30)
HEURES = ["08:30", "10:00", "12:00", "13:30", "15:30", "17:00", "18:30", "20:00", "21:30", "23:00"]
HEURE_STORY = "19:00"  # la story du jour
ETAT = Path("deja_poste.json")
ATTENTE = float(os.environ.get("ATTENTE", "10"))
PAUSE = float(os.environ.get("PAUSE", "1800"))  # 30 min minimum entre deux réels
MAX_PAR_PASSAGE, MAX_ESSAIS = 3, 3


class Echec(Exception):
    pass


ACCROCHES = [
    "Et toi, tu lui écrirais quoi ? 💌🚚", "Un petit mot livré en camion, ça change tout 🥹",
    "La livraison la plus mignonne de la journée 🚚❤️", "Plus mignon qu'un SMS, non ? 😏",
    "Il ne livre pas des colis, il livre des mots doux 💌", "Quand le message arrive en roulant 😂❤️",
    "Attention, livraison d'amour en approche 🚨🚚", "Trop timide pour le dire ? Envoie le camion 🙈",
    "Dispute ? Envoie le camion en premier 😭🚚", "Le livreur préféré de ton couple 🥰",
    "Un mot, un camion, un sourire 💕", "Avoue, tu fonds si tu reçois ça 🫠",
    "Le facteur de l'amour est en route 📬❤️", "Petit camion, grosse attention 🥹🚚",
    "C'est quoi le premier mot que tu mets dedans ? 👀", "Livraison express directement au canapé 🛋️🚚",
    "Le romantisme, mais télécommandé 😂", "Ton couple mérite sa propre livraison 💘",
    "Qui dit non à un camion comme ça ? 😍", "Un bisou contre le contenu du camion 😘🚚",
    "Le cadeau qui fait rire avant de faire fondre 😂🥹", "Colis fragile : contient de l'amour 💝",
    "Elle entend le moteur, elle sourit déjà 😏❤️", "Mission du jour : livrer un mot doux 🚚💌",
    "Et si tu répondais en camion toi aussi ? 😂", "Livré sans bouger du canapé 😎🚚",
    "Le genre de surprise qu'on garde en mémoire 💞", "Vroum vroum, c'est pour toi 🚚💖",
    "On parie que ça marche à chaque fois ? 😏", "Un camion vaut mille cœurs ❤️🚚",
]
APPELS = [
    "Tague la personne qui mérite sa livraison.", "Envoie cette vidéo à ton crush.",
    "Partage-la à ta moitié, sans rien dire.", "Tague celui ou celle qui doit t'en livrer un.",
    "Envoie-la à la personne à qui tu penses.", "Mets ton petit mot en commentaire.",
    "Tague ton couple préféré.", "Envoie-la à ton copain, il comprendra.",
    "Partage-la à ta copine, regarde sa réaction.", "Dis-nous en commentaire qui le recevrait.",
]
OFFRES = ["Le mini camion est dans ma bio 👆 Livraison offerte en France 🇫🇷",
          "Le mini camion est dans ma bio 👆 Offre spéciale Saint-Valentin 💘",
          "Ton mini camion t'attend dans ma bio 👆🚚"]
TAGS = ["#minicamion #cadeaucouple #saintvalentin", "#minicamion #couple #ideecadeau",
        "#minicamionrc #amour #saintvalentin"]


def http(url, data=None):
    corps = urllib.parse.urlencode(data).encode() if data else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, corps), timeout=90) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise Echec(f"Erreur {e.code} : {e.read().decode(errors='replace')[:500]}")
    except OSError as e:
        raise Echec(f"Connexion impossible : {e}")


def ig(chemin, post=False, **p):
    p["access_token"] = CLE
    url = f"{IG}/{chemin}"
    return json.loads(http(url, p) if post else http(f"{url}?{urllib.parse.urlencode(p)}"))


def choix(jour, creneau):
    """Vidéo et légende d'un créneau : toujours les mêmes, donc pas de doublon si on relance."""
    videos = Path("videos.txt").read_text().split()
    n = (jour - date(2027, 1, 1)).days * 10 + creneau
    tour, rang = divmod(n, len(videos))
    if tour:
        random.Random(tour).shuffle(videos)
    legende = " ".join([ACCROCHES[n % 30], APPELS[(n + n // 30) % 10], OFFRES[n % 3]]) + "\n\n" + TAGS[n // 30 % 3]
    return videos[rang], legende


def git(*a):
    subprocess.run(["git", *a], check=True)


def sauver(message):
    git("add", "-A")
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode:
        git("commit", "-m", message)
        git("pull", "--rebase")
        git("push")


def paris():
    if os.environ.get("FAUX_MAINTENANT"):
        return datetime.fromisoformat(os.environ["FAUX_MAINTENANT"])
    return datetime.now(ZoneInfo("Europe/Paris"))


def ecrire(etat):
    ETAT.write_text(json.dumps(etat, indent=1))


def telecharger(video):
    fichier = Path("media") / f"{video}.mp4"
    if fichier.exists():
        return False
    contenu = http(f"{DRIVE}?id={video}&export=download&confirm=t")
    if contenu[4:8] != b"ftyp":
        raise Echec("Vidéo illisible : le dossier Drive est-il bien partagé par lien ?")
    fichier.parent.mkdir(exist_ok=True)
    fichier.write_bytes(contenu)
    return True


def preparer():
    """Copie toutes les vidéos d'avance, pour ne plus dépendre du Drive."""
    rates = []
    Path("media").mkdir(exist_ok=True)
    for lot in Path("lots.txt").read_text().split() if Path("lots.txt").exists() else []:
        try:
            adresse = lot if lot.startswith("http") else f"{DRIVE}?id={lot}&export=download&confirm=t"
            paquet = zipfile.ZipFile(io.BytesIO(http(adresse)))
            for nom in paquet.namelist():
                if re.fullmatch(r"(mix|ia)-\d{3}\.mp4|story-[a-z0-9-]+\.jpg", nom):
                    (Path("media") / nom).write_bytes(paquet.read(nom))
        except (Echec, zipfile.BadZipFile) as e:
            rates.append(f"Lot {lot} : {e}")
    for video in Path("videos.txt").read_text().split():
        try:
            telecharger(video)
        except Echec as e:
            rates.append(f"{video} : {e}")
    sauver("Vidéos préparées")
    if rates:
        sys.exit("\n".join(rates))
    print("Toutes les vidéos sont prêtes.")


def story(nom):
    """Publie une image du dossier media en story."""
    url = f"{RAW}/{os.environ['GITHUB_REPOSITORY']}/{os.environ.get('GITHUB_REF_NAME', 'main')}/media/{nom}.jpg"
    # Les décors sont créés par IA : on le déclare à Instagram.
    boite = ig(f"{COMPTE_ID}/media", post=True, media_type="STORIES", image_url=url, is_ai_generated="true")["id"]
    attendre(boite, f"la story {nom}")
    return ig(f"{COMPTE_ID}/media_publish", post=True, creation_id=boite)["id"]


def bon_compte():
    if ig(COMPTE_ID, fields="username")["username"] != COMPTE:
        sys.exit("Mauvais compte Instagram. Rien n'est publié.")


def stories():
    """Publie une seule fois chaque image de stories.txt, dans l'ordre (pour les stories à la une)."""
    etat = json.loads(ETAT.read_text())
    faites = etat.setdefault("stories", {})
    bon_compte()
    for nom in Path("stories.txt").read_text().split():
        if nom in faites:
            continue
        faites[nom] = story(nom)
        ecrire(etat)
        sauver(f"Story publiée : {nom}")
        print("Story publiée :", nom, flush=True)


def story_du_jour():
    """Une story par jour : media/story-jour-JJ.jpg. Un échec ne bloque jamais les réels."""
    jour, heure = paris().date(), paris().strftime("%H:%M")
    nom, cle = f"story-jour-{jour:%d}", f"{jour} story"
    etat = json.loads(ETAT.read_text())
    if not DEBUT <= jour <= FIN or heure < HEURE_STORY or cle in etat or not (Path("media") / f"{nom}.jpg").exists():
        return None
    bon_compte()
    erreur = None
    try:
        etat[cle] = {"image": nom, "id": story(nom)}
    except Echec as e:
        erreur = f"{cle} : {e}"
        essais = etat.setdefault("essais", {})
        essais[cle] = essais.get(cle, 0) + 1
        if essais[cle] >= MAX_ESSAIS:
            etat[cle] = {"echec": str(e)}
    ecrire(etat)
    sauver(erreur and f"Échec story : {cle}" or f"Story du jour publiée : {cle}")
    print(erreur or f"Story du jour publiée ({cle}).", flush=True)
    return erreur


def attendre(boite, nom):
    for _ in range(40):
        statut = ig(boite, fields="status_code,status")
        if statut["status_code"] == "FINISHED":
            return
        if statut["status_code"] in ("ERROR", "EXPIRED"):
            raise Echec(f"Instagram refuse {nom} : {statut.get('status')}")
        time.sleep(ATTENTE)
    raise Echec(f"Instagram met trop de temps à préparer {nom}.")


def publier(jour, creneau):
    video, legende = choix(jour, creneau)
    recents = ig(f"{COMPTE_ID}/media", fields="caption,permalink", limit=30)["data"]
    deja = next((m for m in recents if (m.get("caption") or "").strip() == legende), None)
    if deja:
        return {"video": video, "lien": deja.get("permalink")}
    if telecharger(video):
        sauver(f"Vidéo {video}")
    url = f"{RAW}/{os.environ['GITHUB_REPOSITORY']}/{os.environ.get('GITHUB_REF_NAME', 'main')}/media/{video}.mp4"
    # Les vidéos créées par IA (ia-...) portent l'étiquette IA demandée par Instagram.
    ia = {"is_ai_generated": "true"} if video.startswith("ia-") else {}
    boite = ig(f"{COMPTE_ID}/media", post=True, media_type="REELS", video_url=url, caption=legende, **ia)["id"]
    attendre(boite, f"la vidéo {video}")
    return {"video": video, "id": ig(f"{COMPTE_ID}/media_publish", post=True, creation_id=boite)["id"]}


def main():
    if os.environ.get("MODE") == "preparer":
        return preparer()
    if os.environ.get("MODE") == "stories":
        try:
            return stories()
        except Echec as e:
            sys.exit(str(e))
    if not json.loads(Path("reglages.json").read_text())["automatique"]:
        return print("Mode automatique éteint.")
    if not CLE:
        sys.exit("La clé IG_TOKEN manque dans les secrets GitHub.")
    erreurs, publies = [], 0
    try:
        rate = story_du_jour()
        if rate:
            erreurs.append(rate)
    except Echec as e:
        erreurs.append(f"Story du jour : {e}")
    while publies < MAX_PAR_PASSAGE:
        jour, heure = paris().date(), paris().strftime("%H:%M")
        if not DEBUT <= jour <= FIN:
            print("En dehors de la période prévue.")
            break
        etat = json.loads(ETAT.read_text())
        dus = [i for i, h in enumerate(HEURES) if h <= heure and f"{jour} {h}" not in etat]
        if not dus:
            print("Rien à poster maintenant.")
            break
        creneau = dus[0]
        cle = f"{jour} {HEURES[creneau]}"
        try:
            compte = ig(COMPTE_ID, fields="username")["username"]
            dernier = ig(f"{COMPTE_ID}/media", fields="timestamp", limit=1)["data"]
        except Echec as e:
            sys.exit(f"Connexion à Instagram impossible, rien n'est publié. {e}")
        if compte != COMPTE:
            sys.exit(f"Mauvais compte Instagram : {compte}. Rien n'est publié.")
        if dernier:
            ecart = time.time() - datetime.strptime(dernier[0]["timestamp"], "%Y-%m-%dT%H:%M:%S%z").timestamp()
            if ecart < PAUSE:
                print(f"Dernier réel il y a {ecart / 60:.0f} min, j'attends.", flush=True)
                time.sleep(PAUSE - ecart)
                if paris().date() != jour:
                    break
        try:
            etat[cle] = publier(jour, creneau)
        except Echec as e:
            # Après 3 essais ratés, on saute ce réel pour ne pas bloquer les suivants.
            essais = etat.setdefault("essais", {})
            essais[cle] = essais.get(cle, 0) + 1
            if essais[cle] >= MAX_ESSAIS:
                etat[cle] = {"echec": str(e)}
            ecrire(etat)
            sauver(f"Échec {essais[cle]}/{MAX_ESSAIS} : {cle}")
            erreurs.append(f"{cle} : {e}")
            if essais[cle] < MAX_ESSAIS:
                break
            continue
        ecrire(etat)
        sauver(f"Réel publié : {cle}")
        print(f"Réel publié ({cle}).")
        publies += 1
    if erreurs:
        sys.exit("\n".join(erreurs))


if __name__ == "__main__":
    main()
