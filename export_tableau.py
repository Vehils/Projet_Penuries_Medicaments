# export des données pour tableau : un dossier tableau/ avec des csv prêts à glisser
# ici les tables de base ; les résultats des analyses (tests, scénarios, modèles) sont exportés par chaque script
# séparateur ; et virgule pour les décimales, comme attendu par tableau en français

# 1 : imports et connexion
import os
import pandas as pd
from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
os.makedirs("tableau", exist_ok=True)


def exporter(df, nom, index=True):
    df.to_csv(f"tableau/{nom}.csv", sep=";", decimal=",", encoding="utf-8-sig", index=index)
    print(nom, ":", df.shape)


noms_atc = {"A": "Digestif et métabolisme", "B": "Sang", "C": "Cardiovasculaire", "D": "Dermatologie",
            "G": "Génito-urinaire, hormones sexuelles", "H": "Hormones (hors sexuelles)",
            "J": "Anti-infectieux", "L": "Anticancéreux, immunité", "M": "Muscles et squelette",
            "N": "Système nerveux", "P": "Antiparasitaires", "R": "Respiratoire",
            "S": "Organes des sens", "V": "Divers"}

# 2 : molecules.csv : une ligne par molécule mitm
t = pd.read_csv("table_variables.csv", sep=";", encoding="utf-8-sig")
mol = t[t["annee"] == 2024].set_index("cle").copy()
mol["nb_annees_signalees"] = mol["nb_annees_signalee"] + mol["cible"]
mol["signalee_2019_2025"] = (mol["nb_annees_signalees"] > 0).astype(int)
mol["chronique"] = (mol["nb_annees_signalees"] == 7).astype(int)
mol["classe_atc"] = mol["atc1"] + " - " + mol["atc1"].map(noms_atc)
mol["prix_median"] = t.groupby("cle")["prix_moyen_N"].median()
# les mêmes groupes que dans les analyses, pour que tableau montre les mêmes chiffres
mol["groupe_taille"] = pd.cut(mol["nb_medicaments"], [0, 2, 5, 15, 1000],
                              labels=["1 à 2 médicaments", "3 à 5", "6 à 15", "16 et plus"])
mol["groupe_labos"] = pd.cut(mol["nb_laboratoires"], [0, 1, 3, 1000], labels=["1 labo", "2 à 3", "4 et plus"])
mol["generiques"] = (mol["nb_groupes_generiques"] > 0).map({False: "sans générique", True: "avec générique"})
mol["vente"] = mol["vendu_en_ville"].map({False: "hôpital seulement", True: "vendue en ville"})
ville = mol["prix_median"].notna() & (mol["vendu_en_ville"] == True)
mol.loc[ville, "tranche_prix"] = pd.qcut(mol.loc[ville, "prix_median"], 4,
                                         labels=["1 - les moins chers", "2", "3", "4 - les plus chers"]).astype(str)
mol["lien_hivernal"] = mol["lien_hivernal"].fillna("aucun")
# le type de molécule (clustering) et le risque prédit pour 2025 (modèle)
clusters = pd.read_csv("clusters_molecules.csv", sep=";", encoding="utf-8-sig", index_col="cle")["groupe"]
mol["type_molecule"] = clusters.map({0: "hospitalières spécialisées", 1: "génériques de masse",
                                     2: "spécialités de ville"})
pred = pd.read_csv("predictions_2025.csv", sep=";", encoding="utf-8-sig", index_col="cle")
mol["risque_2025_logistique"] = pred["risque_logistique"]
mol["risque_2025_rf"] = pred["risque_rf"]
mol["signalee_2025"] = pred["cible"]

colonnes = ["classe_atc", "type_molecule", "lien_hivernal", "nb_medicaments", "nb_medicaments_mitm",
            "nb_laboratoires", "groupe_labos", "groupe_taille", "nb_groupes_generiques", "generiques",
            "vente", "prix_median", "tranche_prix", "fabricants_connus", "nb_fabricants", "part_cn_in",
            "signalee_2019_2025", "nb_annees_signalees", "chronique",
            "risque_2025_logistique", "risque_2025_rf", "signalee_2025"]
exporter(mol[colonnes], "molecules")

# 3 :  molecules_annees.csv : une ligne par molécule et par année 2019 à 2025
an = t[["cle", "annee", "signale_N", "nb_sig_N"]].rename(columns={"signale_N": "signalee", "nb_sig_N": "nb_signalements"})
# an_2025 = t[t["annee"] == 2024][["cle", "cible"]].rename(columns={"cible": "signalee"})
# an_2025["annee"] = 2025
# on prend 2025 dans table_variables_2025.csv (pas la cible de 2024), comme ça on a aussi le nb de signalements
t25 = pd.read_csv("table_variables_2025.csv", sep=";", encoding="utf-8-sig")
an_2025 = t25[["cle", "signale_N", "nb_sig_N"]].rename(columns={"signale_N": "signalee", "nb_sig_N": "nb_signalements"})
an_2025["annee"] = 2025
# on vérifie : 2025 doit avoir 1296 lignes et 619 molécules signalées
print("2025 :", len(an_2025), "lignes -", an_2025["signalee"].sum(), "signalées -", an_2025["nb_signalements"].sum(), "signalements")
an = pd.concat([an, an_2025], ignore_index=True)
# on ajoute de quoi filtrer dans tableau
an = an.merge(mol[["classe_atc", "type_molecule", "lien_hivernal"]], left_on="cle", right_index=True)
exporter(an, "molecules_annees", index=False)

# 4 :  fabricants.csv : une ligne par fabricant et par molécule (certificats valides, molécules mitm)
# pays = code iso à 2 lettres, tableau le reconnait comme pays pour la carte
fab = pd.DataFrame(list(db["fabricants_cep"].find(
    {"statut": "Valid"}, {"_id": 0, "cle_molecule": 1, "fabricant": 1, "pays": 1, "date_emission": 1})))
fab = fab[fab["cle_molecule"].isin(mol.index)].drop_duplicates(["cle_molecule", "fabricant"])
fab = fab.merge(mol[["classe_atc", "type_molecule", "nb_medicaments_mitm"]], left_on="cle_molecule", right_index=True)
fab["chine_inde"] = fab["pays"].isin(["CN", "IN"]).map({True: "Chine ou Inde", False: "autre pays"})
exporter(fab, "fabricants", index=False)

print("\nfichiers dans tableau/ :", os.listdir("tableau"))