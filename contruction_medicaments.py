# etape 4 : on construit la collection "medicaments" = un document par médicament (CIS) qui rassemble tout
# on le fait avec un pipeline d'agrégation dans Atlas (et pas avec pandas) :
#   $lookup va chercher les infos dans les autres collections (comme une jointure en SQL)
#   $merge écrit le résultat dans la collection medicaments
# partie 1 : spécialités + MITM (médicament essentiel, code ATC) + substances
# partie 2 : boites, circuit, génériques, signalements par année, statut actuel, situation, alertes

from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
client.admin.command("ping")
print("Connexion OK")
db = client["penuries_medicaments"]


# ---------- 1: on repart de zéro ------
# on supprime l'ancienne collection medicaments pour pouvoir relancer le script sans garder de vieux restes
db["medicaments"].drop()
# $merge (à la fin du pipeline) a besoin d'un index unique sur le champ qui sert à retrouver les documents
# unique=True : deux documents ne peuvent pas avoir le même cis
db["medicaments"].create_index("cis", unique=True)


# -------- 2: le pipeline, étape par étape --------
# on part de la collection specialites : une ligne par médicament, c'est la base de tout
pipeline = [

    # 2a- on garde les champs utiles et on leur donne des noms plus courts
    # "$xxx" = la valeur du champ xxx dans specialites
    {"$project": {
        "_id": 0,                                   # on laisse MongoDB créer un nouvel _id
        "cis": 1,                                   # 1 = on garde le champ tel quel
        "denomination": 1,
        "forme": "$forme_pharmaceutique",
        "voies": "$voies_administration",           # déjà une liste (on l'a fait au chargement)
        "titulaire": "$titulaires",
        "etat_commercialisation": 1,
        # $eq compare 2 valeurs -> true si le médicament est commercialisé, sinon false
        "commercialise": {"$eq": ["$etat_commercialisation", "Commercialisée"]},
        "date_amm": 1,
        "surveillance_renforcee": 1,
        "statut_bdm": 1,
        "type_procedure": "$type_procedure_amm",
        # homéopathie : "Enreg homéo (Proc. Nat.)" (1287 médicaments, vérifié le 26/11)
        # $regexMatch : le texte contient-il "homéo" ? (options "i" = majuscules ou pas, pareil)
        "homeopathie": {"$regexMatch": {"input": "$type_procedure_amm", "regex": "homéo|homeo", "options": "i"}},
        # phytothérapie : "Enreg phyto" (58 médicaments) = plantes, décoctions...
        "phytotherapie": {"$regexMatch": {"input": "$type_procedure_amm", "regex": "phyto", "options": "i"}},
    }},

    # 2a bis- le périmètre : on ne garde que des médicaments, pas d'homéopathie ni de phytothérapie
    # sinon ça fausse les analyses (Boiron = 1er labo de la base, et 1214 des 1225 circuits "inconnus" = homéopathie)
    # on supprime rien : on garde tout, et on filtre avec perimetre = true au moment d'analyser
    # $and : périmètre = pas homéopathie et pas phytothérapie
    {"$addFields": {"perimetre": {"$and": [{"$eq": ["$homeopathie", False]},
                                           {"$eq": ["$phytotherapie", False]}]}}},

    # 2b- MITM : on va chercher dans la collection MITM les documents qui ont le même CIS
    # localField = le champ ici, foreignField = le champ dans mitm, as = nom de la liste résultat
    {"$lookup": {"from": "mitm", "localField": "cis", "foreignField": "cis", "as": "mitm_trouve"}},
    {"$addFields": {
        # si la liste n'est pas vide ($size > 0), le médicament est dans la liste MITM
        "mitm": {"$gt": [{"$size": "$mitm_trouve"}, 0]},
        # le code ATC vient du fichier MITM -> seulement pour les médicaments essentiels (la moitié)
        # $first : le premier élément de la liste (il n'y en a qu'un) ; vide si pas MITM
        "code_atc": {"$first": "$mitm_trouve.code_atc"},
    }},
    {"$project": {"mitm_trouve": 0}},               # 0 = on enlève la liste, on en a plus besoin

    # 2c- substances : on va chercher toutes les lignes de compositions du médicament
    {"$lookup": {"from": "compositions", "localField": "cis", "foreignField": "cis", "as": "compo"}},
    {"$addFields": {
        # $map : on transforme chaque ligne de compo en un petit sous-document plus simple
        # $$c = la ligne en cours (comme le "for c in compo" de python)
        "substances": {"$map": {
            "input": "$compo",
            "as": "c",
            "in": {
                "code": "$$c.code_substance",
                "nom": "$$c.denomination_substance",
                "dosage": "$$c.dosage",
                "nature": "$$c.nature_composant",   # SA = substance active, FT = fraction thérapeutique
                "liaison": "$$c.numero_liaison",    # relie le SA et le FT d'un même composant
            },
        }},
    }},
    {"$project": {"compo": 0}},

    # ===== partie 2 =====

    # 2e- présentations (les boites) : on garde l'essentiel de chaque boite
    {"$lookup": {"from": "presentations", "localField": "cis", "foreignField": "cis", "as": "pres"}},
    {"$addFields": {
        "presentations": {"$map": {
            "input": "$pres",
            "as": "p",
            "in": {
                "cip13": "$$p.cip13",
                "libelle": "$$p.libelle_presentation",
                "etat": "$$p.etat_commercialisation",
                "collectivites": "$$p.agrement_collectivites",   # agréé pour les hôpitaux (true/false)
                "remboursement": "$$p.taux_remboursement",       # vide = pas remboursé
                # le taux en nombre : "65 %" et "65%" -> 65
                # $regexFind cherche le premier groupe de chiffres dans le texte, puis $toInt le transforme en nombre
                # (marche aussi avec l'espace insécable de "65 %") ; pas de taux -> vide (null)
                "taux": {"$let": {
                    "vars": {"m": {"$regexFind": {"input": "$$p.taux_remboursement", "regex": "[0-9]+"}}},
                    "in": {"$toInt": "$$m.match"}}},
                "prix_public": "$$p.prix_public",
            },
        }},
        # astuce : $map fait une liste de true/false (une valeur par boite)
        # puis $in regarde si true est dans cette liste = au moins une boite vérifie la condition
        # remboursable en ville : au moins une boite a un taux de remboursement
        "remboursable_ville": {"$in": [True, {"$map": {
            "input": "$pres", "as": "p", "in": {"$ne": ["$$p.taux_remboursement", None]}}}]},
        # agréé hôpital : au moins une boite agréée pour les collectivités
        "agree_hopital": {"$in": [True, {"$map": {
            "input": "$pres", "as": "p", "in": {"$eq": ["$$p.agrement_collectivites", True]}}}]},
    }},
    {"$project": {"pres": 0}},
    # le meilleur taux de remboursement parmi les boites du médicament (pour le modèle plus tard)
    # $max sur une liste : la plus grande valeur, sans compter les vides
    {"$addFields": {"taux_remboursement_max": {"$max": "$presentations.taux"}}},

    # 2f- conditions de prescription : est-il réservé à l'hôpital ?
    # attention : on cherche "usage hospitalier" et pas juste "hospitalier"
    # car "prescription initiale hospitalière" = prescrit à l'hôpital mais délivré en ville
    {"$lookup": {"from": "conditions_prescription", "localField": "cis", "foreignField": "cis", "as": "cond"}},
    {"$addFields": {
        "reserve_hopital": {"$in": [True, {"$map": {
            "input": "$cond", "as": "c",
            # $regexMatch : le texte contient-il "usage hospitalier" ? options "i" = majuscules ou pas, pareil
            "in": {"$regexMatch": {"input": "$$c.condition_prescription_delivrance",
                                   "regex": "usage hospitalier", "options": "i"}}}}]},
    }},
    {"$project": {"cond": 0}},

    # 2g- le circuit : où le médicament est distribué (c'est une approximation, on l'écrit dans les limites)
    # $switch = une suite de "si... alors..." : la 1re condition vraie gagne
    {"$addFields": {"circuit": {"$switch": {
        "branches": [
            {"case": "$reserve_hopital", "then": "hopital"},                       # réservé à l'hôpital
            {"case": {"$eq": [{"$size": "$presentations"}, 0]}, "then": "inconnu"},  # pas de boite connue
            {"case": "$agree_hopital", "then": "les_deux"},                        # en pharmacie ET agréé hôpital
        ],
        "default": "ville",                                                        # sinon : pharmacie de ville
    }}}},

    # 2h- groupes génériques : une liste car 74 médicaments sont dans plusieurs groupes
    {"$lookup": {"from": "generiques", "localField": "cis", "foreignField": "cis", "as": "gen"}},
    {"$addFields": {"groupes_generiques": {"$map": {
        "input": "$gen", "as": "g",
        "in": {"id": "$$g.identifiant_groupe", "libelle": "$$g.libelle_groupe",
               "type": "$$g.type_generique"},          # 0 = princeps (l'original), 1 = générique...
    }}}},
    {"$project": {"gen": 0}},

    # 2i- signalements ANSM par année (historique)
    # on compte les couples (année, date) différents : plusieurs boites du même médicament signalées
    # le même jour = un seul événement pour le médicament (et ça règle aussi les vrais doublons)
    # on garde le détail par année et pas un total : sinon fuite de données pour le modèle plus tard
    {"$lookup": {
        "from": "signalements_ansm", "localField": "cis", "foreignField": "cis",
        # pipeline dans le lookup : on fait le comptage directement sur les signalements trouvés
        "pipeline": [
            {"$group": {"_id": {"annee": "$annee_fichier", "date": "$date_declaration"}}},  # 1 par jour
            {"$group": {"_id": "$_id.annee", "n": {"$sum": 1}}},                          # puis on compte par année
        ],
        "as": "sig",
    }},
    {"$addFields": {
        # [{_id: 2022, n: 1}, {_id: 2024, n: 2}] -> {"2022": 1, "2024": 2}
        # $arrayToObject veut des paires k (clé, en texte) / v (valeur)
        "signalements_par_annee": {"$arrayToObject": {"$map": {
            "input": "$sig", "as": "s",
            "in": {"k": {"$toString": "$$s._id"}, "v": "$$s.n"}}}},
    }},
    {"$project": {"sig": 0}},

    # 2j-   statut actuel (fichier disponibilité de la BDPM, collection ruptures)
    # 36 CIS ont plusieurs lignes (une par boite, vérifié le 26/11) : on garde le statut le plus grave
    # gravité choisie : rupture 4 > arrêt de commercialisation 3 > tension 2 > remise à disposition 1
    {"$lookup": {
        "from": "ruptures", "localField": "cis", "foreignField": "cis",
        "pipeline": [
            {"$addFields": {"gravite": {"$switch": {"branches": [
                {"case": {"$eq": ["$libelle_statut", "Rupture de stock"]}, "then": 4},
                {"case": {"$eq": ["$libelle_statut", "Arrêt de commercialisation"]}, "then": 3},
                {"case": {"$eq": ["$libelle_statut", "Tension d'approvisionnement"]}, "then": 2},
            ], "default": 1}}}},
            {"$sort": {"gravite": -1, "date_debut": 1}},    # le plus grave d'abord, puis le plus ancien
        ],
        "as": "rup",
    }},
    {"$addFields": {
        "statut_actuel": {"$first": "$rup.libelle_statut"},     # vide si pas de signalement en cours
        "statut_depuis": {"$first": "$rup.date_debut"},
        "nb_lignes_statut": {"$size": "$rup"},                  # combien de lignes (boites) dans le fichier
    }},
    {"$project": {"rup": 0}},

    # 2k- situation ville / hôpital (pages ANSM scrapées)
    {"$lookup": {"from": "situation_ansm", "localField": "cis", "foreignField": "cis", "as": "sit"}},
    {"$addFields": {"situation": {
        "ville": {"$first": "$sit.ville_cat"},
        "hopital": {"$first": "$sit.hopital_cat"},
        "lien_ansm": {"$first": "$sit.lien_ansm"},
    }}},
    {"$project": {"sit": 0}},

    # 2l-alertes ANSM (informations importantes) : titre + lien, pour la fiche de l'appli
    {"$lookup": {"from": "informations_importantes", "localField": "cis", "foreignField": "cis", "as": "inf"}},
    {"$addFields": {"alertes_ansm": {"$map": {
        "input": "$inf", "as": "i",
        "in": {"titre": "$$i.titre", "lien": "$$i.lien", "debut": "$$i.date_debut",
               "fin": "$$i.date_fin", "approvisionnement": "$$i.alerte_appro"},
    }}}},
    {"$project": {"inf": 0}},

    # 2m- à la fin : on écrit le résultat dans la collection medicaments
    # on = le champ qui sert à retrouver un document déjà là
    # whenMatched replace : si le cis existe déjà, on remplace / whenNotMatched insert : sinon on ajoute
    {"$merge": {"into": "medicaments", "on": "cis",
                "whenMatched": "replace", "whenNotMatched": "insert"}},
]

