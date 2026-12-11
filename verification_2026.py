# vérification grandeur nature : les molécules jugées à risque pour 2026
# sont elles en tension ou en rupture aujourd'hui (fin 2026) sur le site de l'ansm ?
# situation_ansm n'a jamais servi à entrainer le modèle : c'est un vrai test

# 1 : connexion et imports
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd
from sklearn.metrics import roc_auc_score

# on élargit l'affichage de pandas, sinon les tableaux trop larges sont coupés avec des ... dans la console
pd.set_option("display.width", 250)
# et on affiche toutes les colonnes (sinon pandas décide lui même combien il en montre)
pd.set_option("display.max_columns", None)

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2 : la situation actuelle sur le site de l'ansm
sit = pd.DataFrame(list(db["situation_ansm"].find({}, {"_id": 0, "cis": 1, "libelle_statut": 1})))
print("---- statuts actuels")
print(sit["libelle_statut"].value_counts())
# on garde les tensions et les ruptures (pas les remises à disposition)
sit = sit[sit["libelle_statut"].str.contains("ension|upture", na=False)]

# 3 : du médicament (cis) à la molécule
med = pd.DataFrame(list(db["medicaments"].find({}, {"_id": 0, "cis": 1, "cles_molecule": 1})))
med = med.explode("cles_molecule")
sit["cis"] = sit["cis"].astype(str)
med["cis"] = med["cis"].astype(str)
touchees = set(sit.merge(med, on="cis")["cles_molecule"].dropna())
print("\nmolécules en tension ou rupture aujourd'hui :", len(touchees))

# 4 : on compare avec le risque prédit pour 2026
r26 = pd.read_csv("risque_2026.csv", sep=";", encoding="utf-8-sig")
r26["en_tension_aujourdhui"] = r26["cle"].isin(touchees).astype(int)
print("molécules mitm en tension aujourd'hui :", r26["en_tension_aujourdhui"].sum(), "sur", len(r26))

print("\n---- part en tension aujourd'hui selon le niveau de risque prédit")
print(r26.groupby("niveau", observed=True)["en_tension_aujourdhui"].agg(["mean", "size"]).round(3))

print("\nauc du modèle :", round(roc_auc_score(r26["en_tension_aujourdhui"], r26["risque_2026"]), 3))
print("auc de la règle simple (signalée en 2025) :",
      round(roc_auc_score(r26["en_tension_aujourdhui"], r26["signalee_2025"]), 3))

# 5 :  parmi les molécules pas signalées en 2025 (les retours possibles)
nv = r26["signalee_2025"] == 0
print("\n---- pas signalées en 2025 :", nv.sum(), "dont en tension aujourd'hui :", r26.loc[nv, "en_tension_aujourdhui"].sum())
print(r26[nv].groupby("niveau", observed=True)["en_tension_aujourdhui"].agg(["mean", "size"]).round(3))
if r26.loc[nv, "en_tension_aujourdhui"].nunique() > 1:
    print("auc du modèle sur elles :", round(roc_auc_score(r26.loc[nv, "en_tension_aujourdhui"], r26.loc[nv, "risque_2026"]), 3))
print("\nexemples : pas signalées en 2025, risque élevé, et en tension aujourd'hui")
print(r26[nv & (r26["niveau"] == "élevé") & (r26["en_tension_aujourdhui"] == 1)][
          ["cle", "atc1", "risque_2026", "raisons"]].head(15).to_string(index=False))

# 6 :  export pour tableau
r26.to_csv("tableau/risque_2026.csv", sep=";", decimal=",", encoding="utf-8-sig", index=False)
print("\ntableau/risque_2026 mis à jour :", r26.shape)