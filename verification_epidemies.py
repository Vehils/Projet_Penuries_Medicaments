# verification des données épidémies avant le croisement avec les molécules
# on ne modifie rien: on vérifie juste que les données sont cohérentes,
# qu'on ne mélange pas national / région / âge, qu'on a toutes les années pour chaque maladie, etc.

# 1 :connexion
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2: on met epidemies_annee à plat
# les champs sont dans _id (à cause du $group), donc on les sort
docs = list(db["epidemies_annee"].find())
df = pd.json_normalize(docs)
df.columns = [c.replace("_id.", "") for c in df.columns]
print("taille :", df.shape)
print("colonnes :", df.columns.tolist())

# 3 les niveaux : est ce qu'on mélange national, région, âge ?
# si oui, il faudra filtrer avant d'additionner, sinon on compte plusieurs fois
for col in ["source", "niveau", "age"]:
    if col in df.columns:
        print("\n----", col)
        print(df[col].value_counts(dropna=False))

# 4 :les trous : quelles années on a pour chaque maladie
print("\n---- années par maladie")
print(pd.crosstab(df["maladie"], df["annee"]))

#pb : 2 sources pour la grippe : "Sentinelles" et "Santé publique France" -> on ne peut pas les additionner ( et ne se correspondent pas exactement)
# pas de brochiolite pour 2020-2021, pas de grippe pour 2020-2021 et 2021-2022, pas d'ira pour 2019-2020
#signament pénurie nationaux  donc il faudra prendre le nuveau France et pas les régions
# a noté : année civile donc épidémies hivernales coupées en 2 années (ex : grippe 2021-2022)
# classe d'ages à homogénéiser : 0-4 ans, 5-14 ans, 15-64 ans, 65 ans et plus

# 5  on uniformise l'écriture des âges
df["age"] = df["age"].str.lower()

# 6 : on regarde le niveau france seulement : source, maladie, années, nb de semaines
# nb_semaines < 52 -> année incomplète
fr = df[df["niveau"] == "france"]
print("\n---- niveau france")
print(fr[["source", "maladie", "age", "annee", "nb_semaines", "pic", "total"]]
      .sort_values(["maladie", "annee"]).to_string())
