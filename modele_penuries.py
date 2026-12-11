# modèles :  est ce qu'on peut anticiper les signalements de l'année suivante ?
# entrainement sur N = 2019 à 2023 (cibles 2020-2024), test sur N = 2024 (cible 2025)
# on compare toujours à la règle simple : signalée en N -> signalée en N+1

# installer avant dans le terminal cikit-learn

# 1 :  imports
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, roc_auc_score, recall_score, precision_score


# 2 : la table
t = pd.read_csv("table_variables.csv", sep=";", encoding="utf-8-sig")


#Modele A?

# 3  : on prépare les variables (décisions du 08/12)
# X = pd.DataFrame(index=t.index)
# X["annee"] = t["annee"]
# X["signale_N"] = t["signale_N"]
# X["log_nb_sig_N"] = np.log1p(t["nb_sig_N"])
# X["nb_annees_signalee"] = t["nb_annees_signalee"]
# X["log_nb_medicaments"] = np.log1p(t["nb_medicaments"])
# X["log_nb_laboratoires"] = np.log1p(t["nb_laboratoires"])
# X["log_nb_generiques"] = np.log1p(t["nb_groupes_generiques"])
# X["fabricants_connus"] = t["fabricants_connus"].astype(int)
# X["vendu_en_ville"] = t["vendu_en_ville"].astype(int)
# X["log_boites_N"] = t["log_boites_N"]
# # evol_boites va de -11 à +15 -> on plafonne à -3 / +3
# X["evol_boites"] = t["evol_boites"].clip(-3, 3)
# # prix vide si pas vendu en ville -> on met 0, et vendu_en_ville dit pourquoi
# X["log_prix"] = np.log1p(t["prix_moyen_N"]).fillna(0)
# X["grippe_x_lien"] = t["grippe_x_lien"]
# # la classe atc en colonnes (une colonne par lettre)
# X = X.join(pd.get_dummies(t["atc1"], prefix="atc", dtype=int))
# y = t["cible"]
# print("variables :", X.shape[1], "- valeurs manquantes :", X.isna().sum().sum())

# 3 : on prépare les variables
# dans une fonction, pour préparer pareil les années connues et 2025 (pour prédire 2026)
def preparer(d):
    X = pd.DataFrame(index=d.index)
    X["annee"] = d["annee"]
    X["signale_N"] = d["signale_N"]
    X["log_nb_sig_N"] = np.log1p(d["nb_sig_N"])
    X["nb_annees_signalee"] = d["nb_annees_signalee"]
    X["log_nb_medicaments"] = np.log1p(d["nb_medicaments"])
    X["log_nb_laboratoires"] = np.log1p(d["nb_laboratoires"])
    X["log_nb_generiques"] = np.log1p(d["nb_groupes_generiques"])
    X["fabricants_connus"] = d["fabricants_connus"].astype(int)
    X["vendu_en_ville"] = d["vendu_en_ville"].astype(int)
    X["log_boites_N"] = d["log_boites_N"]
    # evol_boites va de -11 à +15 -> on plafonne à -3 / +3
    X["evol_boites"] = d["evol_boites"].clip(-3, 3)
    # prix vide si pas vendu en ville -> on met 0, et vendu_en_ville dit pourquoi
    X["log_prix"] = np.log1p(d["prix_moyen_N"]).fillna(0)
    X["grippe_x_lien"] = d["grippe_x_lien"]
    # la classe atc en colonnes (une colonne par lettre)
    X = X.join(pd.get_dummies(d["atc1"], prefix="atc", dtype=int))
    return X


X = preparer(t)
y = t["cible"]
print("variables :", X.shape[1], "- valeurs manquantes :", X.isna().sum().sum())
# 4 : découpage dans le temps (pas au hasard : on ne doit pas apprendre avec le futur)
train = t["annee"] <= 2023
test = t["annee"] == 2024
print("entrainement :", train.sum(), "lignes - test :", test.sum(), "lignes")

# les nouvelles pénuries possibles dans le test : pas signalées en 2024
nouv = test & (t["signale_N"] == 0)
print("test pas signalées en 2024 :", nouv.sum(), "dont signalées en 2025 :", int(y[nouv].sum()))


