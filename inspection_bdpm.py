# inspection_bdpm.py
# Étape 1: regarder les fichiers BDPM AVANT de les nettoyer et de les charger dans Atlas.
# on ne modifie rien ici : on lit, on affiche, on note les problèmes.

from pathlib import Path   # pour parcourir le dossier des fichiers
import pandas as pd        # pandas suffit : ces fichiers sont petits


# dossier où se trouvent les CSV BDPM téléchargés, dans le projet
DOSSIER = Path("donnees_brut")

# On prend tous les fichiers qui commencent par "bdpm-" et finissent par ".csv"
# on ignore disponibilite : il est déjà chargé.
fichiers = sorted(DOSSIER.glob("bdpm-*.csv"))
fichiers = [f for f in fichiers if "disponibilite" not in f.name]

if not fichiers:
    print(f"Aucun fichier bdpm-*.csv trouvé dans {DOSSIER.resolve()}")

for fichier in fichiers:
    print("=" * 70)
    print(f"FICHIER : {fichier.name}")
    print("=" * 70)

    #  même méthode que pour disponibilite : séparateur ;, encodage utf-8-sig.
    #  dtype=str : on lit TOUT en texte pour ne perdre aucun zéro au début
    df = pd.read_csv(fichier, sep=";", encoding="utf-8-sig", dtype=str)

    # 1. Taille du fichier
    print(f"Lignes : {len(df)}  |  Colonnes : {df.shape[1]}")

    # 2 noms exacts des colonnes
    print("\nColonnes :")
    for nom in df.columns:
        print(f"  - {nom}")

    # 3les 3 premières lignes, en entier
    print("\nAperçu :")
    with pd.option_context("display.max_columns", None, "display.width", 200):
        print(df.head(3))

    # 4  valeurs manquantes par colonne
    print("\nValeurs manquantes :")
    print(df.isna().sum().to_string())

    # 5  lignes entièrement en double
    print(f"\nLignes en double : {df.duplicated().sum()}")

    # 6 si une colonne "cis" existe : combien de CIS différents, et sont-ils valides ?
    if "cis" in df.columns:
        print(f"CIS différents : {df['cis'].nunique()}")
        mauvais = df.loc[~df["cis"].str.fullmatch(r"\d{8}", na=False), "cis"]
        print(f"CIS qui ne font pas 8 chiffres : {len(mauvais)}")

        print()

# info importantes?  parlent-elles de pénurie ou de remplacement ?
info = pd.read_csv(DOSSIER / "bdpm-informations-importantes.csv", sep=";", encoding="utf-8-sig", dtype=str)
mots = ["rupture", r"\btensions?\b", "pénurie", "substitu", "remplac", "importation", "alternative"]
                        #on enlève hypertension
for mot in mots:
    trouve = info["texte_et_lien"].str.contains(mot, case=False, na=False)
    print(f"{mot} : {trouve.sum()} lignes")

# 3 exemples de textes qui contiennent "rupture", pour voir à quoi ils ressemblent
exemples = info.loc[info["texte_et_lien"].str.contains("rupture", case=False, na=False), "texte_et_lien"]
for texte in exemples.head(3):
    print("\n", texte[:400])

# combien de messages différents parlent de tension d'approvisionnement, et pour combien de médicaments ?
appro = info["texte_et_lien"].str.contains(r"tensions? d.approvisionnement", case=False, na=False)
print("Lignes tension d'approvisionnement :", appro.sum())
print("Messages différents :", info.loc[appro, "texte_et_lien"].nunique())
print("Médicaments (CIS) concernés :", info.loc[appro, "cis"].nunique())


# liste MITM : fichier officiel, tabulations, pas d'en-tête, encodage windows-1252, pb du fichier tex...
import csv
mitm = pd.read_csv(DOSSIER / "CIS_MITM.txt", sep="\t", header=None,
                   encoding="cp1252", dtype=str, quoting=csv.QUOTE_NONE)
print("\nMITM - lignes et colonnes :", mitm.shape)
print(mitm.head(3).to_string())
print("CIS différents :", mitm[0].nunique())
#identique  (bn lignes) entre le json et le MITM

