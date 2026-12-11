# concentration et persistance des pénuries
# partie 1 : concentration (indice hhi) : un marché tenu par peu d'acteurs est il plus fragile ?
# partie 2 : persistance : une pénurie dure t'elle ? quelles molécules sont en pénurie chronique ?

# 1 : connexion et imports
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import chi2_contingency


pd.set_option("display.width", 250) # on élargit l'affichage de pandas, sinon les tableaux trop larges sont coupés avec des ... dans la console

pd.set_option("display.max_columns", None) # et on affiche toutes les colonnes (sinon pandas décide lui même combien il en montre)

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2 : la table, une ligne par molécule mitm (comme pour les analyses descriptives)
t = pd.read_csv("table_variables.csv", sep=";", encoding="utf-8-sig")
mol = t[t["annee"] == 2024].copy()
mol["signalee"] = ((mol["nb_annees_signalee"] + mol["cible"]) > 0).astype(int)
mol["groupe_taille"] = pd.cut(mol["nb_medicaments"], [0, 2, 5, 15, 1000],
                              labels=["1 à 2 médicaments", "3 à 5", "6 à 15", "16 et plus"])


# 3 : l'indice hhi : somme des parts au carré
# 1 = un seul acteur, proche de 0 = beaucoup d'acteurs avec des parts égales
def hhi(valeurs):
    parts = valeurs.value_counts(normalize=True)
    return (parts ** 2).sum()


# 3a : hhi des pays de fabrication (certificats edqm valides)
fab = pd.DataFrame(list(db["fabricants_cep"].find(
    {"statut": "Valid"}, {"_id": 0, "cle_molecule": 1, "fabricant": 1, "pays": 1})))
fab = fab[fab["cle_molecule"].isin(mol["cle"])].drop_duplicates(["cle_molecule", "fabricant"])
hhi_pays = fab.groupby("cle_molecule")["pays"].apply(hhi).rename("hhi_pays")

# 3b  : hhi des laboratoires (la part de chaque laboratoire dans les médicaments de la molécule)
med = pd.DataFrame(list(db["medicaments"].find({}, {"_id": 0})))
print("champs de medicaments :", med.columns.tolist())
col_lab = next(c for c in ["titulaire", "titulaires", "laboratoire", "laboratoires", "laboratoire_norm"]
               if c in med.columns)
print("champ laboratoire utilisé :", col_lab)
med = med[["cles_molecule", col_lab]].explode("cles_molecule").explode(col_lab)
med = med[med["cles_molecule"].isin(mol["cle"])]
hhi_labos = med.groupby("cles_molecule")[col_lab].apply(hhi).rename("hhi_labos")

mol = mol.merge(hhi_pays, left_on="cle", right_index=True, how="left")
mol = mol.merge(hhi_labos, left_on="cle", right_index=True, how="left")
print("\n---- hhi")
print(mol[["hhi_labos", "hhi_pays"]].describe().round(2))

# 4  : concentration et signalements
mol["conc_labos"] = pd.cut(mol["hhi_labos"], [0, 0.25, 0.5, 0.999, 1.0], include_lowest=True,
                           labels=["éclaté (< 0.25)", "0.25 à 0.5", "concentré (0.5 à 1)", "un seul labo"])
mol["conc_pays"] = pd.cut(mol["hhi_pays"], [0, 0.5, 0.999, 1.0], include_lowest=True,
                          labels=["plusieurs pays (< 0.5)", "concentré (0.5 à 1)", "un seul pays"])
for col in ["conc_labos", "conc_pays"]:
    d = mol[mol[col].notna()]
    p = chi2_contingency(pd.crosstab(d[col], d["signalee"]))[1]
    print("\n----", col, "p =", round(p, 4))
    print(d.groupby(col, observed=True)["signalee"].agg(["mean", "size"]).round(3))
# même piège que d'habitude : on regarde à taille égale
print("\n---- concentration des labos à taille égale")
print(pd.crosstab(mol["groupe_taille"], mol["conc_labos"], values=mol["signalee"], aggfunc="mean").round(2))
print(pd.crosstab(mol["groupe_taille"], mol["conc_labos"]))

# 5 : dépendance chine + inde par classe atc (part des certificats valides en chine ou en inde)
noms_atc = {"A": "Digestif et métabolisme", "B": "Sang", "C": "Cardiovasculaire", "D": "Dermatologie",
            "G": "Génito-urinaire, hormones sexuelles", "H": "Hormones (hors sexuelles)",
            "J": "Anti-infectieux", "L": "Anticancéreux, immunité", "M": "Muscles et squelette",
            "N": "Système nerveux", "P": "Antiparasitaires", "R": "Respiratoire",
            "S": "Organes des sens", "V": "Divers"}
dep = fab.merge(mol[["cle", "atc1"]], left_on="cle_molecule", right_on="cle")
dep_atc = dep.groupby("atc1").agg(part_cn_in=("pays", lambda s: s.isin(["CN", "IN"]).mean()),
                                  nb_molecules=("cle_molecule", "nunique"),
                                  nb_certificats=("pays", "size")).sort_values("part_cn_in")
