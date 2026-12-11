# test de résistance du réseau des fabricants
# question : si un fabricant ou un pays ne livre plus, combien de molécules mitm n'ont plus aucun fabricant connu ?
# seulement les molécules mitm dont on connait les fabricants, certificats edqm valides

# 1 : connexion
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd
import matplotlib.pyplot as plt

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2 : on regarde la forme de fabricants_cep avant de calculer
print(db["fabricants_cep"].find_one())
fab = pd.DataFrame(list(db["fabricants_cep"].find({}, {"_id": 0})))
print("colonnes :", fab.columns.tolist())
print(fab["statut"].value_counts())

# 3 :  les liens molécule - fabricant, certificats valides, molécules mitm
ind = pd.DataFrame(list(db["indicateurs_molecules"].find(
    {"mitm": True, "fabricants_connus": True}, {"_id": 0, "cle": 1, "nb_medicaments_mitm": 1})))
liens = fab[(fab["statut"] == "Valid") & fab["cle_molecule"].isin(ind["cle"])]
liens = liens[["cle_molecule", "fabricant", "pays"]].drop_duplicates()
nb_fab = liens.groupby("cle_molecule")["fabricant"].nunique()
print("\nmolécules mitm :", len(nb_fab), "- fabricants :", liens["fabricant"].nunique())
print("molécules avec un seul fabricant :", (nb_fab == 1).sum())

# 4 : criticité simple : pour chaque fabricant, somme de 1 / nb de fabricants de ses molécules
# un fabricant seul sur une molécule compte 1, un fabricant parmi 10 compte 0.1
liens["poids"] = 1 / liens["cle_molecule"].map(nb_fab)
crit = liens.groupby("fabricant").agg(pays=("pays", "first"),
                                      nb_molecules=("cle_molecule", "nunique"),
                                      criticite=("poids", "sum")).sort_values("criticite", ascending=False)
print("\n---- les 10 fabricants les plus critiques")
print(crit.head(10).round(2).to_string())

# 5 :  un scénario = une liste de fabricants qui ne livrent plus
med = ind.set_index("cle")["nb_medicaments_mitm"]


def scenario(nom, retirer):
    reste = liens[~liens["fabricant"].isin(retirer)].groupby("cle_molecule")["fabricant"].nunique()
    reste = reste.reindex(nb_fab.index, fill_value=0)
    sans = reste == 0
    moitie = reste <= nb_fab / 2
    return {"scénario": nom,
            "molécules sans fabricant": int(sans.sum()),
            "molécules qui perdent au moins la moitié": int(moitie.sum()),
            "médicaments mitm touchés (sans fabricant)": int(med[sans[sans].index].sum())}, sans


pays = lambda codes: liens.loc[liens["pays"].isin(codes), "fabricant"].unique()
scenarios = [("le fabricant le plus critique", crit.index[:1]),
             ("les 3 plus critiques", crit.index[:3]),
             ("les 10 plus critiques", crit.index[:10]),
             ("l'Inde", pays(["IN"])),
             ("la Chine", pays(["CN"])),
             ("la Chine et l'Inde", pays(["CN", "IN"]))]
res = []
sans_par_scenario = {}
for nom, retirer in scenarios:
    r, sans = scenario(nom, retirer)
    res.append(r)
    sans_par_scenario[nom] = sans
res = pd.DataFrame(res).set_index("scénario")
print("\n---- résultats sur", len(nb_fab), "molécules mitm")
print(res.to_string())

# 6: quelles molécules n'ont plus de fabricant sans la chine et l'inde ? (les plus utilisées d'abord)
s = sans_par_scenario["la Chine et l'Inde"]
liste = med[s[s].index].sort_values(ascending=False)
print("\n---- sans la Chine et l'Inde, plus aucun fabricant connu (top 15 par nb de médicaments mitm)")
print(liste.head(15).to_string())

# 7: nos deux exemples
for mol in ["amoxicilline", "enoxaparine sodique", "enoxaparine"]:
    if mol in nb_fab.index:
        print("\n", mol, ":", nb_fab[mol], "fabricants -",
              {nom: bool(sans_par_scenario[nom][mol]) for nom, _ in scenarios})

# 8: graphique
fig, ax = plt.subplots(figsize=(10, 5))
y = range(len(res))
ax.barh([i + 0.2 for i in y], res["molécules qui perdent au moins la moitié"], height=0.4, color="#a0aec0", label="perdent au moins la moitié de leurs fabricants")
ax.barh([i - 0.2 for i in y], res["molécules sans fabricant"], height=0.4, color="#c53030", label="n'ont plus aucun fabricant connu")
ax.set_yticks(list(y))
ax.set_yticklabels([f"sans {n}" for n in res.index])
ax.invert_yaxis()
ax.set_xlabel(f"nombre de molécules MITM (sur {len(nb_fab)} à fabricants connus)")
ax.set_title("Test de résistance : si ces fabricants ne livrent plus")
ax.legend(frameon=False, loc="lower right")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.text(0.01, 0.01, "Source : EDQM (certificats CEP valides), BDPM, liste MITM", fontsize=8, color="grey")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig("graphiques/11_test_resistance.png", dpi=150)
plt.close(fig)
print("graphique 11 enregistré")

# 9 : ona joujrte pour xport pour tableau (même format que export_tableau.py)
import os
os.makedirs("tableau", exist_ok=True)
def vers_tableau(df, nom):
    df.to_csv(f"tableau/{nom}.csv", sep=";", decimal=",", encoding="utf-8-sig", index=False)
    print("tableau/" + nom, ":", df.shape)

vers_tableau(res.reset_index(), "resistance_scenarios")
vers_tableau(crit.head(20).reset_index(), "resistance_fabricants_critiques")
vers_tableau(liste.rename("nb_medicaments_mitm").reset_index(), "resistance_sans_chine_inde")