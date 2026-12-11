# chargement des épidémies dans atlas
# sentinelles (json, 2016 -> 2026, semaine par semaine) : grippe, diarrhée, varicelle, ira -> source principale pour le modèle
# odissé (parquet, fin 2019 / 2021 -> 2026) : bronchiolite et grippe aux urgences -> pour tableau et la page alerte de flask

# 1 collection "epidemies" (une ligne par semaine) + 1 collection "epidemies_annee" (résumé par année, pour le modèle)



import json, glob, datetime
import pandas as pd
from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

MALADIES_SENTINELLES = {3: "grippe", 6: "diarrhee", 7: "varicelle", 25: "ira"}   # numéro de l'indicateur sentinelles

# petite fonction : année + numéro de semaine -> date du lundi (semaines iso)
def date_lundi(annee, num):
    try:
        return datetime.datetime.fromisocalendar(annee, num, 1)
    except ValueError:
        return None

documents = []

# 1:sentinelles : fichiers inc-<indicateur>-<PAY ou RDD>-ds2.json
for fichier in sorted(glob.glob("donnees_brut/epidemies/sentinelles/*.json")):
    with open(fichier, encoding="utf-8") as f:
        contenu = json.load(f)
    niveau = "france" if "-PAY-" in fichier else "region"
    for d in contenu["data"]:
        annee, num = d["week"] // 100, d["week"] % 100
        documents.append({
            "source": "sentinelles",
            "maladie": MALADIES_SENTINELLES.get(d["indicator"], str(d["indicator"])),
            "niveau": niveau,
            "region": str(d["geo_insee"]).zfill(2) if niveau == "region" else None,
            "annee": annee,
            "semaine": d["week"],                   # ex 202647
            "date": date_lundi(annee, num),
            "age": "tous âges",
            "valeur_principale": d.get("inc100"),       # cas pour 100 000 habitants
            "valeurs": {k: d.get(k) for k in ["inc", "inc_low", "inc_up", "inc100", "inc100_low", "inc100_up"]},
        })
print("sentinelles :", len(documents), "lignes")

# 2 : odissé : 3 fichiers parquet (bronchiolite france, bronchiolite région, grippe région)
nb_avant = len(documents)
for fichier in sorted(glob.glob("donnees_brut/epidemies/odisse/*.parquet")):
    df = pd.read_parquet(fichier)
    maladie = "bronchiolite" if "bronchiolite" in fichier else "grippe"
    col_taux = [c for c in df.columns if c.startswith("taux_")]
    col_principale = [c for c in col_taux if c.startswith("taux_passages")][0]   # passages aux urgences
    for _, r in df.iterrows():
        annee, num = int(r["semaine"][:4]), int(r["semaine"][-2:])                  # "2026-S47" -> 2026, 47
        documents.append({
            "source": "odisse",
            "maladie": maladie,
            "niveau": "region" if "region" in df.columns else "france",
            "region": r["region"] if "region" in df.columns else None,
            "region_nom": r["reglib"] if "reglib" in df.columns else None,
            "annee": annee,
            "semaine": annee * 100 + num,
            "date": pd.to_datetime(r["date_complet"]).to_pydatetime(),
            "age": r["sursaud_cl_age_gene"],
            "valeur_principale": None if pd.isna(r[col_principale]) else float(r[col_principale]),
            "valeurs": {c: (None if pd.isna(r[c]) else float(r[c])) for c in col_taux},
        })
print("odissé :", len(documents) - nb_avant, "lignes")

#    3:  on vide la collection et on la remplit (comme ça on peut relancer sans doublons)
db["epidemies"].delete_many({})
db["epidemies"].insert_many(documents)
db["epidemies"].create_index([("maladie", 1), ("region", 1), ("semaine", 1)])
print("\nepidemies dans atlas :", db["epidemies"].count_documents({}))

# 4: le résumé par année pour le modèle : moyenne, pic (la pire semaine), total et nb de semaines
# attention : "total" n'a de sens que pour sentinelles (somme des cas pour 100 000 sur l'année)
db["epidemies"].aggregate([
    {"$group": {
        "_id": {"source": "$source", "maladie": "$maladie", "niveau": "$niveau",
                "region": "$region", "age": "$age", "annee": "$annee"},
        "moyenne": {"$avg": "$valeur_principale"},
        "pic": {"$max": "$valeur_principale"},
        "total": {"$sum": "$valeur_principale"},
        "nb_semaines": {"$sum": 1}}},
    {"$out": "epidemies_annee"}
])
print("epidemies_annee :", db["epidemies_annee"].count_documents({}))

# 5  verification : combien de lignes par source / maladie / niveau, et sur quelles années
print("\n---- verification ----")
for r in db["epidemies"].aggregate([
        {"$group": {"_id": {"source": "$source", "maladie": "$maladie", "niveau": "$niveau"},
                    "lignes": {"$sum": 1}, "debut": {"$min": "$annee"}, "fin": {"$max": "$annee"}}},
        {"$sort": {"_id.source": 1, "_id.maladie": 1}}]):
    i = r["_id"]
    print(i["source"], "|", i["maladie"], "|", i["niveau"], "|", r["lignes"], "lignes |", r["debut"], "->", r["fin"])

# un exemple : la grippe en france, par année (sentinelles)
print("\n---- grippe france par année (sentinelles, cas pour 100 000) ----")
for r in db["epidemies_annee"].find({"_id.source": "sentinelles", "_id.maladie": "grippe", "_id.niveau": "france"}).sort("_id.annee", 1):
    print(r["_id"]["annee"], "| total :", r["total"], "| pic :", r["pic"], "| semaines :", r["nb_semaines"])

client.close()