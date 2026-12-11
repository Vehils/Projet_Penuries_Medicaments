# indicateurs du graphe pour chaque molécule : labos, fabricants, pays, génériques
#n pose à toutes les molécules les questions qu'on a posées à l'amoxicilline, puis on range dans mongo

# 1 les imports
import pandas as pd
from neo4j import GraphDatabase
from pymongo import MongoClient
from config import MDP_ATLAS, NEO4J_URI, NEO4J_USER, NEO4J_MDP

# 2  la requête : une ligne par molécule
# COUNT { ... } compte dans un sous-graphe, RETURN DISTINCT pour ne pas compter 2 fois le meme labo ou fabricant
# on ne compte que les CEP valides pour les fabricants
# "GMP" = suspendu ou retiré par l'EDQM pour non-respect des bonnes pratiques de fabrication
REQUETE = """
MATCH (mo:Molecule)
RETURN mo.cle AS cle,
  COUNT { (m:Medicament)-[:CONTIENT]->(mo) } AS nb_medicaments,
  COUNT { (m:Medicament {mitm: true})-[:CONTIENT]->(mo) } AS nb_medicaments_mitm,
  COUNT { MATCH (m:Medicament)-[:CONTIENT]->(mo), (m)-[:VENDU_PAR]->(l:Laboratoire) RETURN DISTINCT l } AS nb_laboratoires,
  COUNT { MATCH (f:Fabricant)-[:FABRIQUE {statut: "Valid"}]->(mo) RETURN DISTINCT f } AS nb_fabricants,
  COUNT { MATCH (f:Fabricant)-[:FABRIQUE {statut: "Valid"}]->(mo) WHERE f.pays IN ["CN", "IN"] RETURN DISTINCT f } AS nb_fabricants_cn_in,
  COUNT { MATCH (f:Fabricant)-[:FABRIQUE {statut: "Valid"}]->(mo) RETURN DISTINCT f.pays } AS nb_pays,
  COUNT { MATCH (f:Fabricant)-[r:FABRIQUE]->(mo) WHERE r.statut CONTAINS "GMP" RETURN DISTINCT f } AS nb_fabricants_gmp,
  COUNT { MATCH (m:Medicament)-[:CONTIENT]->(mo), (m)-[:APPARTIENT_A]->(g:GroupeGenerique) RETURN DISTINCT g } AS nb_groupes_generiques
"""

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_MDP))
with driver.session() as s:
    lignes = [r.data() for r in s.run(REQUETE)]
driver.close()
ind = pd.DataFrame(lignes)
print("molécules :", len(ind))

# 3  ce qu'on calcule en python
#  fabricants_connus : 0 fabricant = pas connu par l'edqm, PAS "aucun fabricant" (ex : vaccins, biomédicaments)
ind["fabricants_connus"] = ind["nb_fabricants"] > 0
# part chine + inde, seulement si on connait les fabricants (sinon None, pas 0)
ind["part_cn_in"] = (ind["nb_fabricants_cn_in"] / ind["nb_fabricants"]).where(ind["fabricants_connus"]).round(2)
ind["mitm"] = ind["nb_medicaments_mitm"] > 0

# 4   vérifs
print("molécules avec fabricants connus :", ind["fabricants_connus"].sum())
print("molécules MITM :", ind["mitm"].sum(), "| dont avec fabricants connus :", (ind["mitm"] & ind["fabricants_connus"]).sum())
print("\n--- contrôle amoxicilline ---")
print(ind[ind["cle"] == "amoxicilline"].T)

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", None)
mitm = ind[ind["mitm"]]
print("\n--- MITM vendues par un seul laboratoire :", (mitm["nb_laboratoires"] == 1).sum(), "---")
print(mitm[mitm["nb_laboratoires"] == 1].sort_values("nb_medicaments_mitm", ascending=False)
      [["cle", "nb_medicaments_mitm", "nb_laboratoires", "nb_fabricants", "part_cn_in"]].head(15).to_string())
print("\n--- MITM avec 1 ou 2 fabricants connus ---")
peu = mitm[mitm["nb_fabricants"].between(1, 2)]
print(len(peu), "molécules")
print(peu.sort_values("nb_medicaments_mitm", ascending=False)
      [["cle", "nb_medicaments_mitm", "nb_laboratoires", "nb_fabricants", "part_cn_in"]].head(15).to_string())

# 5 mongo :  on vide puis on remplit, comme pour fabricants_cep
client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
docs = ind.astype(object).where(ind.notna(), None).to_dict("records")   # NaN -> None pour mongo
db["indicateurs_molecules"].drop()
db["indicateurs_molecules"].insert_many(docs)
db["indicateurs_molecules"].create_index("cle")
print("\nmongo : indicateurs_molecules =", db["indicateurs_molecules"].count_documents({}))
client.close()