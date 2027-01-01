"""Robot Mini Camion : publie les réels du Drive sur Instagram. Aucune dépendance."""
import json, os, random, subprocess, sys, time, urllib.parse, urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

CLE = os.environ.get("IG_TOKEN", "").strip()
# Les clés qui commencent par IG passent par Instagram, les autres par Facebook.
IG = os.environ.get("IG_BASE") or ("https://graph.instagram.com/v23.0" if CLE.startswith("IG") else "https://graph.facebook.com/v23.0")
DRIVE = os.environ.get("DRIVE_BASE", "https://drive.usercontent.google.com/download")
RAW = os.environ.get("RAW_BASE", "https://raw.githubusercontent.com")
COMPTE, COMPTE_ID = "minicamionrcfrance", "17841448707720271"
DEBUT, FIN = date(2027, 1, 2), date(2027, 1, 30)
HEURES = ["08:30", "10:00", "12:00", "13:30", "15:30", "17:00", "18:30", "20:00", "21:30", "23:00"]
ETAT = Path("deja_poste.json")
ATTENTE = float(os.environ.get("ATTENTE", "10"))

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
OFFRES = ["Offre Saint-Valentin : lien en bio 👆", "Livraison offerte en France, lien en bio 👆",
          "Ton mini camion t'attend : lien en bio 👆"]
TAGS = ["#minicamion #cadeaucouple #saintvalentin", "#minicamion #couple #ideecadeau",
        "#minicamionrc #amour #saintvalentin"]


def http(url, data=None):
    corps = urllib.parse.urlencode(data).encode() if data else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, corps), timeout=90) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"Erreur {e.code} : {e.read().decode(errors='replace')[:500]}")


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
    git("commit", "-m", message)
    git("push")


def main():
    test = os.environ.get("TEST") == "true"
    maintenant = datetime.now(ZoneInfo("Europe/Paris"))
    if os.environ.get("FAUX_MAINTENANT"):
        maintenant = datetime.fromisoformat(os.environ["FAUX_MAINTENANT"])
    jour, heure = maintenant.date(), maintenant.strftime("%H:%M")
    etat = json.loads(ETAT.read_text())
    if not test:
        if not json.loads(Path("reglages.json").read_text())["automatique"]:
            return print("Mode automatique éteint.")
        if not DEBUT <= jour <= FIN:
            return print("En dehors de la période prévue.")
        # Un seul réel par passage : si GitHub a du retard, on rattrape sans tout poster d'un coup.
        dus = [i for i, h in enumerate(HEURES) if h <= heure and f"{jour} {h}" not in etat]
        if not dus:
            return print("Rien à poster maintenant.")
        creneau = dus[0]
        cle = f"{jour} {HEURES[creneau]}"
    else:
        # Le test utilise la 2e vidéo du 1er janvier, qui n'a pas encore été postée.
        cle, creneau, jour = "test", 1, date(2027, 1, 1)
        if cle in etat:
            return print("Le test a déjà été publié.")

    if not CLE:
        sys.exit("La clé IG_TOKEN manque dans les secrets GitHub.")
    moi = ig(COMPTE_ID, fields="username")
    if moi["username"] != COMPTE:
        sys.exit(f"Mauvais compte Instagram : {moi['username']}. Rien n'est publié.")
    video, legende = choix(jour, creneau)

    recents = ig(f"{COMPTE_ID}/media", fields="caption,permalink", limit=30)["data"]
    deja = next((m for m in recents if (m.get("caption") or "").strip() == legende), None)
    if deja:
        etat[cle] = {"video": video, "lien": deja.get("permalink")}
        ETAT.write_text(json.dumps(etat, indent=1))
        sauver(f"Déjà en ligne : {cle}")
        return print("Ce réel est déjà en ligne, je ne le remets pas.")

    fichier = Path("media") / f"{video}.mp4"
    if not fichier.exists():
        contenu = http(f"{DRIVE}?id={video}&export=download&confirm=t")
        if contenu[4:8] != b"ftyp":
            sys.exit("Vidéo illisible : le dossier Drive est-il bien partagé par lien ?")
        fichier.parent.mkdir(exist_ok=True)
        fichier.write_bytes(contenu)
        sauver(f"Vidéo {video}")
    url = f"{RAW}/{os.environ['GITHUB_REPOSITORY']}/{os.environ.get('GITHUB_REF_NAME', 'main')}/media/{video}.mp4"

    boite = ig(f"{COMPTE_ID}/media", post=True, media_type="REELS", video_url=url, caption=legende)["id"]
    for _ in range(40):
        statut = ig(boite, fields="status_code,status")
        if statut["status_code"] == "FINISHED":
            break
        if statut["status_code"] in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram refuse la vidéo {video} : {statut.get('status')}")
        time.sleep(ATTENTE)
    else:
        sys.exit("Instagram met trop de temps à préparer la vidéo.")
    media = ig(f"{COMPTE_ID}/media_publish", post=True, creation_id=boite)["id"]
    etat[cle] = {"video": video, "id": media}
    ETAT.write_text(json.dumps(etat, indent=1))
    sauver(f"Réel publié : {cle}")
    print(f"Réel publié ({cle}).")


if __name__ == "__main__":
    main()