# 5: une fonction pour évaluer tous les modèles de la même façon
def evaluer(nom, proba, decision):
    res = {"modèle": nom,
           "accuracy": accuracy_score(y[test], decision[test]),
           "auc": roc_auc_score(y[test], proba[test]),
           "rappel (pénuries trouvées)": recall_score(y[test], decision[test]),
           "précision": precision_score(y[test], decision[test])}
    # nouvelles pénuries : parmi les non signalées, on garde les 20 % jugées les plus à risque
    # et on regarde quelle part des vraies nouvelles pénuries on retrouve dedans (au hasard : 20 %)
    p_nouv = proba[nouv]
    top = p_nouv.rank(ascending=False, method="first") <= len(p_nouv) * 0.2
    res["auc nouvelles"] = roc_auc_score(y[nouv], p_nouv) if p_nouv.nunique() > 1 else 0.5
    res["nouvelles dans le top 20 %"] = y[nouv][top].sum() / y[nouv].sum()
    return res


# 6: la règle simple (la référence)
regle = t["signale_N"].astype(float)
resultats = [evaluer("règle simple", regle, regle.astype(int))]

# 7:  régression logistique (on met les variables à la même échelle avant)
logit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
logit.fit(X[train], y[train])
p_logit = pd.Series(logit.predict_proba(X)[:, 1], index=t.index)
resultats.append(evaluer("régression logistique", p_logit, (p_logit >= 0.5).astype(int)))

# 8: random forest
# min_samples_leaf=20 : au moins 20 lignes par feuille, pour ne pas apprendre par coeur
rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=20, random_state=42, n_jobs=-1)
rf.fit(X[train], y[train])
p_rf = pd.Series(rf.predict_proba(X)[:, 1], index=t.index)
resultats.append(evaluer("random forest", p_rf, (p_rf >= 0.5).astype(int)))

# 9:  le tableau de comparaison
print("\n---- modèle A : test sur 2025")
print(pd.DataFrame(resultats).set_index("modèle").round(3).T.to_string())

# 10 : ce qui compte pour chaque modèle
coef = pd.Series(logit[-1].coef_[0], index=X.columns).sort_values()
print("\n---- logistique : coefficients (variables à la même échelle)")
print(coef.round(3).to_string())
imp = pd.Series(rf.feature_importances_, index=X.columns).sort_values(ascending=False)
print("\n---- random forest : importance des variables (top 15)")
print(imp.head(15).round(3).to_string())


#Modèle B

#les 537 molécules dont on connait les fabricants
# pour comparer juste, on compare sur les mêmes lignes :
# sans fabricants (variables de A) contre avec fabricants (A + variables fabricants)

sous = t["fabricants_connus"] == True
XB = X.drop(columns="fabricants_connus").copy()   # toujours 1 ici, ne sert à rien
cols_sans = list(XB.columns)
XB["log_nb_fabricants"] = np.log1p(t["nb_fabricants"])
XB["log_nb_fabricants_cn_in"] = np.log1p(t["nb_fabricants_cn_in"])
XB["log_nb_pays"] = np.log1p(t["nb_pays"])
XB["part_cn_in"] = t["part_cn_in"]
XB["pagerank_fab_max"] = t["pagerank_fab_max"]
XB["taille_communaute"] = t["taille_communaute"]
XB["nb_mitm_communaute"] = t["nb_mitm_communaute"]
cols_avec = list(XB.columns)

trB = train & sous
teB = test & sous
nvB = nouv & sous
print("\n---- modèle B : entrainement :", trB.sum(), "- test :", teB.sum(),
      "- nouvelles pénuries possibles :", nvB.sum(), "dont réelles :", int(y[nvB].sum()))


def evaluer_B(nom, proba, decision):
    return {"modèle": nom,
            "accuracy": accuracy_score(y[teB], decision[teB]),
            "auc": roc_auc_score(y[teB], proba[teB]),
            "auc nouvelles": roc_auc_score(y[nvB], proba[nvB]) if proba[nvB].nunique() > 1 else 0.5}