# on lance le pipeline sur specialites (list() force MongoDB à aller jusqu'au bout)
list(db["specialites"].aggregate(pipeline))
print("Pipeline terminé")


# ------ 3. contrôles ------
med = db["medicaments"]
print("\nMédicaments :", med.count_documents({}))                       # attendu : 15845
print("Commercialisés :", med.count_documents({"commercialise": True}))
print("MITM :", med.count_documents({"mitm": True}))                    # attendu : 7854 (1 CIS du MITM absent des spécialités)
print("Avec code ATC :", med.count_documents({"code_atc": {"$ne": None}}))
print("Sans substance :", med.count_documents({"substances": {"$size": 0}}))   # attendu : 2

# contrôles du périmètre / on ne supprime pas mais on enlève les placebos et la phyto
print("\nHoméopathie :", med.count_documents({"homeopathie": True}))            # attendu : 1287
print("Phytothérapie :", med.count_documents({"phytotherapie": True}))          # attendu : 58
print("Dans le périmètre :", med.count_documents({"perimetre": True}))          # attendu : 15845 - 1287 - 58 = 14500
print("Circuit inconnu dans le périmètre :",
      med.count_documents({"perimetre": True, "circuit": "inconnu"}))           # attendu : une dizaine
print("\n--- taux de remboursement max ---")
for doc in med.aggregate([{"$group": {"_id": "$taux_remboursement_max", "n": {"$sum": 1}}}, {"$sort": {"_id": 1}}]):
    print(doc["_id"], ":", doc["n"])

# contrôles de la partie 2
print("\n--- circuit ---")
for doc in med.aggregate([{"$group": {"_id": "$circuit", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}]):
    print(doc["_id"], ":", doc["n"])
print("\nAvec au moins un groupe générique :", med.count_documents({"groupes_generiques.0": {"$exists": True}}))
# signalements_par_annee = {} (objet vide) si aucun signalement entre 2022 et 2025
print("Avec au moins un signalement ANSM 2022-2025 :", med.count_documents({"signalements_par_annee": {"$ne": {}}}))
print("Avec un statut actuel (ruptures BDPM) :", med.count_documents({"statut_actuel": {"$ne": None}}))  # attendu : 659 (685 CIS - 26 absents des spécialités)
print("Avec une situation ville ou hôpital :",
      med.count_documents({"$or": [{"situation.ville": {"$ne": None}}, {"situation.hopital": {"$ne": None}}]}))
print("Avec une alerte ANSM d'approvisionnement :", med.count_documents({"alertes_ansm.approvisionnement": True}))

# un exemple complet : un médicament essentiel avec un statut actuel
print("\nExemple :")
print(med.find_one({"mitm": True, "statut_actuel": {"$ne": None}}, {"_id": 0}))

client.close()