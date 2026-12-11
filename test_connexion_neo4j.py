# en 1er dans le terminal : pip install neo4j

#test : est ce que python arrive à parler à neo4j ?
# on se connecte à l'instance locale "penuries" (neo4j desktop) et on fait une toute petite requete cypher

from neo4j import GraphDatabase
from config import NEO4J_URI, NEO4J_USER, NEO4J_MDP

# 1: on ouvre la connexion #note à moi meme: il faut démarrer l'instance.. sinon çà ne fonctionne pas
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_MDP))
driver.verify_connectivity()          # si ça ne marche pas, une erreur s'affiche ici
print("connexion ok")

# 2: une petite requete cypher : combien de noeuds dans la base (normalement 0, elle est vide)
with driver.session() as session:
    resultat = session.run("MATCH (n) RETURN count(n) AS nb")
    print("noeuds dans la base :", resultat.single()["nb"])

# 3: et on ferme
driver.close()