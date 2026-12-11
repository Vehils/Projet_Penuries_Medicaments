# réseau des fabricants : quels fabricants sont critiques (pagerank), quelles molécules tombent ensemble (louvain)
# aura gratuit n'a pas la librairie GDS -> on lit le graphe dans neo4j et on calcule avec networkx
# on a installé  pip install networkx scipy dans terminal avant

#  1- les imports
import networkx as nx
from networkx.algorithms import bipartite
import pandas as pd
from neo4j import GraphDatabase
from pymongo import MongoClient, UpdateOne
from config import MDP_ATLAS, NEO4J_URI, NEO4J_USER, NEO4J_MDP

# 2 on récupère les liens fabricant -> molécule (CEP valides seulement)
REQUETE = """
MATCH (f:Fabricant)-[:FABRIQUE {statut: "Valid"}]->(mo:Molecule)
RETURN DISTINCT f.nom AS fabricant, f.pays AS pays, mo.cle AS cle,
       EXISTS { (:Medicament {mitm: true})-[:CONTIENT]->(mo) } AS mitm
"""
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_MDP))
with driver.session() as s:
    liens = pd.DataFrame([r.data() for r in s.run(REQUETE)])
print("liens fabricant -> molécule :", len(liens))
liens = liens.sort_values(["fabricant", "cle"]).reset_index(drop=True)# on trie les liens : meme ordre à chaque lancement (sinon louvain change de résultat)
print("fabricants :", liens["fabricant"].nunique(), "| molécules :", liens["cle"].nunique())

# 3- le poids d'un lien = à quel point la molécule dépend de ce fabricant
# 1 / nb de fabricants de la molécule (seul fabricant -> 1, un parmi 10 -> 0,1), x 2 si la molécule est MITM
nb_fab = liens.groupby("cle")["fabricant"].nunique()
liens["poids"] = 1 / liens["cle"].map(nb_fab) * liens["mitm"].map({True: 2, False: 1})

# 4 : le graphe "biparti" : 2 sortes de noeuds, fabricants et molécules
# on met F: et M: devant les noms pour ne jamais mélanger un fabricant et une molécule
G = nx.Graph()
for _, l in liens.iterrows():
    G.add_node("F:" + l["fabricant"], type="fabricant")
    G.add_node("M:" + l["cle"], type="molecule")
    G.add_edge("F:" + l["fabricant"], "M:" + l["cle"], weight=l["poids"])

# 5: pagerank pondéré + l'indicateur simple (somme des poids) pour comparer
pr = nx.pagerank(G, weight="weight")
fab = liens.groupby(["fabricant", "pays"]).agg(nb_molecules=("cle", "nunique"),
                                               nb_mitm=("mitm", "sum"),
                                               criticite=("poids", "sum")).reset_index()
fab["pagerank"] = fab["fabricant"].map(lambda f: pr["F:" + f])
fab = fab.sort_values("pagerank", ascending=False)

# contrôle  : on vérifie si pagerank dit la meme chose que l'indicateur simple, au lieu de le supposer
print("\ncorrélation des rangs pagerank / criticité simple :",
      round(fab["pagerank"].corr(fab["criticite"], method="spearman"), 3))

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", None)
print("\n--- 15 fabricants les plus critiques ---")
print(fab.head(15)[["fabricant", "pays", "nb_molecules", "nb_mitm", "criticite", "pagerank"]].to_string(index=False))

# 6   louvain : 2 molécules sont reliées si elles ont un fabricant en commun (poids = nb de fabricants partagés)
# une communauté = des molécules qui risquent de tomber en meme temps si un fabricant s'arrete
# molecules = {n for n, d in G.nodes(data=True) if d["type"] == "molecule"} # le set change d'ordre à chaque lancement donc pb
molecules = sorted(n for n, d in G.nodes(data=True) if d["type"] == "molecule")   # sorted : un set change d'ordre à chaque lancement
# P = bipartite.weighted_projected_graph(G, molecules) # ici  doit modifier car fabricants +++ trop de connexion: pas bon
# 2nd esssai: poids du lien entre 2 molécules : chaque fabricant en commun compte 1 / nb de molécules qu'il fabrique
# -> partager une petite usine spécialisée compte beaucoup, partager un géant généraliste (TAPI...) presque rien
def poids_partage(G, u, v):
    communs = set(G[u]) & set(G[v])
    return sum(1 / G.degree(f) for f in communs)