resB = [evaluer_B("règle simple", regle, regle.astype(int))]
for nom_cols, cols in [("sans fabricants", cols_sans), ("avec fabricants", cols_avec)]:
    for nom_mod, mod in [("logistique", make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))),
                         ("random forest", RandomForestClassifier(n_estimators=300, min_samples_leaf=20,
                                                                  random_state=42, n_jobs=-1))]:
        mod.fit(XB.loc[trB, cols], y[trB])
        # on prédit seulement sur les 537 molécules (ailleurs les variables fabricants sont vides)
        p = pd.Series(mod.predict_proba(XB.loc[sous, cols])[:, 1], index=t.index[sous]).reindex(t.index)
        resB.append(evaluer_B(f"{nom_mod} {nom_cols}", p, (p >= 0.5).astype(int)))
        if nom_mod == "random forest" and nom_cols == "avec fabricants":
            impB = pd.Series(mod.feature_importances_, index=cols).sort_values(ascending=False)

print(pd.DataFrame(resB).set_index("modèle").round(3).T.to_string())
print("\n---- modèle B avec fabricants : importance des variables (top 12)")
print(impB.head(12).round(3).to_string())

# 12  : on garde les prédictions de 2025 (pour flask et tableau)
pred = t.loc[test, ["cle", "atc1", "signale_N", "cible"]].copy()
pred["risque_logistique"] = p_logit[test].round(3)
pred["risque_rf"] = p_rf[test].round(3)
pred.to_csv("predictions_2025.csv", sep=";", index=False, encoding="utf-8-sig")
print("\npredictions_2025.csv :", pred.shape)

# 13  : graphiques pour les diapos
import matplotlib.pyplot as plt
resA = pd.DataFrame(resultats).set_index("modèle")
fig, axes = plt.subplots(1, 2, figsize=(12, 5))
couleurs = ["#a0aec0", "#2b6cb0", "#2b6cb0"]
axes[0].bar(resA.index, resA["auc"], color=couleurs)
axes[0].set_ylim(0.5, 1)
axes[0].set_title("AUC sur 2025 (classer les molécules par risque)")
axes[1].bar(resA.index, resA["nouvelles dans le top 20 %"] * 100, color=couleurs)
axes[1].axhline(20, color="grey", linestyle="--")
axes[1].text(2.4, 21, "hasard", color="grey", fontsize=9)
axes[1].set_title("Nouvelles pénuries trouvées dans le top 20 % (%)")
for ax in axes:
    ax.tick_params(axis="x", labelsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
fig.text(0.01, 0.01, "Entrainement 2019-2023, test 2025 - molécules MITM (1296)", fontsize=8, color="grey")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig("graphiques/07_modeles.png", dpi=150)
plt.close(fig)

fig, ax = plt.subplots(figsize=(9, 6))
imp.head(10).sort_values().plot.barh(ax=ax, color="#2b6cb0")
ax.set_title("Random forest : les 10 variables les plus importantes")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.tight_layout()
fig.savefig("graphiques/08_importance_variables.png", dpi=150)
plt.close(fig)
print("graphiques 07 et 08 enregistrés")

# 14 : ajout export pour tableau (même format que export_tableau.py)
import os
os.makedirs("tableau", exist_ok=True)
def vers_tableau(df, nom):
    df.to_csv(f"tableau/{nom}.csv", sep=";", decimal=",", encoding="utf-8-sig", index=False)
    print("tableau/" + nom, ":", df.shape)

# format long (modèle, indicateur, valeur) : plus simple à glisser dans tableau
vers_tableau(resA.reset_index().melt(id_vars="modèle", var_name="indicateur", value_name="valeur"), "modeles_A")
vers_tableau(pd.DataFrame(resB).melt(id_vars="modèle", var_name="indicateur", value_name="valeur"), "modeles_B")
vers_tableau(imp.rename("importance").reset_index().rename(columns={"index": "variable"}), "importance_A")
vers_tableau(impB.rename("importance").reset_index().rename(columns={"index": "variable"}), "importance_B")

# 15 : validation glissante : on refait l'évaluation sur plusieurs années de test
# pour chaque année N testée : on entraine sur les années avant N, on teste sur N (cible N+1)
# si les scores restent stables, le modèle n'a pas juste eu de la chance sur 2025
gliss = []
for an_test in range(2021, 2025):
    tr = t["annee"] < an_test
    te = t["annee"] == an_test
    nv = te & (t["signale_N"] == 0)
    for nom, mod in [("logistique", make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))),
                     ("random forest", RandomForestClassifier(n_estimators=300, min_samples_leaf=20,
                                                              random_state=42, n_jobs=-1))]:
        mod.fit(X[tr], y[tr])
        p = pd.Series(mod.predict_proba(X)[:, 1], index=t.index)
        top = p[nv].rank(ascending=False, method="first") <= nv.sum() * 0.2
        gliss.append({"annee_cible": an_test + 1, "modele": nom,
                      "auc": roc_auc_score(y[te], p[te]),
                      "auc_regle_simple": roc_auc_score(y[te], t.loc[te, "signale_N"]),
                      "nouvelles_top_20": y[nv][top].sum() / y[nv].sum()})
