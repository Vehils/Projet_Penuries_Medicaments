# -verif : combien de signalements ansm ont retrouvé leur cis, par année ?
# 2021 n'a pas de colonne CIP dans le fichier ansm, juste le nom de la spécialité
# donc on vérifie si le rattachement est aussi bon que les autres années

from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
signalements = client["penuries_medicaments"]["signalements_ansm"]

# 1- on regarde les champs d'un document (pour être ok des noms)
print("---- champs ----")
for cle, valeur in signalements.find_one().items():
    print(cle, ":", str(valeur)[:60])

# 2- noms des champs à vérifier avec la sortie du 1- (on change ici si besoin)
CHAMP_ANNEE = "annee_fichier"
CHAMP_CIS = "cis"

# 3- par année : nombre total de signalements, et combien ont un cis
resultat = signalements.aggregate([
    {"$group": {
        "_id": f"${CHAMP_ANNEE}",
        "total": {"$sum": 1},
        # ifNull : si le cis est vide ou absent on compte 0, sinon 1
        "avec_cis": {"$sum": {"$cond": [{"$ifNull": [f"${CHAMP_CIS}", False]}, 1, 0]}}
    }},
    {"$sort": {"_id": 1}}
])

print("\n---- rattachement au cis par année ----")
for r in resultat:
    pourcentage = round(100 * r["avec_cis"] / r["total"], 1)
    print(r["_id"], "| total :", r["total"], "| avec cis :", r["avec_cis"], "|", pourcentage, "%")


client.close()

# pb pas de CIP13 2019/2018 donc pas possible de rattacher au cis, mais 2020/2021/2022/2023 ok
# donc il va falloir relier DCI des sinalements ou codes ATC5 , puis verifier le taux de rattachement comme précédemment