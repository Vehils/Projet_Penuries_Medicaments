# clustering : quels types de molécules mitm existe t'il, et ont ils des risques différents ?
# on regroupe sur la structure seulement (pas les signalements)
# puis on regarde les signalements de chaque groupe : c'est une validation externe

# 1 : imports
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, adjusted_rand_score
from sklearn.decomposition import PCA

# on élargit l'affichage de pandas, sinon les tableaux trop larges sont coupés avec des ... dans la console
pd.set_option("display.width", 250)
# et on affiche toutes les colonnes (sinon pandas décide lui même combien il en montre)
pd.set_option("display.max_columns", None)

# 2 : une ligne par molécule mitm
t = pd.read_csv("table_variables.csv", sep=";", encoding="utf-8-sig")
mol = t[t["annee"] == 2024].set_index("cle").copy()
# ce qu'on regardera après : signalée au moins une fois, nb d'années signalées sur 2019-2025
mol["nb_annees_7"] = mol["nb_annees_signalee"] + mol["cible"]
mol["signalee"] = (mol["nb_annees_7"] > 0).astype(int)
mol["chronique"] = (mol["nb_annees_7"] == 7).astype(int)
# prix et volume : la médiane sur 2019-2024 (plus stable qu'une seule année)
mol["prix_median"] = t.groupby("cle")["prix_moyen_N"].median()
mol["boites_median"] = t.groupby("cle")["log_boites_N"].median()

# 3 : les variables de structure (en log, parce que très asymétriques)
X = pd.DataFrame(index=mol.index)
X["log_nb_medicaments"] = np.log1p(mol["nb_medicaments"])
X["log_nb_laboratoires"] = np.log1p(mol["nb_laboratoires"])
X["log_nb_generiques"] = np.log1p(mol["nb_groupes_generiques"])
X["vendu_en_ville"] = mol["vendu_en_ville"].astype(int)
X["log_prix"] = np.log1p(mol["prix_median"]).fillna(0)
X["log_boites"] = mol["boites_median"]
print("molécules :", len(X), "- variables :", X.columns.tolist())
# k-means travaille avec des distances -> toutes les variables à la même échelle
Xs = StandardScaler().fit_transform(X)

# 4 : combien de groupes ? silhouette pour k = 2 à 8 (plus c'est haut, mieux les groupes sont séparés)
print("\n---- choix du nombre de groupes")
scores = {}
for k in range(2, 9):
    km = KMeans(n_clusters=k, n_init=20, random_state=42).fit(Xs)
    scores[k] = silhouette_score(Xs, km.labels_)
    print("k =", k, "- silhouette =", round(scores[k], 3), "- inertie =", round(km.inertia_))
k = max(scores, key=scores.get)
print("k retenu (meilleure silhouette) :", k)

# 5 :  stabilité : 10 graines différentes, est ce qu'on retrouve les mêmes groupes ?
# indice de rand ajusté : 1 = exactement les mêmes groupes
ref = KMeans(n_clusters=k, n_init=20, random_state=42).fit(Xs).labels_
ari = [adjusted_rand_score(ref, KMeans(n_clusters=k, n_init=20, random_state=s).fit(Xs).labels_) for s in range(10)]
print("stabilité (rand ajusté sur 10 graines) : min =", round(min(ari), 3), "- moyenne =", round(np.mean(ari), 3))

# 6 : les groupes et leur profil
mol["groupe"] = ref
profil = mol.groupby("groupe").agg(nb_molecules=("signalee", "size"),
                                   medicaments_median=("nb_medicaments", "median"),
                                   laboratoires_median=("nb_laboratoires", "median"),
                                   generiques_median=("nb_groupes_generiques", "median"),
                                   part_ville=("vendu_en_ville", "mean"),
                                   prix_median=("prix_median", "median"),
                                   # la validation externe : les signalements
                                   part_signalee=("signalee", "mean"),
                                   annees_signalees=("nb_annees_7", "mean"),
                                   part_chronique=("chronique", "mean"))
print("\n---- profil des groupes")
print(profil.round(2).to_string())

# 7 :  la classe atc la plus fréquente et 3 exemples par groupe
for g in sorted(mol["groupe"].unique()):
    d = mol[mol["groupe"] == g]
    atc = d["atc1"].value_counts(normalize=True).head(3).round(2).to_dict()
    ex = d.sort_values("nb_medicaments_mitm", ascending=False).index[:5].tolist()
    print(f"\ngroupe {g} : classes {atc}\n  exemples : {ex}")

# 8 :  graphique : les molécules sur 2 axes (acp) colorées par groupe
acp = PCA(n_components=2).fit(Xs)
coords = acp.transform(Xs)
print("\nacp : part de l'information gardée sur 2 axes =", round(acp.explained_variance_ratio_.sum(), 3))
fig, ax = plt.subplots(figsize=(9, 6))
for g in sorted(mol["groupe"].unique()):
    m = mol["groupe"].values == g
    ax.scatter(coords[m, 0], coords[m, 1], s=12, alpha=0.6,
               label=f"groupe {g} ({m.sum()} mol., {profil.loc[g, 'part_signalee'] * 100:.0f} % signalées)")
ax.set_xlabel("axe 1")
ax.set_ylabel("axe 2")
ax.set_title(f"Types de molécules MITM (k-means, k = {k}), vus sur 2 axes")
ax.legend(frameon=False, fontsize=9)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.tight_layout()
fig.savefig("graphiques/14_clustering.png", dpi=150)
plt.close(fig)
print("graphique 14 enregistré")

# 9 :  on garde les groupes pour tableau
mol[["atc1", "groupe", "nb_medicaments", "nb_laboratoires", "signalee", "nb_annees_7", "chronique"]].to_csv(
    "clusters_molecules.csv", sep=";", encoding="utf-8-sig")
print("clusters_molecules.csv enregistré")



#test pour autre carte

from pymongo import MongoClient
from config import MDP_ATLAS
client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
print(db["consommation_region"].count_documents({}))
print(db["consommation_region"].find_one())

# 10 : on ajoute pour export pour tableau (même format que export_tableau.py)
import os
os.makedirs("tableau", exist_ok=True)
def vers_tableau(df, nom):
    df.to_csv(f"tableau/{nom}.csv", sep=";", decimal=",", encoding="utf-8-sig", index=False)
    print("tableau/" + nom, ":", df.shape)

# les coordonnées de l'acp pour le nuage de points
noms_groupes = {0: "hospitalières spécialisées", 1: "génériques de masse", 2: "spécialités de ville"}
acp_df = pd.DataFrame({"cle": mol.index, "axe_1": coords[:, 0], "axe_2": coords[:, 1],
                       "type_molecule": mol["groupe"].map(noms_groupes).values,
                       "signalee": mol["signalee"].values, "chronique": mol["chronique"].values})
vers_tableau(acp_df, "clusters_acp")
prof = profil.reset_index()
prof["type_molecule"] = prof["groupe"].map(noms_groupes)
vers_tableau(prof, "clusters_profil")
# le choix de k (silhouette)
vers_tableau(pd.DataFrame({"k": list(scores.keys()), "silhouette": list(scores.values())}), "clusters_silhouette")