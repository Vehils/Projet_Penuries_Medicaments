#  table de variables : une ligne = une molécule mitm x une année N
# cible = au moins un signalement l'année N+1
# partie 1 : le squelette, la cible et l'historique des signalements

# 1: connexion
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd
import numpy as np

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2: les molécules mitm
mitm = sorted(d["cle"] for d in db["indicateurs_molecules"].find({"mitm": True}, {"cle": 1}))

# 3 : les signalements par molécule et par année (même calcul que verification_cible.py)
sig = pd.DataFrame(list(db["signalements_ansm"].find(
    {"rattache_molecule": True}, {"cles_molecule": 1, "date_declaration": 1})))
sig["annee"] = sig["date_declaration"].dt.year
sig = sig.explode("cles_molecule")
sig = sig[sig["cles_molecule"].isin(mitm)]
nb = (sig.groupby(["cles_molecule", "annee"]).size()
      .rename("nb_sig_N").reset_index().rename(columns={"cles_molecule": "cle"}))

# 4 :le squelette : toutes les molécules mitm x toutes les années 2019 à 2025
# y compris les molécules sans signalement, sinon on n'a que des 1 et le modèle n'apprend rien
sq = pd.MultiIndex.from_product([mitm, range(2019, 2026)], names=["cle", "annee"]).to_frame(index=False)
sq = sq.merge(nb, on=["cle", "annee"], how="left")
sq["nb_sig_N"] = sq["nb_sig_N"].fillna(0).astype(int)
sq["signale_N"] = (sq["nb_sig_N"] > 0).astype(int)

# 5: l'historique : ce qu'on sait à la fin de l'année N
# nb d'années déjà signalées depuis 2019, N compris
sq = sq.sort_values(["cle", "annee"])
sq["nb_annees_signalee"] = sq.groupby("cle")["signale_N"].cumsum()

# 6: la cible : signalé l'année N+1 ->   on remonte la ligne de l'année suivante
sq["cible"] = sq.groupby("cle")["signale_N"].shift(-1)

# # 7 : on garde N de 2019 à 2024 (pour N = 2025 on ne connait pas encore N+1)
# table = sq[sq["annee"] <= 2024].copy()
# table["cible"] = table["cible"].astype(int)
# print("taille :", table.shape)
# print("\n---- part de cible = 1 par année N")
# print(table.groupby("annee")["cible"].mean().round(3))
#
# # 8- la référence simple : "signalé en N -> signalé en N+1"
# # c'est ce que le modèle devra battre
# print("\n---- signale_N contre cible")
# print(pd.crosstab(table["signale_N"], table["cible"], margins=True))
# print("la règle simple a raison dans", round((table["signale_N"] == table["cible"]).mean(), 3), "des cas")

# pour tester modèle sur 2026, on va aussi mettre 2025 avant

# 7 : on garde N de 2019 à 2025
# N = 2019 à 2024 : la cible est connue (N+1 = 2020 à 2025) -> pour entrainer et tester
# N = 2025 : la cible (2026) n'est pas encore connue -> ces lignes servent à prédire 2026
table = sq.copy()
connue = table["annee"] <= 2024
print("taille :", table[connue].shape, "+ lignes 2025 pour prédire 2026 :", (~connue).sum())
print("\n---- part de cible = 1 par année N")
print(table[connue].groupby("annee")["cible"].mean().round(3))

# 8 : la référence simple : "signalé en N -> signalé en N+1"
# seulement les années où on connait N+1
tc = table[connue]
print("\n---- signale_N contre cible")
print(pd.crosstab(tc["signale_N"], tc["cible"], margins=True))
print("la règle simple a raison dans", round((tc["signale_N"] == tc["cible"]).mean(), 3), "des cas")

# ok pour penurie mais pb nouvelle

# 9 : partie 2 : la structure (indicateurs_molecules)
# attention : c'est la structure d'aujourd'hui, la même pour toutes les années (anachronisme noté)
champs = ["nb_medicaments", "nb_medicaments_mitm", "nb_laboratoires", "nb_fabricants",
          "nb_fabricants_cn_in", "nb_pays", "nb_fabricants_gmp", "nb_groupes_generiques",
          "fabricants_connus", "part_cn_in", "communaute", "taille_communaute",
          "nb_mitm_communaute", "pagerank_fab_max", "lien_hivernal"]
ind = pd.DataFrame(list(db["indicateurs_molecules"].find(
    {"mitm": True}, {"_id": 0, "cle": 1, **{c: 1 for c in champs}})))
table = table.merge(ind, on="cle", how="left")

# 10 : les épidémies : l'intensité de la grippe l'année N, seulement pour les molécules liées à l'hiver
# une épidémie seule est la même pour toutes les molécules d'une année -> elle se confond avec l'année
# donc on la multiplie par le lien : fort = 1, moyen = 0.5, sinon 0
# grippe seulement : c'est la seule série complète depuis 2019 (ira et bronchiolite commencent en 2020)
epi = pd.DataFrame(list(db["epidemies_modele"].find({}, {"_id": 0, "annee": 1, "grippe_pic": 1})))
table = table.merge(epi, on="annee", how="left")
table["poids_hiver"] = table["lien_hivernal"].map({"fort": 1, "moyen": 0.5}).fillna(0)
table["grippe_x_lien"] = table["grippe_pic"] * table["poids_hiver"]

# 11 : contrôles   ( et comme toujours, même si cela ne sert à rien, on croise les doigts  :) )
print("\ntaille :", table.shape)
print("\n---- valeurs manquantes")
print(table.isna().sum()[lambda s: s > 0])
print("\n---- lien hivernal")
print(table.drop_duplicates("cle")["lien_hivernal"].value_counts(dropna=False))
print("\n---- résumé")
print(table.describe().T.round(2).to_string())

