# table des épidémies propre pour le modèle : une ligne par année
# règles décidées le 08/12 après verification_epidemies.py

# 1-  connexion
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2-  on met epidemies_annee à plat (les champs sont dans _id)
df = pd.json_normalize(list(db["epidemies_annee"].find()))
df.columns = [c.replace("_id.", "") for c in df.columns]

# 3 - niveau france seulement et une seule source par maladie
# grippe et ira : sentinelles (consultations), bronchiolite : odisse (urgences, 0 an)
fr = df[df["niveau"] == "france"]
garder = (((fr["source"] == "sentinelles") & fr["maladie"].isin(["grippe", "ira"]))
          | ((fr["source"] == "odisse") & (fr["maladie"] == "bronchiolite")))
propre = fr[garder].copy()

# 4 - ira 2020 : 38 semaines seulement (début de la surveillance) -> on met vide
propre.loc[(propre["maladie"] == "ira") & (propre["annee"] == 2020), ["pic", "moyenne"]] = None

# 5 - une ligne par année, une colonne par maladie et par mesure
# pic et moyenne, pas total (2020 a 53 semaines, le total est gonflé)
table = propre.pivot(index="annee", columns="maladie", values=["pic", "moyenne"])
table.columns = [f"{maladie}_{mesure}" for mesure, maladie in table.columns]
table = table.reset_index()

# 6 - 2026 est en cours (47 semaines) -> on le note comme année incomplète
table["annee_complete"] = table["annee"] < 2026
print(table.to_string())

# 7 -  on enregistre dans mongo
# les vides deviennent None (sinon mongo garde des NaN)
table = table.astype(object).where(table.notna(), None)
db["epidemies_modele"].drop()
db["epidemies_modele"].insert_many(table.to_dict("records"))
print("\nepidemies_modele :", db["epidemies_modele"].count_documents({}), "documents")


#nouvelle verf

print(db.list_collection_names())

# puis
for nom in ["signalements_ansm", "ruptures", "situation_ansm"]: # on regarde les collections qui sont suceptibles d'être utilisées pour le modèle
    print("\n----", nom, ":", db[nom].count_documents({}), "documents")
    print(db[nom].find_one())