P = bipartite.generic_weighted_projected_graph(G, molecules, weight_function=poids_partage)   # et comme toujous même si cela ne sert à rien: on croise les doigts
#on ajoute un test pour Louvain :
# test de stabilité : on relance louvain avec 10 graines différentes
# si le groupe de l'amoxicilline change beaucoup, les communautés sont fragiles -> à présenter avec prudence
BETA = {"M:" + x for x in ["ampicilline", "cefalexine", "cefixime", "ceftriaxone", "cefazoline",
                           "meropenem", "tazobactam", "benzylpenicilline", "clavulanate potassium", "cefotaxime"]}
for graine in range(10):
    cs = nx.community.louvain_communities(P, weight="weight", seed=graine)
    c_a = next(c for c in cs if "M:amoxicilline" in c)
    print("graine", graine, "| communautés :", len(cs), "| groupe amoxicilline :", len(c_a),
          "molécules | bêta-lactamines avec elle :", len(BETA & c_a), "/ 10")
communautes = nx.community.louvain_communities(P, weight="weight", seed=42)   # seed : meme résultat à chaque lancement
print("\ncommunautés :", len(communautes),
      "| tailles des 10 plus grandes :", sorted([len(c) for c in communautes], reverse=True)[:10])

mol_mitm = dict(zip(liens["cle"], liens["mitm"]))
lignes = []
for i, c in enumerate(sorted(communautes, key=len, reverse=True)):   # communauté 0 = la plus grande
    nb_mitm_c = sum(mol_mitm[m[2:]] for m in c)                       # m[2:] enlève le "M:"
    for m in c:
        lignes.append({"cle": m[2:], "communaute": i, "taille_communaute": len(c), "nb_mitm_communaute": nb_mitm_c})
com = pd.DataFrame(lignes)

# pour chaque molécule : le pagerank de son fabricant le plus critique
liens["pagerank_fab"] = liens["fabricant"].map(lambda f: pr["F:" + f])
com = com.merge(liens.groupby("cle")["pagerank_fab"].max().rename("pagerank_fab_max").reset_index(), on="cle")

# contrôle :  avec qui l'amoxicilline est-elle groupée ?
c_amox = com.loc[com["cle"] == "amoxicilline", "communaute"].iloc[0]
voisines = com[com["communaute"] == c_amox]
print("\namoxicilline : communauté", c_amox, "|", len(voisines), "molécules, dont", voisines["nb_mitm_communaute"].iloc[0], "MITM")
print(sorted(voisines["cle"].tolist())[:30])

# 7: mongo : on ajoute les colonnes dans indicateurs_molecules + une collection des fabricants
client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
ops = [UpdateOne({"cle": r["cle"]}, {"$set": {"communaute": int(r["communaute"]),
                                             "taille_communaute": int(r["taille_communaute"]),
                                             "nb_mitm_communaute": int(r["nb_mitm_communaute"]),
                                             "pagerank_fab_max": float(r["pagerank_fab_max"])}})
       for _, r in com.iterrows()] #n° non utilisé, mais on garde l'ordre pour le debug
res = db["indicateurs_molecules"].bulk_write(ops)
print("\nindicateurs_molecules mis à jour :", res.modified_count)
db["fabricants_criticite"].drop()
db["fabricants_criticite"].insert_many(fab.astype(object).to_dict("records"))
print("fabricants_criticite :", db["fabricants_criticite"].count_documents({}))
client.close()

# 8  :  neo4j : on range aussi les résultats dans le graphe (utile pour les captures et Bloom)
with driver.session() as s:
    s.run("UNWIND $l AS x MATCH (f:Fabricant {nom: x.fabricant}) SET f.pagerank = x.pagerank, f.criticite = x.criticite",
          l=fab[["fabricant", "pagerank", "criticite"]].to_dict("records"))
    s.run("UNWIND $l AS x MATCH (mo:Molecule {cle: x.cle}) SET mo.communaute = x.communaute",
          l=[{"cle": r["cle"], "communaute": int(r["communaute"])} for _, r in com.iterrows()])
driver.close()
print("neo4j mis à jour")