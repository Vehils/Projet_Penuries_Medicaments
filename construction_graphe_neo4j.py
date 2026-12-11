#  construction du graphe neo4j (aura) à partir de la collection medicaments (atlas)
#
# noeuds : Medicament, Molecule (clé de molécule), Laboratoire (titulaire), ClasseATC, GroupeGenerique
# relations : CONTIENT, VENDU_PAR, CLASSE_DANS, APPARTIENT_A
# on envoie par paquets de 1000 (UNWIND) : beaucoup plus rapide qu'un médicament à la fois
# MERGE = on crée seulement si ça n'existe pas déjà -> on peut relancer sans doublons

from pymongo import MongoClient
from neo4j import GraphDatabase
from config import MDP_ATLAS, NEO4J_URI, NEO4J_USER, NEO4J_MDP

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_MDP))

# 1; les contraintes d'unicité : un seul noeud par cis, par molécule, par labo... (et ça crée les index)
contraintes = [
    "CREATE CONSTRAINT IF NOT EXISTS FOR (m:Medicament) REQUIRE m.cis IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (m:Molecule) REQUIRE m.cle IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (l:Laboratoire) REQUIRE l.nom IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (a:ClasseATC) REQUIRE a.code IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (g:GroupeGenerique) REQUIRE g.id IS UNIQUE",
]
with driver.session() as session:
    for c in contraintes:
        session.run(c)
print("contraintes ok")

# 2 : on prépare les lignes à envoyer à neo4j (une ligne par médicament)
lignes = []
for m in db["medicaments"].find({}, {"cis": 1, "denomination": 1, "titulaire": 1, "mitm": 1,
                                     "commercialise": 1, "atc5_open_medic": 1,
                                     "cles_molecule": 1, "groupes_generiques": 1}):
    labos = [t.strip() for t in (m.get("titulaire") or "").split(";") if t.strip()]   # parfois plusieurs labos
    groupes = [{"id": str(g.get("id")), "libelle": g.get("libelle"), "type": g.get("type")}
               for g in (m.get("groupes_generiques") or []) if g.get("id") is not None]
    lignes.append({
        "cis": str(m["cis"]),
        "nom": m.get("denomination"),
        "mitm": bool(m.get("mitm")),
        "commercialise": bool(m.get("commercialise")),
        "atc5": m.get("atc5_open_medic"),
        "cles": m.get("cles_molecule") or [],
        "labos": labos,
        "groupes": groupes,
    })
print("medicaments préparés :", len(lignes))

# 3- la requete cypher : pour chaque ligne, on crée le médicament et ses liens
requete = """
UNWIND $lignes AS l
MERGE (m:Medicament {cis: l.cis})
SET m.nom = l.nom, m.mitm = l.mitm, m.commercialise = l.commercialise

FOREACH (cle IN l.cles |
    MERGE (mo:Molecule {cle: cle})
    MERGE (m)-[:CONTIENT]->(mo))

FOREACH (labo IN l.labos |
    MERGE (lab:Laboratoire {nom: labo})
    MERGE (m)-[:VENDU_PAR]->(lab))

FOREACH (atc IN CASE WHEN l.atc5 IS NULL THEN [] ELSE [l.atc5] END |
    MERGE (a:ClasseATC {code: atc})
    MERGE (m)-[:CLASSE_DANS]->(a))

FOREACH (g IN l.groupes |
    MERGE (gg:GroupeGenerique {id: g.id})
    SET gg.libelle = g.libelle
    MERGE (m)-[r:APPARTIENT_A]->(gg)
    SET r.type = g.type)
"""

# 4 on envoie par paquets de 1000
with driver.session() as session:
    for i in range(0, len(lignes), 1000):
        session.run(requete, lignes=lignes[i:i + 1000])
        print("envoyés :", min(i + 1000, len(lignes)), "/", len(lignes))

# 5  : verification : combien de noeuds et de relations de chaque sorte
print("\n---- noeuds ----")
with driver.session() as session:
    for r in session.run("MATCH (n) RETURN labels(n)[0] AS type, count(*) AS nb ORDER BY nb DESC"):
        print(r["type"], ":", r["nb"])
    print("\n---- relations ----")
    for r in session.run("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS nb ORDER BY nb DESC"):
        print(r["type"], ":", r["nb"])

driver.close()
client.close()

#on relance après supression des noeuds et relations dans neo4j pour corriger rattachement DCI en rapport avec EDQM
#sur Aura MATCH (mo:Molecule) ; DETACH DELETE mo