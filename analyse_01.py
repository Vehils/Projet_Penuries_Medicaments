# on va installer  matplotlib dans le terminal de PyCharm : pip install matplotlib


# etape  premières analyses = quels médicaments risquent la pénurie ?
# une analyse pour un pipeline d'agrégation dans Atlas + un graphique dans le dossier figures
# on prend que le périmètre (perimetre = true) donc pas d'homéopathie ni de phyto
# "avec signalement" = au moins un signalement ANSM entre 2022 et 2025 (les années reliées aux CIS)

import os
import matplotlib.pyplot as plt   # pour faire les graphiques (pip install matplotlib)
from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
med = db["medicaments"]

os.makedirs("figures", exist_ok=True)  # on crée le dossier des graphiques si il existe pas
BLEU = "#0b1f4b"  # couleur de base
ROSE = "#e0115f"  # couleur pour faire ressortir

# morceau de pipeline qu'on réutilise partout
# a_signalement = true si signalements_par_annee pas vide
# $objectToArray change {"2022": 1} en liste [{k: "2022", v: 1}] et $size compte
A_SIGNALEMENT = {"$gt": [{"$size": {"$objectToArray": "$signalements_par_annee"}}, 0]}


# on enregistre le graphique en cours dans figures puis on le ferme
def enregistrer(nom):
    plt.tight_layout()
    plt.savefig(os.path.join("figures", nom + ".png"), dpi=150)
    plt.close()
    print("  -> figures/" + nom + ".png")


# ---- 1: signalements par année -----
# on compte les lignes des fichiers ANSM par année (toutes, meme 2019-2021 qui ont pas de CIS)
print("\n--- 1. signalements ANSM par année ---")
par_annee = list(db["signalements_ansm"].aggregate([
    {"$group": {"_id": "$annee_fichier", "n": {"$sum": 1}}},
    {"$sort": {"_id": 1}},
]))
for d in par_annee:
    print(d["_id"], ":", d["n"])

plt.figure(figsize=(8, 4.5))
plt.bar([str(d["_id"]) for d in par_annee], [d["n"] for d in par_annee], color=BLEU)
plt.title("Signalements de ruptures et risques de rupture à l'ANSM, par année")
plt.ylabel("nombre de signalements")
enregistrer("1_signalements_par_annee")


# ---- 2: les labos les plus touchés -----
# pour chaque labo : nb de médicaments, nb avec signalement, et le taux en %
# on garde les labos avec au moins 20 médicaments sinon 1 médicament sur 1 = 100 % et ça veut rien dire
print("\n--- 2. laboratoires (au moins 20 médicaments) ---")
labos = list(med.aggregate([
    {"$match": {"perimetre": True}},
    {"$group": {
        "_id": "$titulaire",
        "total": {"$sum": 1},
        # $cond = si ... alors 1 sinon 0, puis $sum additionne donc ça compte les médicaments avec signalement
        "avec_signalement": {"$sum": {"$cond": [A_SIGNALEMENT, 1, 0]}},
    }},
    {"$match": {"total": {"$gte": 20}}},  # $gte = plus grand ou égal
    {"$addFields": {"taux": {"$round": [{"$multiply": [{"$divide": ["$avec_signalement", "$total"]}, 100]}, 1]}}},
    {"$sort": {"avec_signalement": -1}},
    {"$limit": 15},
]))
for d in labos:
    print(d["_id"][:40], ":", d["avec_signalement"], "/", d["total"], f"({d['taux']} %)")

plt.figure(figsize=(9, 6))
noms = [d["_id"][:35] for d in labos][::-1]  # [::-1] on inverse pour avoir le plus touché en haut
plt.barh(noms, [d["avec_signalement"] for d in labos][::-1], color=BLEU)
plt.title("Les 15 laboratoires avec le plus de médicaments signalés (2022-2025)")
plt.xlabel("nombre de médicaments avec au moins un signalement")
enregistrer("2_laboratoires")


# ---- 3: classes thérapeutiques ATC ---
# le code ATC on l'a que pour les médicaments essentiels (MITM) donc ici on regarde que eux
# 1re lettre du code = la grande famille (C cardio, J anti-infectieux, N système nerveux...)
FAMILLES = {
    "A": "Digestif et métabolisme", "B": "Sang", "C": "Cardio-vasculaire", "D": "Dermatologie",
    "G": "Génito-urinaire, hormones sexuelles", "H": "Hormones (hors sexuelles)", "J": "Anti-infectieux",
    "L": "Anticancéreux, immunomodulateurs", "M": "Muscles et squelette", "N": "Système nerveux",
    "P": "Antiparasitaires", "R": "Respiratoire", "S": "Organes des sens", "V": "Divers",
}
print("\n--- 3. classes ATC (médicaments essentiels) ---")
atc = list(med.aggregate([
    {"$match": {"perimetre": True, "code_atc": {"$ne": None}}},
    {"$group": {
        # $substrCP : on coupe le texte, ici 1 caractère depuis le début = la famille
        "_id": {"$substrCP": ["$code_atc", 0, 1]},
        "total": {"$sum": 1},
        "avec_signalement": {"$sum": {"$cond": [A_SIGNALEMENT, 1, 0]}},
    }},
    {"$addFields": {"taux": {"$round": [{"$multiply": [{"$divide": ["$avec_signalement", "$total"]}, 100]}, 1]}}},
    {"$sort": {"taux": -1}},
]))
for d in atc:
    print(d["_id"], FAMILLES.get(d["_id"], "?"), ":", d["avec_signalement"], "/", d["total"], f"({d['taux']} %)")

