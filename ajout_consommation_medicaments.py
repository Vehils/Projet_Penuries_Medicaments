# ---- ajout de la consommation open medic dans medicaments ,
# open medic est par boite (cip13), medicaments est par cis
# donc on passe par presentations pour faire cip13 -> cis
# puis on additionne les boites de toutes les presentations d'un meme cis, par année
# (les 23 lignes avec des boites negatives sont dedans : ce sont des corrections de remboursement, on les garde)

from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 0- on regarde les champs des deux cotés, pour être sure des noms et des types
# (si cip13 est un texte d'un coté et un nombre de l'autre, le lookup ne trouvera rien)
print(db["presentations"].find_one({}, {"_id": 0, "cis": 1, "cip13": 1}))
print(db["consommation"].find_one({}, {"_id": 0, "cip13": 1, "annee": 1, "boites": 1}))

# 1- un index sur cip13 dans presentations, sinon le lookup est trés lent (100 000 docs)
db["presentations"].create_index("cip13")

# 2- consommation par cis et par année -> dans une collection à part consommation_par_cis
pipeline = [
    # 2a- on retrouve la presentation (et donc le cis) de chaque boite
    {"$lookup": {"from": "presentations", "localField": "cip13",
                 "foreignField": "cip13", "as": "pres"}},
    # 2b- on garde celles qu'on a retrouvé (les autres = boites arretées, on les compte au 4-)
    {"$match": {"pres": {"$ne": []}}},
    {"$set": {"cis": {"$first": "$pres.cis"}}},
    # # 2c- on additionne par cis et par année  : les montants remboursés ne sont pas indicatives donc va faire autrement
    # {"$group": {"_id": {"cis": "$cis", "annee": "$annee"},
    #             "boites": {"$sum": "$boites"},
    #             "montant": {"$sum": "$montant_rembourse"},
    #             "boites_60": {"$sum": "$boites_60_ans_et_plus"},


     #           "atc5": {"$first": "$atc5"}}},
    # the new 2c (et on espère le dernier)
    # on additionne par cis et par année
    {"$group": {"_id": {"cis": "$cis", "annee": "$annee"},
                "boites": {"$sum": "$boites"},
                "montant": {"$sum": "$montant_rembourse"},
                "base": {"$sum": "$base_remboursement"},  # pour le prix par boite
                "boites_60": {"$sum": "$boites_60_ans_et_plus"},
                "boites_0_19": {"$sum": "$boites_0_19_ans"},
                "boites_salaries": {"$sum": "$boites_prescripteur_salarie"},
                "atc5": {"$first": "$atc5"}}},




    # # 2d- on met toutes les années d'un cis ensemble
    # {"$group": {"_id": "$_id.cis",
    #             "atc5_open_medic": {"$first": "$atc5"},
    #             "annees": {"$push": {
    #                 "k": {"$toString": "$_id.annee"},
    #                 "v": {"boites": "$boites",
    #                       "montant": {"$round": ["$montant", 2]},
    #                       "boites_60": "$boites_60"}}}}},

# 2d, veerison niew on met toutes les années d'un cis ensemble
    # (pas le champ generique : ses codes changent selon les années, voir Sources.md)
    {"$group": {"_id": "$_id.cis",
                "atc5_open_medic": {"$first": "$atc5"},
                "annees": {"$push": {
                    "k": {"$toString": "$_id.annee"},
                    "v": {"boites": "$boites",
                          "montant": {"$round": ["$montant", 2]},
                          "base_remboursement": {"$round": ["$base", 2]},
                          # prix moyen d'une boite, si on a des boites (sinon pas de division par 0)
                          "prix_moyen": {"$cond": [{"$gt": ["$boites", 0]},
                                                   {"$round": [{"$divide": ["$base", "$boites"]}, 2]},
                                                   None]},
                          "boites_60": "$boites_60",
                          "boites_0_19": "$boites_0_19",
                          "boites_salaries": "$boites_salaries"}}}}},
    # 2e- comme signalements_par_annee : un objet avec l'année en clé {"2018": {...}, "2019": {...}}
    {"$project": {"atc5_open_medic": 1,
                  "consommation_par_annee": {"$arrayToObject": "$annees"}}},
    {"$out": "consommation_par_cis"}
]
db["consommation"].aggregate(pipeline, allowDiskUse=True)
print("cis avec une consommation :", db["consommation_par_cis"].count_documents({}))

# 3- on ajoute dans medicaments (sans toucher au reste du document)
db["medicaments"].aggregate([
    {"$lookup": {"from": "consommation_par_cis", "localField": "cis",
                 "foreignField": "_id", "as": "c"}},
    {"$set": {"consommation_par_annee": {"$ifNull": [{"$first": "$c.consommation_par_annee"}, {}]},
              "atc5_open_medic": {"$first": "$c.atc5_open_medic"}}},
    {"$unset": "c"},
    {"$merge": {"into": "medicaments", "on": "_id",
                "whenMatched": "merge", "whenNotMatched": "discard"}}
])
print("medicaments avec une conso en 2023 :",
      db["medicaments"].count_documents({"consommation_par_annee.2023": {"$exists": True}}))


# 4- verif :
    # question : pour chaque année, combien de boites n'ont pas retrouvé leur cis ?
    # pourquoi : la bdpm n'a que les boites actuelles, les boites arrêtées depuis 2018 n'ont plus de cis
        # ...ça dit si la conso par cis est fiable, et si les vieilles années perdent plus de boites
        #    (sinon on croirait que la conso monte alors qu'il manque juste des boites au début)
        # ... si on perd beaucoup : pour le modèle on additionne la conso par molécule (atc5),
        #    qui est déjà dans open medic, donc on ne perd rien
non_trouve = db["consommation"].aggregate([
    {"$lookup": {"from": "presentations", "localField": "cip13",
                 "foreignField": "cip13", "as": "pres"}},
    # on garde celles où le tableau pres est vide = pas de presentation trouvée
    {"$match": {"pres": []}},
    # on regroupe par année et on additionne les boites perdues
    {"$group": {"_id": "$annee", "boites_perdues": {"$sum": "$boites"}, "nb_cip13": {"$sum": 1}}},
    {"$sort": {"_id": 1}}
])
for r in non_trouve:
    print(r)



client.close()