# inspection: comment rapprocher la dci des signalements 2019-2021 des substances de la bdpm ?
# les signalements 2019-2021 n'ont pas de cip13, donc pas de cis donc pas de rattachement possible,
# mais ils ont la dci (le nom de la molécule) : on regarde à quoi elle ressemble des deux cotés et encore une fois on croise les doigts pour que ça colle

from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 1 : coté signalements : quelques dci des années sans cis
print("---- dci des signalements 2019-2021 ----")
for s in db["signalements_ansm"].find({"annee_fichier": {"$in": [2019, 2020, 2021]}},
                                       {"_id": 0, "annee_fichier": 1, "dci": 1, "dci_liste": 1}).limit(15):
    print(s)

# combien de dci différentes à rattacher
dci_diff = db["signalements_ansm"].distinct("dci", {"annee_fichier": {"$in": [2019, 2020, 2021]}})
print("\nnombre de dci différentes en 2019-2021 :", len(dci_diff))

# 2  :coté bdpm : à quoi ressemble une composition, et les substances dans medicaments
print("\n---- un document compositions ----")
print(db["compositions"].find_one({}, {"_id": 0}))

print("\n---- les substances d'un médicament ----")
print(db["medicaments"].find_one({"substances.0": {"$exists": True}}, {"_id": 0, "cis": 1, "substances": 1}))

client.close()