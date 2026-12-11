#verification : est ce qu'une clé de molécule tombe sur plusieurs atc5 ?
# si oui : soit c'est normal (meme molécule, usages différents : comprimé / collyre)
#          soit la clé a fusionné 2 molécules différentes et donc à corriger
# on regarde seulement les médicaments à une seule substance active (sinon les associations font des fausses alertes)

#apres correction dans test_rattachement_dci.py à cause de fusion non désirée, on relance ce test pour voir si on a encore des clés avec plusieurs atc5

from collections import defaultdict
from pymongo import MongoClient
from config import MDP_ATLAS
from test_rattachement_dci import cle_molecule   # relance aussi test_rattachement_dci.py (grâce à l'import)

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 0- on regarde à quoi ressemble un document de medicaments (pour etre sure des noms des champs)
exemple = db["medicaments"].find_one({"atc5_open_medic": {"$exists": True}})
print("champs de medicaments :", list(exemple.keys()))
print("exemple atc5_open_medic :", exemple.get("atc5_open_medic"))

# 1- l'atc5 de chaque cis (venu d'open medic)
atc_du_cis = {}
for m in db["medicaments"].find({"atc5_open_medic": {"$exists": True}}, {"cis": 1, "atc5_open_medic": 1}):
    cis = m.get("cis", m["_id"])
    atc = m["atc5_open_medic"]
    if isinstance(atc, list):        # si c'est une liste on prend le premier
        atc = atc[0] if atc else None
    if atc:
        atc_du_cis[str(cis)] = atc
print("\ncis avec un atc5 :", len(atc_du_cis))

# 2- les substances actives (SA) de chaque cis
substances_du_cis = defaultdict(set)
for c in db["compositions"].find({"nature_composant": "SA"}, {"cis": 1, "denomination_substance": 1}):
    substances_du_cis[str(c["cis"])].add(c["denomination_substance"])

# 3- pour chaque clé : ses atc5 et ses noms d'origine (seulement les médicaments à 1 substance)
atc_de_la_cle = defaultdict(set)
noms_de_la_cle = defaultdict(set)
for cis, noms in substances_du_cis.items():
    if len(noms) != 1 or cis not in atc_du_cis:
        continue
    nom = next(iter(noms))
    cle = cle_molecule(nom)
    atc_de_la_cle[cle].add(atc_du_cis[cis])
    noms_de_la_cle[cle].add(nom)

plusieurs = {c: a for c, a in atc_de_la_cle.items() if len(a) > 1}
print("clés vérifiées :", len(atc_de_la_cle))
print("clés avec plusieurs atc5 :", len(plusieurs))

#  4 on affiche les 30 premières pour les lire ensemble, puis totalité
print("\n---- clés avec plusieurs atc5 ----")
for cle in sorted(plusieurs):      #[:30]: on test sur l'ensemble dans un second temps
    print(cle, "|", sorted(plusieurs[cle]), "|", sorted(noms_de_la_cle[cle])[:4])

client.close()