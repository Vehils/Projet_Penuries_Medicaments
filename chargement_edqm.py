# chargement des fabricants EDQM (certificats CEP) dans mongo puis dans neo4j
# on réutilise les règles figées de test_rattachement_edqm.py (cle_edqm)

# 1 les imports
import re
import pandas as pd
from pymongo import MongoClient
from neo4j import GraphDatabase
from config import MDP_ATLAS, NEO4J_URI, NEO4J_USER, NEO4J_MDP
from test_rattachement_edqm import cle_edqm, cles_bdpm   # l'import relance les tests (des prints en plus, c'est normal)

# 2-  lecture du fichier, on enlève seulement TSE seul et vétérinaire
# on garde tous les statuts : les suspensions serviront d'indicateur
cep = pd.read_csv("donnees_brut/edqm/EXPORT_WEB_CEP.txt", sep="\t", encoding="utf-8-sig", dtype=str)
cep = cep[(cep["Type CEP"] != "TSE")
          & (~cep["Substance"].str.lower().str.contains("veterinary"))]
print("certificats gardés (tous statuts) :", len(cep))

# 3  le pays : 2 majuscules à la fin du titulaire, sinon on corrige à la main (les 7 vus à l'inspection)
PAYS_CORRIGES = {"Dun Laoghaire": "IE", "Arklow": "IE", "Yongin Kyunggi-Do": "KR", "Ansan-City": "KR", "Seoul": "KR"}

def pays_de(titulaire):
    t = titulaire.strip()
    dernier = t.split()[-1]
    if re.fullmatch(r"[A-Z]{2}", dernier):
        return dernier
    for fin, p in PAYS_CORRIGES.items():
        if t.endswith(fin):
            return p
    return None

cep["pays"] = cep["Certificate (CEP) Holder"].apply(pays_de)
print("sans pays :", cep["pays"].isna().sum())

# 4- la clé de molécule avec les règles figées
cep["cle"] = cep["Substance"].apply(cle_edqm)
cep["rattache"] = cep["cle"].isin(cles_bdpm)
print("rattachés :", cep["rattache"].sum(), "/", len(cep))

# 5-: mongo : une collection fabricants_cep, 1 document = 1 certificat
# on vide puis on remplit : si on relance le script, pas de doublon
docs = []
for _, l in cep.iterrows():
    docs.append({
        "cep": l["Certificate (CEP) Number"],
        "substance": l["Substance"],
        "type": l["Type CEP"],
        "statut": l["Status CEP"],
        "date_emission": l["Issue Date CEP"],
        "fabricant": l["Certificate (CEP) Holder"].strip(),
        "pays": l["pays"],
        "cle_molecule": l["cle"] if l["rattache"] else None,
    })

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
db["fabricants_cep"].drop()
db["fabricants_cep"].insert_many(docs)
db["fabricants_cep"].create_index("cle_molecule")
db["fabricants_cep"].create_index("pays")
print("mongo : fabricants_cep =", db["fabricants_cep"].count_documents({}))
client.close()

# 6 : neo4j : seulement les certificats rattachés à une molécule du graphe
# lignes = [d for d in docs if d["cle_molecule"]] #probleme clef pour neo4j
# insert_many a ajouté un _id (ObjectId de mongo) dans chaque dictionnaire : neo4j ne sait pas le lire, on l'enlève
lignes = [{k: v for k, v in d.items() if k != "_id"} for d in docs if d["cle_molecule"]]

print("lignes pour neo4j :", len(lignes))

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_MDP))
with driver.session() as s:
    s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (f:Fabricant) REQUIRE f.nom IS UNIQUE")
    # MATCH sur la molécule : si elle n'est pas dans le graphe, la ligne est ignorée
    # le statut et le numéro de cep vont sur la relation (comme le type sur APPARTIENT_A)
    requete = """
    UNWIND $lignes AS l
    MATCH (mo:Molecule {cle: l.cle_molecule})
    MERGE (f:Fabricant {nom: l.fabricant})
    SET f.pays = l.pays
    MERGE (f)-[r:FABRIQUE {cep: l.cep}]->(mo)
    SET r.statut = l.statut, r.date_emission = l.date_emission
    """
    for i in range(0, len(lignes), 1000):
        s.run(requete, lignes=lignes[i:i + 1000])
        print("envoyés :", min(i + 1000, len(lignes)), "/", len(lignes))

    # 7  : vérif
    print("Fabricant :", s.run("MATCH (f:Fabricant) RETURN count(f) AS n").single()["n"])
    print("FABRIQUE :", s.run("MATCH ()-[r:FABRIQUE]->() RETURN count(r) AS n").single()["n"])
    print("FABRIQUE valides :", s.run("MATCH ()-[r:FABRIQUE {statut: 'Valid'}]->() RETURN count(r) AS n").single()["n"])
driver.close()