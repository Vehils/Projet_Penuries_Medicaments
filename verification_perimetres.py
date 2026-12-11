# avant de modifier la collection medicaments, on vérifie 3 choses avec des agrégations :
#   A les types de procédure d'AMM -> pour repérer l'homéopathie (à exclure du périmètre)
#   B  qui sont les 1225 médicaments au circuit "inconnu" (sans boite) ?
#   C  pourquoi 659 statuts actuels pour 725 signalements ? (CIS en double ? CIS absents ?)

from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]


def afficher(titre, resultats):
    """petite fonction pour afficher les résultats d'une agrégation proprement"""
    print(f"\n--- {titre} ---")
    for doc in resultats:
        print(doc["n"], "|", doc["_id"])


# -------- A. les types de procédure d'AMM ---------
# on compte les médicaments par type de procédure, du plus fréquent au moins fréquent
afficher("A. types de procédure (spécialités)", db["specialites"].aggregate([
    {"$group": {"_id": "$type_procedure_amm", "n": {"$sum": 1}}},
    {"$sort": {"n": -1}},
]))


# -------- B. les médicaments au circuit "inconnu" --------
# on part de medicaments (circuit inconnu), on va rechercher leur type de procédure dans specialites
inconnus = [
    {"$match": {"circuit": "inconnu"}},
    {"$lookup": {"from": "specialites", "localField": "cis", "foreignField": "cis", "as": "spe"}},
    {"$addFields": {"procedure": {"$first": "$spe.type_procedure_amm"}}},
]
afficher("B1. circuit inconnu : par type de procédure",
         db["medicaments"].aggregate(inconnus + [{"$group": {"_id": "$procedure", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}]))
afficher("B2. circuit inconnu : les 10 laboratoires les plus présents",
         db["medicaments"].aggregate(inconnus + [{"$group": {"_id": "$titulaire", "n": {"$sum": 1}}},
                                                 {"$sort": {"n": -1}}, {"$limit": 10}]))
afficher("B3. circuit inconnu : les 10 formes les plus présentes",
         db["medicaments"].aggregate(inconnus + [{"$group": {"_id": "$forme", "n": {"$sum": 1}}},
                                                 {"$sort": {"n": -1}}, {"$limit": 10}]))


# ------- C. les statuts actuels --------
ruptures = db["ruptures"]
print("\n--- C. ruptures ---")
print("Lignes :", ruptures.count_documents({}))
print("CIS différents :", len(ruptures.distinct("cis")))

# les CIS qui reviennent plusieurs fois, avec leurs statuts
doublons = list(ruptures.aggregate([
    {"$group": {"_id": "$cis", "n": {"$sum": 1}, "statuts": {"$push": "$libelle_statut"}}},
    {"$match": {"n": {"$gt": 1}}},
    {"$sort": {"n": -1}},
]))
print("CIS présents plusieurs fois :", len(doublons))
for d in doublons[:8]:
    print("  ", d["_id"], d["n"], "fois :", d["statuts"])

# les CIS des ruptures qui n'existent pas dans les spécialités
cis_spe = set(db["specialites"].distinct("cis"))
absents = [c for c in ruptures.distinct("cis") if c not in cis_spe]
print("CIS des ruptures absents des spécialités :", len(absents))

client.close()