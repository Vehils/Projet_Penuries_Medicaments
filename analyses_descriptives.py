# analyses descriptives pour les diapos

# on part de la table_variables.csv, pas besoin de mongo ici
# chaque graphique va dans graphiques/ avec la source en bas

# 1 :  imports et style commun pour tous les graphiques
import os
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import chi2_contingency

plt.rcParams.update({"figure.figsize": (9, 5), "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False})
BLEU = "#2b6cb0"
GRIS = "#a0aec0"
ORANGE = "#dd6b20"
SOURCE = "Source : ANSM (signalements), BDPM, Open Medic, EDQM - molécules MITM"
os.makedirs("graphiques", exist_ok=True)


# 2 : deux petites fonctions pour ne pas répéter le code
# finir : on met la source, on enregistre, on ferme
def finir(fig, nom):
    fig.text(0.01, 0.01, SOURCE, fontsize=8, color="grey")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(f"graphiques/{nom}.png", dpi=150)
    plt.close(fig)
    print("graphique enregistré :", nom)


# test_khi2 : est ce que la différence entre les groupes peut venir du hasard ?
# p < 0.05 -> la différence est significative
def test_khi2(groupe, y):
    p = chi2_contingency(pd.crosstab(groupe, y))[1]
    return p


# 3 : la table
t = pd.read_csv("table_variables.csv", sep=";", encoding="utf-8-sig")
print("table :", t.shape)

# 4  : une ligne par molécule pour les analyses 2 et 3
# avec les 6 années, chaque molécule compterait 6 fois et le test serait faussé
# donc on regarde : signalée au moins une fois entre 2019 et 2025
mol = t[t["annee"] == 2024].copy()
mol["signalee"] = ((mol["nb_annees_signalee"] + mol["cible"]) > 0).astype(int)
print("molécules :", len(mol), "signalées au moins une fois :", round(mol["signalee"].mean(), 3))


# analyse 1 : évolution des signalements de 2019 à 2025
# signale_N donne 2019 à 2024, la cible de 2024 donne 2025
evol = t.groupby("annee")["signale_N"].mean()
evol[2025] = t.loc[t["annee"] == 2024, "cible"].mean()
print("\n---- analyse 1 : part des molécules mitm signalées par année")
print(evol.round(3))

fig, ax = plt.subplots()
ax.plot(evol.index, evol.values * 100, marker="o", color=BLEU, linewidth=2)
for an, v in evol.items():
    ax.annotate(f"{v * 100:.0f} %", (an, v * 100), textcoords="offset points", xytext=(0, 8), ha="center")
# on marque 2021 : les obligations de déclaration changent
ax.axvline(2021, color=GRIS, linestyle="--")
ax.text(2021.05, 20, "obligations de déclaration\nrenforcées", color="grey", fontsize=9)
ax.set_ylim(0, 65)
ax.set_ylabel("% des molécules MITM signalées")
ax.set_title("Part des molécules MITM avec au moins un signalement dans l'année")
finir(fig, "01_evolution_signalements")


# analyse 2  : la structure (laboratoires, génériques, part chine inde)
# on fait des groupes
mol["groupe_labos"] = pd.cut(mol["nb_laboratoires"], [0, 1, 3, 1000], labels=["1 labo", "2 à 3", "4 et plus"])
mol["groupe_generiques"] = (mol["nb_groupes_generiques"] > 0).map({False: "sans générique", True: "avec générique"})
# chine inde : seulement les 537 molécules dont on connait les fabricants
connus = mol[mol["fabricants_connus"] == True].copy()
connus["groupe_cn_in"] = (connus["part_cn_in"] > 0.5).map({False: "50 % ou moins", True: "plus de 50 %"})

print("\n---- analyse 2 : part signalée selon la structure")
fig, axes = plt.subplots(1, 3, figsize=(13, 5), sharey=True)
graphes = [(mol, "groupe_labos", "Nombre de laboratoires"),
           (mol, "groupe_generiques", "Génériques"),
           (connus, "groupe_cn_in", "Fabricants en Chine ou Inde\n(537 molécules à fabricants connus)")]
for ax, (donnees, col, titre) in zip(axes, graphes):
    part = donnees.groupby(col, observed=True)["signalee"].agg(["mean", "size"])
    p = test_khi2(donnees[col], donnees["signalee"])
    print("\n", col, "p =", round(p, 4))
    print(part.round(3))
    ax.bar(part.index.astype(str), part["mean"] * 100, color=BLEU)
    # on écrit le % et le nombre de molécules au dessus de chaque barre
    for i, (m, n) in enumerate(zip(part["mean"], part["size"])):
        ax.text(i, m * 100 + 1, f"{m * 100:.0f} %\n(n={n})", ha="center", fontsize=9)
    ax.set_title(f"{titre}\np = {p:.3f}", fontsize=10)
axes[0].set_ylabel("% de molécules signalées au moins une fois (2019-2025)")
axes[0].set_ylim(0, 110)
fig.suptitle("Part des molécules MITM en pénurie selon leur structure")
finir(fig, "02_structure")
# on ajoute
# analyse 2 bis : attention, beaucoup de labos = souvent beaucoup de médicaments
# et plus de médicaments = plus d'occasions d'avoir un signalement:  confusion
# donc on compare à taille égale (même nombre de médicaments)
mol["groupe_taille"] = pd.cut(mol["nb_medicaments"], [0, 2, 5, 15, 1000],
                              labels=["1 à 2 médicaments", "3 à 5", "6 à 15", "16 et plus"])
print("\n---- analyse 2 bis : part signalée à taille égale")
print("\nlaboratoires :")
print(pd.crosstab(mol["groupe_taille"], mol["groupe_labos"], values=mol["signalee"], aggfunc="mean").round(2))
print("\nnombre de molécules dans chaque case :")
print(pd.crosstab(mol["groupe_taille"], mol["groupe_labos"]))
print("\ngénériques :")
print(pd.crosstab(mol["groupe_taille"], mol["groupe_generiques"], values=mol["signalee"], aggfunc="mean").round(2))


# analyse 3 :   les classes atc
# on met les noms des classes, plus lisible que juste la lettre
noms_atc = {"A": "Digestif et métabolisme", "B": "Sang", "C": "Cardiovasculaire", "D": "Dermatologie",
            "G": "Génito-urinaire, hormones sexuelles", "H": "Hormones (hors sexuelles)",
            "J": "Anti-infectieux", "L": "Anticancéreux, immunité", "M": "Muscles et squelette",
            "N": "Système nerveux", "P": "Antiparasitaires", "R": "Respiratoire",
            "S": "Organes des sens", "V": "Divers"}
mol["classe"] = mol["atc1"] + " - " + mol["atc1"].map(noms_atc)
atc = mol.groupby("classe")["signalee"].agg(["mean", "size"]).sort_values("mean")
p = test_khi2(mol["classe"], mol["signalee"])
print("\n---- analyse 3 : part signalée par classe atc, p =", round(p, 4))
print(atc.round(3))

fig, ax = plt.subplots(figsize=(9, 7))
ax.barh(atc.index, atc["mean"] * 100, color=BLEU)
for i, (m, n) in enumerate(zip(atc["mean"], atc["size"])):
    ax.text(m * 100 + 1, i, f"{m * 100:.0f} % (n={n})", va="center", fontsize=9)
ax.set_xlim(0, 110)
ax.set_xlabel("% de molécules signalées au moins une fois (2019-2025)")
ax.set_title(f"Part des molécules MITM en pénurie par classe ATC (p = {p:.3f})")
finir(fig, "03_classes_atc")


# Partie 2 : analyses 4 à 6

# 5 : imports en plus
# on a besoin de mongo pour le pic de grippe 2025 (pas dans la table, qui s'arrête à N = 2024)
from pymongo import MongoClient
from config import MDP_ATLAS
from scipy.stats import mannwhitneyu

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]


# analyse 4 :  les 25 molécules de l'hiver face aux autres, avec l'intensité de la grippe
# 25 molécules et 7 années : on regarde, on ne fait pas de test (trop peu de points)
epi = pd.DataFrame(list(db["epidemies_modele"].find({}, {"_id": 0, "annee": 1, "grippe_pic": 1})))
epi = epi.set_index("annee")["grippe_pic"]

t["hiver"] = t["lien_hivernal"].notna()
par_an = t.groupby(["annee", "hiver"])["signale_N"].mean().unstack()
# 2025 : on prend la cible de 2024
par_an.loc[2025] = t[t["annee"] == 2024].groupby("hiver")["cible"].mean()
par_an.columns = ["autres molécules MITM", "25 molécules de l'hiver"]
par_an["pic grippe"] = epi.reindex(par_an.index)
print("\n---- analyse 4 : molécules de l'hiver et grippe")
print(par_an.round(3))

fig, ax = plt.subplots()
# la grippe en barres grises derrière, sur un deuxième axe
ax2 = ax.twinx()
ax2.bar(par_an.index, par_an["pic grippe"], color=GRIS, alpha=0.4)
ax2.set_ylabel("pic de grippe (Sentinelles, pour 100 000)", color="grey")
ax2.spines["top"].set_visible(False)
ax.set_zorder(ax2.get_zorder() + 1)
ax.patch.set_visible(False)
ax.plot(par_an.index, par_an["25 molécules de l'hiver"] * 100, marker="o", color=ORANGE, linewidth=2, label="25 molécules de l'hiver")
ax.plot(par_an.index, par_an["autres molécules MITM"] * 100, marker="o", color=BLEU, linewidth=2, label="autres molécules MITM")
ax.set_ylim(0, 105)
ax.set_ylabel("% des molécules signalées dans l'année")
ax.legend(loc="upper left", frameon=False)
ax.set_title("Molécules de l'hiver (plan ANSM) : signalements et intensité de la grippe")
finir(fig, "04_hiver")


# analyse 5 :  le prix et les pénuries
# le prix vient d'open medic -> seulement les molécules vendues en ville
# prix médian d'une boite sur 2019-2024 pour chaque molécule
prix = t.groupby("cle")["prix_moyen_N"].median().rename("prix_median").reset_index()
mol = mol.merge(prix, on="cle", how="left")
ville = mol[(mol["vendu_en_ville"] == True) & mol["prix_median"].notna()].copy()
# 4 tranches de même taille, des moins chers aux plus chers
ville["tranche_prix"], bornes = pd.qcut(ville["prix_median"], 4, retbins=True,
                                        labels=["les moins chers", "2e quart", "3e quart", "les plus chers"])
prix_part = ville.groupby("tranche_prix", observed=True)["signalee"].agg(["mean", "size"])
p = test_khi2(ville["tranche_prix"], ville["signalee"])
print("\n---- analyse 5 : part signalée par tranche de prix, p =", round(p, 4))
print("bornes des tranches (€ par boite) :", bornes.round(2))
print(prix_part.round(3))

# 5 bis:  même piège que pour les labos, les médicaments pas chers sont souvent de vieux génériques
# avec beaucoup de présentations -> on regarde à taille égale
print("\n---- analyse 5 bis : prix à taille égale")
print(pd.crosstab(ville["groupe_taille"], ville["tranche_prix"], values=ville["signalee"], aggfunc="mean").round(2))
print(pd.crosstab(ville["groupe_taille"], ville["tranche_prix"]))

fig, ax = plt.subplots()
ax.bar(prix_part.index.astype(str), prix_part["mean"] * 100, color=BLEU)
for i, (m, n) in enumerate(zip(prix_part["mean"], prix_part["size"])):
    ax.text(i, m * 100 + 1, f"{m * 100:.0f} %\n(n={n})", ha="center", fontsize=9)
ax.set_ylim(0, 110)
ax.set_ylabel("% de molécules signalées au moins une fois (2019-2025)")
ax.set_title(f"Part des molécules MITM en pénurie selon le prix d'une boite (p = {p:.3f})\n"
             f"molécules vendues en ville (n={len(ville)})", fontsize=11)
finir(fig, "05_prix")


# analyse 6 :  le profil des nouvelles pénuries
# on prend les lignes pas signalées en N, et on compare celles qui le deviennent en N+1 aux autres
# attention : une même molécule peut apparaitre plusieurs années -> les p sont un peu trop optimistes
nouv = t[t["signale_N"] == 0].copy()
print("\n---- analyse 6 : nouvelles pénuries")
print("lignes pas signalées en N :", len(nouv), "dont nouvelles pénuries en N+1 :", int(nouv["cible"].sum()))

# déjà signalée une année d'avant ? (nb_annees_signalee compte N, et N = 0 ici)
nouv["deja_signalee"] = (nouv["nb_annees_signalee"] > 0).map({False: "jamais avant", True: "déjà signalée avant"})
nouv["groupe_labos"] = pd.cut(nouv["nb_laboratoires"], [0, 1, 3, 1000], labels=["1 labo", "2 à 3", "4 et plus"])
nouv["groupe_generiques"] = (nouv["nb_groupes_generiques"] > 0).map({False: "sans générique", True: "avec générique"})
nouv["ville"] = nouv["vendu_en_ville"].map({False: "hôpital seulement", True: "vendue en ville"})

# 6a  : les médianes des deux groupes
variables = ["nb_medicaments", "nb_laboratoires", "nb_groupes_generiques", "log_boites_N", "evol_boites", "prix_moyen_N"]
comp = nouv.groupby("cible")[variables].median().T
comp.columns = ["restent sans signalement", "nouvelle pénurie"]
comp["p"] = [mannwhitneyu(nouv.loc[nouv["cible"] == 1, v].dropna(),
                          nouv.loc[nouv["cible"] == 0, v].dropna())[1] for v in variables]
print(comp.round(3))

# 6b : la part de nouvelles pénuries selon 4 critères
fig, axes = plt.subplots(1, 4, figsize=(15, 5), sharey=True)
graphes = [("deja_signalee", "Déjà signalée avant ?"),
           ("groupe_labos", "Nombre de laboratoires"),
           ("groupe_generiques", "Génériques"),
           ("ville", "Vente en ville")]
for ax, (col, titre) in zip(axes, graphes):
    part = nouv.groupby(col, observed=True)["cible"].agg(["mean", "size"])
    p = test_khi2(nouv[col], nouv["cible"])
    print("\n", col, "p =", round(p, 4))
    print(part.round(3))
    ax.bar(part.index.astype(str), part["mean"] * 100, color=ORANGE)
    for i, (m, n) in enumerate(zip(part["mean"], part["size"])):
        ax.text(i, m * 100 + 1, f"{m * 100:.0f} %\n(n={n})", ha="center", fontsize=9)
    ax.set_title(f"{titre}\np = {p:.3f}", fontsize=10)
    ax.tick_params(axis="x", labelsize=9)
axes[0].set_ylabel("% qui deviennent signalées l'année suivante")
axes[0].set_ylim(0, 70)
fig.suptitle("Nouvelles pénuries : molécules non signalées en N qui le deviennent en N+1")
finir(fig, "06_nouvelles_penuries")