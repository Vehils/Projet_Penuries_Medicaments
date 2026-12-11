# on enregistre la clé de molécule dans mongo
# on a validé la clé (taux 93-96 % en 2019-2021, verification des atc5 ok)
# maintenant on l'écrit dans les documents pour ne plus avoir à la recalculer
# signalements_ansm : cles_molecule + rattache_molecule (vrai/faux)
# medicaments : cles_molecule (à partir des substances actives)
# l'unité du modèle sera la clé de molécule (pas l'atc5 qui change avec le temps)

from pymongo import MongoClient, UpdateOne
from config import MDP_ATLAS
from test_rattachement_dci import cle_molecule, cles_bdpm   # meme fonction + les clés de la bdpm

#on relance une nouvelle fois suite aux modifs sels pour rattachement DCI en rapport avec EDQM

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 1 signalements : on prépare toutes les modifs dans une liste puis on envoie en paquets (bulk_write)
operations = []
for s in db["signalements_ansm"].find({}, {"dci_liste": 1}):
    cles = [cle_molecule(d) for d in (s.get("dci_liste") or [])]
    cles = [c for c in cles if c]                          # on enleve les vides
    rattache = len(cles) > 0 and all(c in cles_bdpm for c in cles)
    operations.append(UpdateOne({"_id": s["_id"]},
                                {"$set": {"cles_molecule": cles, "rattache_molecule": rattache}}))
resultat = db["signalements_ansm"].bulk_write(operations)
print("\nsignalements mis à jour :", resultat.modified_count, "sur", len(operations))

# 2 medicaments : les clés de ses substances actives (SA)
# si un médicament n'a pas de SA notée, on prend toutes ses substances
operations = []
for m in db["medicaments"].find({}, {"substances": 1}):
    subs = m.get("substances") or []
    noms = [x["nom"] for x in subs if x.get("nature") == "SA"] or [x["nom"] for x in subs]
    cles = sorted({cle_molecule(n) for n in noms if n} - {None})
    operations.append(UpdateOne({"_id": m["_id"]}, {"$set": {"cles_molecule": cles}}))
resultat = db["medicaments"].bulk_write(operations)
print("medicaments mis à jour :", resultat.modified_count, "sur", len(operations))

# 3 des index sur la clé : pour que les recherches par molécule soient rapides ensuite
db["signalements_ansm"].create_index("cles_molecule")
db["medicaments"].create_index("cles_molecule")

# 4 verification : le taux par année doit etre le meme que dans le test
print("\n---- verification dans mongo : signalements rattachés par année ----")
for r in db["signalements_ansm"].aggregate([
        {"$group": {"_id": "$annee_fichier",
                    "total": {"$sum": 1},
                    "rattaches": {"$sum": {"$cond": ["$rattache_molecule", 1, 0]}}}},
        {"$sort": {"_id": 1}}]):
    print(r["_id"], "|", r["rattaches"], "/", r["total"], "|", round(100 * r["rattaches"] / r["total"], 1), "%")

sans_cle = db["medicaments"].count_documents({"cles_molecule": []})
print("\nmedicaments sans clé :", sans_cle)

# 5 un exemple : le doliprane
doli = db["medicaments"].find_one({"cis": {"$in": ["66567738", 66567738]}}, {"denomination": 1, "cles_molecule": 1})
print("exemple :", doli)

client.close()