# le 12 part plus loin


# 13 : partie 3 : la demande en ville (open medic)
# open medic = médicaments remboursés en ville seulement, pas l'hôpital, données non publiques
# une molécule surtout hospitalière aura peu ou pas de boites -> on le note avec vendu_en_ville

# 13 a : les médicaments : cis -> molécules et code atc
med = pd.DataFrame(list(db["medicaments"].find({}, {"_id": 0, "cis": 1, "cles_molecule": 1, "code_atc": 1})))
print("\nmedicaments :", med.shape, med.columns.tolist())
med = med.explode("cles_molecule").rename(columns={"cles_molecule": "cle"})
med = med[med["cle"].isin(mitm)]

# 13 b :  open medic : une ligne par cis et par année
lignes = []
for d in db["consommation_par_cis"].find():
    for an, v in d["consommation_par_annee"].items():
        lignes.append({"cis": d["_id"], "annee": int(an),
                       "boites": v["boites"], "base": v["base_remboursement"]})
conso = pd.DataFrame(lignes)

# 13 c : on passe du cis à la molécule
# un médicament à 2 molécules compte pour les 2 (une boite d'amoxicilline + clavulanate est une boite pour chacune)
conso = conso.merge(med[["cis", "cle"]].drop_duplicates(), on="cis")
conso = conso.groupby(["cle", "annee"])[["boites", "base"]].sum().reset_index()

# 13 d : toutes les molécules x toutes les années 2018 à 2025 (pas de ligne = 0 boite en ville)
grille = pd.MultiIndex.from_product([mitm, range(2018, 2026)], names=["cle", "annee"]).to_frame(index=False)
conso = grille.merge(conso, on=["cle", "annee"], how="left").fillna({"boites": 0, "base": 0})
#correction :o pen medic a quelques boites négatives (régularisations, ou et  corrections) -> on compte puis on met 0
print("\nlignes avec boites négatives :", (conso["boites"] < 0).sum())
conso["boites"] = conso["boites"].clip(lower=0)
conso["base"] = conso["base"].clip(lower=0)
conso = conso.sort_values(["cle", "annee"])

# 13 e :  les variables de l'année N
conso["log_boites_N"] = np.log1p(conso["boites"])
conso["evol_boites"] = conso["log_boites_N"] - conso.groupby("cle")["log_boites_N"].shift(1)
conso["prix_moyen_N"] = (conso["base"] / conso["boites"]).where(conso["boites"] > 0)
ville = conso.groupby("cle")["boites"].sum().gt(0).rename("vendu_en_ville").reset_index()

table = table.merge(conso[["cle", "annee", "log_boites_N", "evol_boites", "prix_moyen_N"]],
                    on=["cle", "annee"], how="left")
table = table.merge(ville, on="cle", how="left")

# 14: la classe atc :  la plus fréquente parmi les médicaments de la molécule
# atc1 = la lettre (J anti-infectieux, N système nerveux...), 14 classes -> pour le modèle
# atc3 = 4 caractères (J01C pénicillines...) -> pour la description et tableau
atc = med[med["code_atc"].notna() & (med["code_atc"].str.len() >= 4)].copy()
atc["atc1"] = atc["code_atc"].str[0]
atc["atc3"] = atc["code_atc"].str[:4]
atc_mol = atc.groupby("cle").agg(atc1=("atc1", lambda s: s.mode().iloc[0]),
                                 atc3=("atc3", lambda s: s.mode().iloc[0])).reset_index()
table = table.merge(atc_mol, on="cle", how="left")

# 15 : contrôles de la partie 3  ( et comme toujours, même si cela ne sert à rien, on croise les doigts  :) , toujours ;) )
print("\ntaille :", table.shape)
print("\n---- vendues en ville :")
print(table.drop_duplicates("cle")["vendu_en_ville"].value_counts(dropna=False))
print("\n---- atc1 :")
print(table.drop_duplicates("cle")["atc1"].value_counts(dropna=False))
print("\n---- résumé demande")
print(table[["log_boites_N", "evol_boites", "prix_moyen_N"]].describe().round(2))

# 12/16 : on enregistre
#  la table : csv (pour le modèle et tableau) + mongo
# les décisions sur les variables (log, retirer gmp, modèles A et B) se font au moment du modèle,
# ici on garde tout tel quel
# table.to_csv("table_variables.csv", sep=";", index=False, encoding="utf-8-sig")
#
# table_mongo = table.astype(object).where(table.notna(), None)
# db["table_variables"].drop()
# db["table_variables"].insert_many(table_mongo.to_dict("records"))
# print("\ntable_variables :", db["table_variables"].count_documents({}), "documents")

# 16 : on enregistre
# on sépare : les années où la cible est connue (pour le modèle) et 2025 (pour prédire 2026)
connue = table["annee"] <= 2024
table_connue = table[connue].copy()
table_connue["cible"] = table_connue["cible"].astype(int)
table_connue.to_csv("table_variables.csv", sep=";", index=False, encoding="utf-8-sig")
table[~connue].to_csv("table_variables_2025.csv", sep=";", index=False, encoding="utf-8-sig")
print("\ntable_variables.csv :", table_connue.shape, "- table_variables_2025.csv :", table[~connue].shape)

table_mongo = table_connue.astype(object).where(table_connue.notna(), None)
db["table_variables"].drop()
db["table_variables"].insert_many(table_mongo.to_dict("records"))
print("table_variables :", db["table_variables"].count_documents({}), "documents")