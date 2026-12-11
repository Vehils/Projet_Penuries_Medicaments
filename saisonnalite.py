# saisonnalité : est ce qu'il y a plus de signalements certains mois de l'année ?
# l'année civile cachait l'effet de l'hiver, ici on regarde mois par mois

# 1 :  connexion
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import chisquare

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2 :  les molécules mitm et celles de l'hiver
ind = pd.DataFrame(list(db["indicateurs_molecules"].find({"mitm": True}, {"_id": 0, "cle": 1, "lien_hivernal": 1})))
mitm = set(ind["cle"])
hiver = set(ind.loc[ind["lien_hivernal"].notna(), "cle"])

# 3 :  les signalements mitm avec leur mois
sig = pd.DataFrame(list(db["signalements_ansm"].find(
    {"rattache_molecule": True}, {"_id": 0, "cles_molecule": 1, "date_declaration": 1})))
sig = sig.explode("cles_molecule")
sig = sig[sig["cles_molecule"].isin(mitm)].copy()
sig["annee"] = sig["date_declaration"].dt.year
sig["mois"] = sig["date_declaration"].dt.month
sig["hiver"] = sig["cles_molecule"].isin(hiver)
print("signalements mitm :", len(sig))

# 4 :  contrôle qualité : des dates trop fréquentes ? (par ex. tout mis au 1er janvier)
print("\n---- les 5 dates les plus fréquentes")
print(sig["date_declaration"].value_counts().head(5))

# 5 :  nombre de signalements par année et par mois
par_mois = sig.groupby(["annee", "mois"]).size().unstack(fill_value=0)
print("\n---- signalements par année et par mois")
print(par_mois)

# 6 : le profil saisonnier
# on prend la part de chaque mois dans son année (ça enlève la hausse d'une année à l'autre)
# puis la moyenne sur les années ; sans saison, chaque mois ferait environ 8.3 %
part = par_mois.div(par_mois.sum(axis=1), axis=0)
profil = part.mean() * 100
print("\n---- profil saisonnier (% des signalements de l'année)")
print(profil.round(1))

# 7 :  test : la répartition par mois est elle différente d'une répartition au hasard ?
# on tient compte du nombre de jours de chaque mois (février est plus court)
jours = pd.Series([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], index=range(1, 13))
total = par_mois.sum()
attendu = jours / jours.sum() * total.sum()
p = chisquare(total, attendu)[1]
print("\ntest khi deux (mois contre hasard) : p =", p)

# 8 : même profil pour les 25 molécules de l'hiver et pour les autres
profils = {}
for nom, groupe in [("25 molécules de l'hiver", True), ("autres molécules MITM", False)]:
    pm = sig[sig["hiver"] == groupe].groupby(["annee", "mois"]).size().unstack(fill_value=0)
    pm = pm.reindex(columns=range(1, 13), fill_value=0)
    profils[nom] = (pm.div(pm.sum(axis=1), axis=0).mean() * 100)
profils = pd.DataFrame(profils)
print("\n---- profil hiver contre autres (%)")
print(profils.round(1))

# 9 :  graphique
noms_mois = ["jan", "fév", "mar", "avr", "mai", "juin", "juil", "août", "sep", "oct", "nov", "déc"]
fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(noms_mois, profils["25 molécules de l'hiver"], marker="o", color="#dd6b20", linewidth=2, label="25 molécules de l'hiver")
ax.plot(noms_mois, profils["autres molécules MITM"], marker="o", color="#2b6cb0", linewidth=2, label="autres molécules MITM")
ax.axhline(100 / 12, color="grey", linestyle="--")
ax.text(11.1, 100 / 12 + 0.2, "sans saison", color="grey", fontsize=9)
ax.set_ylabel("% des signalements de l'année")
ax.set_title(f"Les signalements selon le mois (moyenne 2019-2025, p = {p:.3g})")
ax.legend(frameon=False)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.text(0.01, 0.01, "Source : ANSM (signalements) - molécules MITM", fontsize=8, color="grey")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig("graphiques/09_saisonnalite.png", dpi=150)
plt.close(fig)
print("graphique 09 enregistré")

# 10  :  pour l'étape suivante (croiser avec la grippe semaine par semaine)
print("\n---- un document de la collection epidemies")
print(db["epidemies"].find_one())

# 11  : test : le profil des 25 molécules de l'hiver est il différent de celui des autres ?
from scipy.stats import chi2_contingency, spearmanr
tab = pd.crosstab(sig["hiver"], sig["mois"])
print("\nsignalements des 25 molécules de l'hiver :", tab.loc[True].sum())
print("test hiver contre autres (répartition par mois) : p =", chi2_contingency(tab)[1])
for groupe, nom in [(True, "hiver"), (False, "autres")]:
    nov_jan = tab.loc[groupe, [11, 12, 1]].sum() / tab.loc[groupe].sum()
    print(nom, ": part novembre à janvier =", round(nov_jan * 100, 1), "%")

