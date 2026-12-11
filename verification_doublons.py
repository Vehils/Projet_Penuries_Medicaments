
# on regarde les 269 doublons de signalements_ansm (même date, même CIP, même nom)
# but : savoir si ce sont des vraies erreurs ou des déclarations différentes le même jour

from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
collection = client["penuries_medicaments"]["signalements_ansm"]

# pipeline d'agrégation :
# 1 : on garde seulement les lignes qui ont un CIP (2022-2025)
# 2:on regroupe par date + CIP + nom, et on compte combien de fois ça revient
# 3 :on garde seulement les groupes qui reviennent plus d'une fois = les doublons
# 4 : on trie du plus répété au moins répété
pipeline = [
    {"$match": {"cip13": {"$ne": None}}},
    {"$group": {
        "_id": {"date": "$date_declaration", "cip13": "$cip13", "nom": "$nom"},
        "nombre": {"$sum": 1},
        "labos": {"$addToSet": "$laboratoire"},      # addToSet : la liste des labos, sans répétition
        "sources": {"$addToSet": "$source"},         # dans quel(s) fichier(s) on les trouve
    }},
    {"$match": {"nombre": {"$gt": 1}}},              # $gt = plus grand que (greater than)
    {"$sort": {"nombre": -1}},
]

doublons = list(collection.aggregate(pipeline))
print("Groupes en double :", len(doublons))

# on affiche les 10 premiers pour voir à quoi ça ressemble
for d in doublons[:10]:
    print(d["nombre"], "fois |", d["_id"]["date"].strftime("%d/%m/%Y"), "|",
          d["_id"]["nom"][:50], "|", d["labos"], "|", d["sources"])

client.close()

#donc pas de vrais doublons 2019/2021 pas de code CIP : les labos font des signalement par type de boite
# et par type de conditionnement, donc plusieurs signalements le même jour pour le même médicament
# dans Atlas on comptera les couples [CIS, date] différents

