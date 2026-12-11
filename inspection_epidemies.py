#avant  pip install pyarrow dans Terminal pour Pandas


# inspection des fichiers épidémies : on regarde juste à quoi ils ressemblent
# sentinelles en json, odissé en parquet. pas de chargement ici, juste voir les colonnes et quelques lignes

import json, glob
import pandas as pd

# 1 sentinelles (json) : on regarde la structure du fichier
for fichier in sorted(glob.glob("donnees_brut/epidemies/sentinelles/*.json")):
    with open(fichier, encoding="utf-8") as f:
        contenu = json.load(f)
    print("\n----", fichier)
    print("type :", type(contenu).__name__)
    if isinstance(contenu, dict):
        print("clés :", list(contenu.keys())[:10])
    elif isinstance(contenu, list):
        print("nombre d'éléments :", len(contenu))
        print("premier élément :", contenu[0])

# 2  odissé (parquet) : colonnes, nombre de lignes, 3 premières lignes
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)
for fichier in sorted(glob.glob("donnees_brut/epidemies/odisse/*.parquet")):
    df = pd.read_parquet(fichier)
    print("\n----", fichier)
    print("lignes :", len(df))
    print("colonnes :", list(df.columns))
    print(df.head(3))


# 3 suite  sentinelles : on regarde dedans (meta = description, data = les valeurs) sur un seul fichier
with open("donnees_brut/epidemies/sentinelles/inc-3-RDD-ds2.json", encoding="utf-8") as f:
    contenu = json.load(f)
print("\n---- sentinelles : meta ----")
print(contenu["meta"])
print("\n---- sentinelles : data ----")
print("type :", type(contenu["data"]).__name__, "| taille :", len(contenu["data"]))
print("premier élément :", contenu["data"][0])
print("dernier élément :", contenu["data"][-1])

# 4 suite odissé : sur quelle période et quelles classes d'âge?
for fichier in sorted(glob.glob("donnees_brut/epidemies/odisse/*.parquet")):
    df = pd.read_parquet(fichier)
    print("\n----", fichier.split("\\")[-1])
    print("période :", df["date_complet"].min(), "->", df["date_complet"].max())
    print("classes d'âge :", sorted(df["sursaud_cl_age_gene"].unique()))
    if "region" in df.columns:
        print("régions :", sorted(df["region"].unique()))