# 12  : la grippe (sentinelles) et la bronchiolite (odisse) par mois, niveau france
# mêmes sources que pour le modèle
epi = pd.DataFrame(list(db["epidemies"].find(
    {"niveau": "france", "maladie": {"$in": ["grippe", "bronchiolite"]}},
    {"_id": 0, "source": 1, "maladie": 1, "age": 1, "date": 1, "valeur_principale": 1})))
epi = epi[((epi["maladie"] == "grippe") & (epi["source"] == "sentinelles"))
          | ((epi["maladie"] == "bronchiolite") & (epi["source"] == "odisse"))].copy()
print("\n---- semaines d'épidémies gardées")
print(epi.groupby(["source", "maladie", "age"]).size())
epi["mois_date"] = epi["date"].dt.to_period("M")
epi_mois = epi.groupby(["mois_date", "maladie"])["valeur_principale"].mean().unstack()

# 13  : la part des signalements de l'hiver chaque mois
# une part et pas un nombre : si toutes les déclarations augmentent, la part ne bouge pas
sig["mois_date"] = sig["date_declaration"].dt.to_period("M")
m = sig.groupby("mois_date").agg(total=("hiver", "size"), hiver=("hiver", "sum"))
m["part_hiver"] = m["hiver"] / m["total"]
m = m.join(epi_mois)

# 14 : corrélation avec un décalage de 0, 1 ou 2 mois
# est ce que les signalements suivent l'épidémie, et avec quel retard ?
print("\n---- part des signalements de l'hiver contre épidémie (spearman)")
for maladie in ["grippe", "bronchiolite"]:
    for decalage in [0, 1, 2]:
        x = m[maladie].shift(decalage)
        ok = x.notna() & m["part_hiver"].notna()
        r, p = spearmanr(x[ok], m.loc[ok, "part_hiver"])
        print(f"{maladie}, décalage {decalage} mois : r = {r:.2f}, p = {p:.4f}, n = {ok.sum()} mois")

# 15 : graphique : la part de l'hiver et la grippe dans le temps
fig, ax = plt.subplots(figsize=(12, 5))
x_dates = m.index.to_timestamp()
ax2 = ax.twinx()
ax2.fill_between(x_dates, m["grippe"].fillna(0), color="#a0aec0", alpha=0.4, step="mid")
ax2.set_ylabel("grippe (Sentinelles, pour 100 000)", color="grey")
ax2.spines["top"].set_visible(False)
ax.set_zorder(ax2.get_zorder() + 1)
ax.patch.set_visible(False)
ax.plot(x_dates, m["part_hiver"] * 100, color="#dd6b20", linewidth=2)
ax.set_ylabel("% des signalements MITM du mois\nqui concernent les 25 molécules de l'hiver")
ax.set_title("Part des molécules de l'hiver dans les signalements, et grippe, mois par mois")
ax.spines["top"].set_visible(False)
fig.text(0.01, 0.01, "Sources : ANSM (signalements), Sentinelles (grippe)", fontsize=8, color="grey")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig("graphiques/10_hiver_mois_grippe.png", dpi=150)
plt.close(fig)
print("graphique 10 enregistré")

# 16 : on ajoute poru export pour tableau (même format que export_tableau.py)
import os
os.makedirs("tableau", exist_ok=True)
def vers_tableau(df, nom):
    df.to_csv(f"tableau/{nom}.csv", sep=";", decimal=",", encoding="utf-8-sig", index=False)
    print("tableau/" + nom, ":", df.shape)

# profil par mois (hiver contre autres)
p = profils.copy()
p.insert(0, "mois", noms_mois)
vers_tableau(p, "saison_profil")
# la série mois par mois : part de l'hiver, grippe, bronchiolite
serie = m.reset_index()
serie["mois_date"] = serie["mois_date"].dt.to_timestamp()
vers_tableau(serie, "saison_mois")
# les corrélations selon le décalage
corr = []
for maladie in ["grippe", "bronchiolite"]:
    for decalage in [0, 1, 2]:
        x = m[maladie].shift(decalage)
        ok = x.notna() & m["part_hiver"].notna()
        r, p_val = spearmanr(x[ok], m.loc[ok, "part_hiver"])
        corr.append({"maladie": maladie, "decalage_mois": decalage, "r": r, "p": p_val})
vers_tableau(pd.DataFrame(corr), "saison_correlations")