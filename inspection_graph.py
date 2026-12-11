# avant de construire le graphe : on regarde la forme des champs utiles --

# titulaire (le labo) et groupes_generiques : texte ? liste ? dictionnaire ?

from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# on prend un médicament qui a un groupe générique, pour bien voir les champs
m = db["medicaments"].find_one({"groupes_generiques.0": {"$exists": True}})
for champ in ["cis", "denomination", "titulaire", "groupes_generiques", "mitm",
              "commercialise", "atc5_open_medic", "cles_molecule"]:
    print(champ, "|", type(m.get(champ)).__name__, "|", m.get(champ))

# combien de médicaments commercialisés ? (pour savoir si on met tout dans le graphe)
print("\nmedicaments :", db["medicaments"].count_documents({}))
print("commercialisés :", db["medicaments"].count_documents({"commercialise": True}))

client.close()


# titulaire : texte
# groupes_generiques : liste de dictionnaires (1 par groupe générique)
# cle molecule : liste de dictionnaires (1 par molécule)
# on va aussi  commercialisé : booléen, pour savoir si on met tout dans le graphe ou juste les commercialisés...