dep_atc.index = dep_atc.index + " - " + dep_atc.index.map(noms_atc)
print("\n---- part des certificats en chine ou en inde, par classe atc")
print(dep_atc.round(3).to_string())

fig, ax = plt.subplots(figsize=(9, 7))
ax.barh(dep_atc.index, dep_atc["part_cn_in"] * 100, color="#c53030")
for i, (v, n) in enumerate(zip(dep_atc["part_cn_in"], dep_atc["nb_molecules"])):
    ax.text(v * 100 + 1, i, f"{v * 100:.0f} % ({n} molécules)", va="center", fontsize=9)
ax.set_xlim(0, 110)
ax.set_xlabel("% des fabricants (certificats valides) situés en Chine ou en Inde")
ax.set_title("Dépendance à la Chine et à l'Inde par classe ATC (molécules MITM)")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.text(0.01, 0.01, "Source : EDQM (certificats CEP valides), BDPM, liste MITM", fontsize=8, color="grey")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig("graphiques/12_dependance_atc.png", dpi=150)
plt.close(fig)
print("graphique 12 enregistré")

# 6 :  persistance : d'une année à l'autre
# ligne 0 = pas signalée en N, ligne 1 = signalée en N ; colonnes = l'année suivante
print("\n---- transitions d'une année à l'autre (toutes années)")
print(pd.crosstab(t["signale_N"], t["cible"], normalize="index").round(3))
print("\n---- par année N")
for an in range(2019, 2025):
    d = t[t["annee"] == an]
    reste = d.loc[d["signale_N"] == 1, "cible"].mean()
    devient = d.loc[d["signale_N"] == 0, "cible"].mean()
    print(an, "-> reste signalée :", round(reste, 3), "- devient signalée :", round(devient, 3))

# 7 :  la suite des 7 années (2019 à 2025) pour chaque molécule
seq = t.pivot(index="cle", columns="annee", values="signale_N")
seq[2025] = t[t["annee"] == 2024].set_index("cle")["cible"]


def plus_longue_suite(ligne):
    # le plus grand nombre d'années signalées à la suite
    meilleur = en_cours = 0
    for v in ligne:
        en_cours = en_cours + 1 if v == 1 else 0
        meilleur = max(meilleur, en_cours)
    return meilleur


duree = pd.DataFrame({"nb_annees": seq.sum(axis=1), "plus_longue_suite": seq.apply(plus_longue_suite, axis=1)})
print("\n---- nombre d'années signalées sur 7 (nombre de molécules)")
print(duree["nb_annees"].value_counts().sort_index())
print("\n---- plus longue suite d'années signalées")
print(duree["plus_longue_suite"].value_counts().sort_index())
# intermittentes : signalées, puis plus, puis de nouveau
inter = (duree["nb_annees"] > duree["plus_longue_suite"]).sum()
print("\nmolécules intermittentes (signalées, puis plus, puis de nouveau) :", inter)

# 8 : les pénuries chroniques : signalées les 7 années
chron = duree[duree["nb_annees"] == 7].index
liste = mol.set_index("cle").loc[chron, ["atc1", "nb_medicaments_mitm", "nb_laboratoires"]]
print("\n---- signalées les 7 années :", len(chron), "molécules (top 20 par nb de médicaments mitm)")
print(liste.sort_values("nb_medicaments_mitm", ascending=False).head(20).to_string())

fig, ax = plt.subplots()
compte = duree["nb_annees"].value_counts().sort_index()
ax.bar(compte.index, compte.values, color="#2b6cb0")
for x, v in compte.items():
    ax.text(x, v + 5, str(v), ha="center", fontsize=9)
ax.set_xticks(range(0, 8))
ax.set_xlabel("nombre d'années avec au moins un signalement (2019-2025)")
ax.set_ylabel("nombre de molécules MITM")
ax.set_title("Combien d'années une molécule MITM est-elle signalée ?")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.text(0.01, 0.01, "Source : ANSM (signalements) - 1296 molécules MITM", fontsize=8, color="grey")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig("graphiques/13_persistance.png", dpi=150)
plt.close(fig)
print("graphique 13 enregistré")

# 9 : ajout pour export pour tableau (même format que export_tableau.py)
import os
os.makedirs("tableau", exist_ok=True)
def vers_tableau(df, nom):
    df.to_csv(f"tableau/{nom}.csv", sep=";", decimal=",", encoding="utf-8-sig", index=False)
    print("tableau/" + nom, ":", df.shape)

vers_tableau(dep_atc.reset_index().rename(columns={"atc1": "classe_atc"}), "dependance_atc")
trans = []
for an in range(2019, 2025):
    d = t[t["annee"] == an]
    trans.append({"annee_N": an,
                  "reste_signalee": d.loc[d["signale_N"] == 1, "cible"].mean(),
                  "devient_signalee": d.loc[d["signale_N"] == 0, "cible"].mean()})
vers_tableau(pd.DataFrame(trans), "persistance_transitions")
vers_tableau(duree.reset_index(), "persistance_duree")