gliss = pd.DataFrame(gliss)
print("\n---- validation glissante")
print(gliss.round(3).to_string())
vers_tableau(gliss, "modeles_validation_glissante")

# 16 : prédire 2026
# on réentraine sur toutes les années connues (N = 2019 à 2024), puis on applique aux lignes N = 2025
t25 = pd.read_csv("table_variables_2025.csv", sep=";", encoding="utf-8-sig")
# mêmes colonnes et même ordre qu'à l'entrainement (une classe atc absente -> colonne à 0)
X25 = preparer(t25).reindex(columns=X.columns, fill_value=0)
final_logit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(X, y)
final_rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=20, random_state=42, n_jobs=-1).fit(X, y)

r26 = t25[["cle", "atc1", "signale_N", "nb_annees_signalee", "nb_medicaments_mitm"]].rename(
    columns={"signale_N": "signalee_2025", "nb_annees_signalee": "annees_signalees_2019_2025"})
r26["risque_2026"] = final_logit.predict_proba(X25)[:, 1].round(3)
r26["risque_2026_rf"] = final_rf.predict_proba(X25)[:, 1].round(3)
print("\naccord logistique / random forest (spearman) :",
      round(r26["risque_2026"].corr(r26["risque_2026_rf"], method="spearman"), 3))
# niveau par rang : les 20 % les plus à risque = élevé, les 30 % suivants = moyen, le reste = faible
r26["niveau"] = pd.qcut(r26["risque_2026"].rank(method="first"), [0, 0.5, 0.8, 1],
                        labels=["faible", "moyen", "élevé"])

# 17 : les raisons du score (logistique)
# contribution d'une variable = son coefficient x sa valeur mise à l'échelle
# on garde les 3 contributions positives les plus fortes ; à prendre comme une indication
# (les variables liées entre elles se partagent l'effet)
noms_lisibles = {"log_nb_sig_N": "beaucoup de signalements en 2025", "signale_N": "signalée en 2025",
                 "nb_annees_signalee": "déjà signalée plusieurs années", "log_nb_medicaments": "beaucoup de médicaments",
                 "log_nb_laboratoires": "beaucoup de laboratoires", "log_nb_generiques": "génériques",
                 "fabricants_connus": "fabricants connus", "vendu_en_ville": "vendue en ville",
                 "log_boites_N": "forte consommation en ville", "evol_boites": "hausse de la demande",
                 "log_prix": "prix", "grippe_x_lien": "molécule de l'hiver après un hiver fort"}
z = final_logit[0].transform(X25)
contrib = pd.DataFrame(z * final_logit[-1].coef_[0], columns=X.columns, index=t25.index)
# l'année est la même pour toutes les molécules, ce n'est pas une raison propre à une molécule
contrib = contrib.drop(columns="annee")


def raisons(ligne):
    top = ligne[ligne > 0].sort_values(ascending=False).head(3)
    return ", ".join(noms_lisibles.get(v, "classe " + v.replace("atc_", "")) for v in top.index)


r26["raisons"] = contrib.apply(raisons, axis=1)

print("\n---- niveaux de risque 2026")
print(r26["niveau"].value_counts())
print("\n---- les 20 molécules les plus à risque en 2026")
print(r26.sort_values("risque_2026", ascending=False).head(20)[
          ["cle", "atc1", "signalee_2025", "risque_2026", "raisons"]].to_string(index=False))
print("\n---- nouvelles pénuries possibles : pas signalées en 2025, les plus à risque en 2026")
print(r26[r26["signalee_2025"] == 0].sort_values("risque_2026", ascending=False).head(15)[
          ["cle", "atc1", "annees_signalees_2019_2025", "risque_2026", "raisons"]].to_string(index=False))

r26.to_csv("risque_2026.csv", sep=";", index=False, encoding="utf-8-sig")
vers_tableau(r26, "risque_2026")