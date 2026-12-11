# ancienne version avec getpass (mot de passe tapé au lancement), remplacée par config.py
# import pandas as pd
# from pymongo import MongoClient
# from getpass import getpass

# ===== TP Atlas : pipeline Python → MongoDB Atlas =====
import pandas as pd
from pymongo import MongoClient
from config import MDP_ATLAS   # mot de passe rangé dans config.py

# ---------- 1. Connexion à Atlas ----------
client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
client.admin.command("ping")
print("Connexion OK")

# db = client["medicaments_tp"]       # ancienne base du TP
db = client["penuries_medicaments"]   # base du projet : tout au même endroit
collection = db["ruptures"]         # collection créée automatiquement

# ------- 2. Lecture du CSV ---
#chemin = "bdpm-disponibilite.csv"
chemin = "donnees_brut/bdpm-disponibilite.csv" # un peu de rangement
dispo = pd.read_csv(chemin, sep=";", encoding="utf-8-sig", dtype={"cis": str, "cip13": str})
print("Lignes lues :", len(dispo))

# ------- 3. Nettoyage --------
#ordre du nettoyage final
#renommer les colonnes
# convertir les dates
# contrôle qualité (date_future) 2027... ?
# cases vides en null
# chargement dans Atlas

# Le fichier a 2 colonnes mal nommées : on les renomme
dispo = dispo.rename(columns={"lien_ansm": "date_remise_dispo", "colonne_8": "lien_ansm"})

# on fait un ajout pour passer du texte à un format date
#for col in ["date_debut", "date_maj", "date_remise_dispo"]:
#    dispo[col] = pd.to_datetime(dispo[col], errors="coerce") # on separe finalement

for col in ["date_debut", "date_maj"]:
    dispo[col] = pd.to_datetime(dispo[col], errors="coerce")

# date_remise_dispo est au format français jour/mois/année  donc on met ainsi
dispo["date_remise_dispo"] = pd.to_datetime(dispo["date_remise_dispo"], format="%d/%m/%Y", errors="coerce")


# Contrôle qualité : on ne supprime pas la date divination 2027 mais elle ne sera plus prise en compte
aujourd_hui = pd.Timestamp.today()
futur = dispo["date_debut"] > aujourd_hui
print("Dates de début dans le futur :", futur.sum())
print(dispo.loc[futur, ["cis", "libelle_statut", "date_debut"]])

#dispo["date_anomalie"] = futur                 # on garde une trace : True = date suspecte en fait
# la date est bonne pour 2027, le labo a prévenu de l'arrêt d'un médicament en 2027
dispo["date_future"] = futur   # True = événement annoncé à l'avance (ex. arrêt de commercialisation prévu)
#dispo.loc[futur, "date_debut"] = pd.NaT        # on vide la date fausse (devient null)
# plus besoin, la date étant bonne

# Les cases vides (NaN) deviennent null dans MongoDB
dispo = dispo.astype(object).where(dispo.notna(), None)

# ----- 4. Chargement dans Atlas ------

collection.delete_many({})                              # vide la collection pour pouvoir relancer
collection.insert_many(dispo.to_dict("records"))
collection.create_index("cis")                      # recherches et jointures plus rapides
print("Documents dans Atlas :", collection.count_documents({}))

# --------- 5. Pipeline 1 : nombre de médicaments par statut -------
pipeline1 = [
    {"$group": {"_id": "$libelle_statut", "nombre": {"$sum": 1}}},
    {"$sort": {"nombre": -1}}
]
print("\n--- Nombre par statut ---")
for doc in collection.aggregate(pipeline1):
    print(doc["_id"], ":", doc["nombre"])

# ---- 6. Pipeline 2 : les 10 ruptures les plus anciennes -----
pipeline2 = [
    {"$match": {"libelle_statut": "Rupture de stock"}},
    {"$sort": {"date_debut": 1}},
    {"$limit": 10},
    {"$project": {"_id": 0, "cis": 1, "date_debut": 1}}
]
print("\n--- 10 ruptures les plus anciennes ---")
for doc in collection.aggregate(pipeline2):
  #  print(doc["cis"], "depuis le", doc["date_debut"])
    print(doc["cis"], "depuis le", doc["date_debut"].strftime("%d/%m/%Y")) # on change ici aussi après chgt date

# --- 7. Pipeline 3 : nombre de signalements par année de début -------
# pipeline3 = [
#     {"$group": {"_id": {"$substr": ["$date_debut", 0, 4]}, "nombre": {"$sum": 1}}},
#     {"$sort": {"_id": 1}}
# ]

# donc on change le group et le sort avec des dates
pipeline3 = [
    {"$group": {"_id": {"$year": "$date_debut"}, "nombre": {"$sum": 1}}},
    {"$sort": {"_id": 1}}
]
print("\n--- Signalements par année ---")
for doc in collection.aggregate(pipeline3):
    print(doc["_id"], ":", doc["nombre"])

client.close()

## on a une date en 2027, divination? + pb de date: on reprends la pipeline avec des ajouts