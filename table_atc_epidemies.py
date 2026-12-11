# liens médicaments <-> épidémies, d'après le plan hivernal de l'ANSM (2026-2027)
# niveau 1 :  les molécules sentinelles suivies par l'ANSM (point de situation du 23/10/2026) -> lien fort
# niveau 2 : leurs classes ATC ("classes thérapeutiques utilisées dans ces pathologies") -> lien moyen
# épidémies concernées : respiratoires (grippe, ira, bronchiolite). diarrhée et varicelle : pas de lien officiel -> pas reliées

# 1 : les imports
from pymongo import MongoClient, UpdateOne
from config import MDP_ATLAS # sinon étrangement cela ne mache pas -_-

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

## 2- comment les documents de epidemies_annee sont construits (champ maladie à la racine ou dans _id ?)
print("un document :", db["epidemies_annee"].find_one())
print("maladie à la racine :", db["epidemies_annee"].distinct("maladie"))
print("maladie dans _id :", db["epidemies_annee"].distinct("_id.maladie"))
RESPIRATOIRES = ["grippe", "ira", "bronchiolite"]   # à renommer si les noms de mongo sont différents

# 3: niveau 1 : les molécules sentinelles de l'ANSM (avec nos clés de molécule)
SENTINELLES = ["amoxicilline", "clavulanate potassium", "azithromycine", "clarithromycine",
               "paracetamol", "prednisolone", "fluticasone", "salbutamol"]
cles = set(db["indicateurs_molecules"].distinct("cle"))
print("sentinelles absentes de nos clés (à vérifier) :", [c for c in SENTINELLES if c not in cles])

# 4 :niveau 2 : les classes ATC de ces molécules
CLASSES = {"J01CA": "pénicillines à large spectre", "J01CR": "associations de pénicillines",
           "J01FA": "macrolides", "N02BE": "anilides (paracétamol)", "H02AB": "glucocorticoïdes",
           "R03AC": "bêta-2 agonistes inhalés", "R03BA": "glucocorticoïdes inhalés"}

# 5: on range la table dans mongo
docs = [{"niveau": 1, "cle_molecule": c, "maladies": RESPIRATOIRES, "force": "fort",
         "source": "ANSM, plan hivernal, point de situation du 23/10/2026"} for c in SENTINELLES]
docs += [{"niveau": 2, "prefixe_atc": p, "classe": n, "maladies": RESPIRATOIRES, "force": "moyen",
          "source": "ANSM, plan hivernal 2026-2027, périmètre des classes"} for p, n in CLASSES.items()]
db["atc_epidemies"].drop()
db["atc_epidemies"].insert_many(docs)
print("atc_epidemies :", db["atc_epidemies"].count_documents({}))

# 6 :pour chaque molécule : force du lien (fort si sentinelle, sinon moyen si un de ses médicaments est dans une classe)
lien = {c: "fort" for c in SENTINELLES if c in cles}
for med in db["medicaments"].find({"code_atc": {"$ne": None}}, {"code_atc": 1, "cles_molecule": 1}):
    # if any(med["code_atc"].startswith(p) for p in CLASSES): # pb associaton molecule
    # donc seulement les médicaments à une seule molécule : sinon la caféine ou l'opium d'une association
    # "paracétamol + caféine" hériteraient du lien du paracétamol
    if len(med.get("cles_molecule") or []) == 1 and any(med["code_atc"].startswith(p) for p in CLASSES):
        for cle in med.get("cles_molecule") or []:
            lien.setdefault(cle, "moyen")   # setdefault : on ne remplace pas un "fort"
print("molécules liées :", len(lien), "| fort :", list(lien.values()).count("fort"),
      "| moyen :", list(lien.values()).count("moyen"))
print("exemples moyen :", sorted(c for c, f in lien.items() if f == "moyen")[:25])

# 7 : dans indicateurs_molecules : la force du lien hivernal (None si pas de lien)
db["indicateurs_molecules"].update_many({}, {"$set": {"lien_hivernal": None}})
ops = [UpdateOne({"cle": c}, {"$set": {"lien_hivernal": f}}) for c, f in lien.items()]
res = db["indicateurs_molecules"].bulk_write(ops)
print("indicateurs_molecules mis à jour :", res.modified_count)
client.close()