plt.figure(figsize=(9, 6))
noms = [d["_id"] + " - " + FAMILLES.get(d["_id"], "?") for d in atc][::-1]
plt.barh(noms, [d["taux"] for d in atc][::-1], color=BLEU)
plt.title("Part des médicaments essentiels signalés (2022-2025), par famille ATC")
plt.xlabel("% des médicaments de la famille avec au moins un signalement")
enregistrer("3_classes_atc")


# -- 4: MITM ou pas --
print("\n--- 4. MITM ou pas ---")
mitm = list(med.aggregate([
    {"$match": {"perimetre": True}},
    {"$group": {
        "_id": "$mitm",
        "total": {"$sum": 1},
        "avec_signalement": {"$sum": {"$cond": [A_SIGNALEMENT, 1, 0]}},
    }},
    {"$addFields": {"taux": {"$round": [{"$multiply": [{"$divide": ["$avec_signalement", "$total"]}, 100]}, 1]}}},
    {"$sort": {"_id": -1}},  # true (MITM) en premier
]))
for d in mitm:
    print("MITM" if d["_id"] else "pas MITM", ":", d["avec_signalement"], "/", d["total"], f"({d['taux']} %)")

plt.figure(figsize=(6, 4.5))
plt.bar(["médicaments essentiels\n(MITM)" if d["_id"] else "autres médicaments" for d in mitm],
        [d["taux"] for d in mitm], color=[ROSE if d["_id"] else BLEU for d in mitm])
plt.title("Part des médicaments signalés (2022-2025)")
plt.ylabel("% avec au moins un signalement")
enregistrer("4_mitm")


# ----------- 5: ville / hôpital -----
# 5a- le circuit = où le médicament est distribué
print("\n--- 5a. circuit ---")
circuit = list(med.aggregate([
    {"$match": {"perimetre": True, "circuit": {"$ne": "inconnu"}}},
    {"$group": {
        "_id": "$circuit",
        "total": {"$sum": 1},
        "avec_signalement": {"$sum": {"$cond": [A_SIGNALEMENT, 1, 0]}},
    }},
    {"$addFields": {"taux": {"$round": [{"$multiply": [{"$divide": ["$avec_signalement", "$total"]}, 100]}, 1]}}},
    {"$sort": {"taux": -1}},
]))
for d in circuit:
    print(d["_id"], ":", d["avec_signalement"], "/", d["total"], f"({d['taux']} %)")

# 5b : la situation pendant la pénurie (pages ANSM) : on compte les catégories en ville et à l'hôpital
print("\n--- 5b. situation pendant la pénurie (médicaments qui ont l'info) ---")
situation = {}
for lieu in ["ville", "hopital"]:
    res = med.aggregate([
        {"$match": {"perimetre": True, f"situation.{lieu}": {"$ne": None}}},
        {"$group": {"_id": f"$situation.{lieu}", "n": {"$sum": 1}}},
    ])
    situation[lieu] = {d["_id"]: d["n"] for d in res}
    print(lieu, ":", situation[lieu])

# 2 graphiques côte à côte : subplots(1, 2) = 1 ligne 2 colonnes
fig, (g1, g2) = plt.subplots(1, 2, figsize=(11, 4.5))
NOMS_CIRCUIT = {"les_deux": "ville et hôpital", "ville": "ville seulement", "hopital": "hôpital seulement"}
g1.bar([NOMS_CIRCUIT.get(d["_id"], d["_id"]) for d in circuit], [d["taux"] for d in circuit], color=BLEU)
g1.set_title("Part des médicaments signalés, par circuit")
g1.set_ylabel("% avec au moins un signalement")

categories = ["rupture", "tension", "contingentement", "non_impacte"]
x = range(len(categories))
# barres décalées de 0.2 à gauche (ville) et à droite (hôpital) pour les mettre côte à côte
g2.bar([i - 0.2 for i in x], [situation["ville"].get(c, 0) for c in categories], width=0.4, color=BLEU, label="en ville")
g2.bar([i + 0.2 for i in x], [situation["hopital"].get(c, 0) for c in categories], width=0.4, color=ROSE, label="à l'hôpital")
g2.set_xticks(list(x), ["rupture", "tension", "contingentement", "non impacté"])
g2.set_title("Situation pendant la pénurie (pages ANSM)")
g2.set_ylabel("nombre de médicaments")
g2.legend()
enregistrer("5_ville_hopital")

client.close()
print("\nanalyses finies, les graphiques sont dans figures")