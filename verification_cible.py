# vérification de la cible avant la table de variables
# cible =  au moins un signalement de la molécule l'année N+1
# si presque toutes les molécules MITM sont signalées chaque année, la cible ne distingue rien

# 1 : connexion
from pymongo import MongoClient
from config import MDP_ATLAS
import pandas as pd

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2 :les molécules mitm
mitm = {d["cle"] for d in db["indicateurs_molecules"].find({"mitm": True}, {"cle": 1})}
print("molécules mitm :", len(mitm))

# 3 : les signalements rattachés à une molécule
sig = pd.DataFrame(list(db["signalements_ansm"].find(
    {"rattache_molecule": True},
    {"cles_molecule": 1, "date_declaration": 1, "annee_fichier": 1})))
sig["annee"] = sig["date_declaration"].dt.year

# on vérifie que l'année de la date = l'année du fichier
print("date et fichier pas la même année :", (sig["annee"] != sig["annee_fichier"]).sum())

# 4 : un signalement peut avoir plusieurs molécules -> une ligne par molécule
sig = sig.explode("cles_molecule")
sig_mitm = sig[sig["cles_molecule"].isin(mitm)]

# 5 : par année : combien de molécules MITM ont au moins un signalement
par_annee = sig_mitm.groupby("annee")["cles_molecule"].nunique()
print("\n---- molécules mitm signalées par année")
print(pd.DataFrame({"nb": par_annee, "part": (par_annee / len(mitm)).round(3)}))

# 6: combien de signalements par molécule et par année
# pour voir si "au moins 1" est trop facile et s'il faut un seuil plus haut
nb = sig_mitm.groupby(["cles_molecule", "annee"]).size()
print("\n---- signalements par molécule signalée")
print(nb.describe().round(1))
print("\n---- molécules avec 3 signalements ou plus, par année")
print(nb[nb >= 3].groupby(level="annee").size())