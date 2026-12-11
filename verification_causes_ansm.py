# # ---- verif rapide : est ce que les pages ansm donnent la cause des ruptures ? ------
# # on regarde dans situation_ansm si le texte parle de production, de demande...
# # c'est juste un test, on ne modifie rien dans la base
#
# import re
# from pymongo import MongoClient
# from config import MDP_ATLAS
#
# client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
# situation = client["penuries_medicaments"]["situation_ansm"]
#
# # 1- on regarde d'abord quels champs il y a dans un document
# exemple = situation.find_one()
# print("---- champs d'un document ----")
# for cle, valeur in exemple.items():
#     print(cle, ":", str(valeur)[:80])
#
# # 2- les mots qu'on cherche pour chaque cause (en minuscules)
# CAUSES = {
#     "production": r"production|fabrication|fabricant|usine|site de|capacit",
#     "demande": r"demande|consommation",
#     "matiere_premiere": r"mati[eè]re premi[eè]re|principe actif",
#     "qualite": r"qualit[eé]|d[eé]faut|non.conformit",
#     "approvisionnement": r"approvisionnement",
# }
#
# # 3- on colle tout le texte du document ensemble (comme ça pas besoin de connaitre le nom du champ)
# compte = {cause: 0 for cause in CAUSES}
# exemples = {cause: [] for cause in CAUSES}
# nb_docs = 0

# for doc in situation.find():
#     nb_docs += 1
#     texte = " ".join(str(v) for v in doc.values() if isinstance(v, str)).lower()
#     for cause, motif in CAUSES.items():
#         trouve = re.search(motif, texte)
#         if trouve:
#             compte[cause] += 1
#             # on garde 2 exemples avec un peu de texte autour, pour vérifier à la main
#             if len(exemples[cause]) < 2:
#                 debut = max(trouve.start() - 60, 0)
#                 exemples[cause].append(texte[debut:trouve.end() + 60])
#
# # 4- les résultats
# print("\n---- nombre de pages qui parlent de chaque cause (sur", nb_docs, ") ----")
# for cause in CAUSES:
#     print(cause, ":", compte[cause])
#
# print("\n---- exemples ----")
# for cause in CAUSES:
#     print("\n#", cause)
#     for e in exemples[cause]:
#         print("  ...", e, "...")
#
# client.close()


# verif rapide v2 : les causes dans le texte des pages ansm scrapées  et on croise les doigts
# le texte n'est pas dans mongo, donc on lit directement les fichiers html du dossier pages_ansm
# c'est juste un test, on ne modifie rien

import os, re, glob

# 1- on cherche le dossier pages_ansm (à la racine ou dans donnees_brut)
dossiers = glob.glob("pages_ansm") + glob.glob("donnees_brut/pages_ansm")
print("dossier trouvé :", dossiers)
dossier = os.path.abspath(dossiers[0])

# 2- les fichiers (préfixe \\?\ pour les noms trop longs sous windows)
fichiers = os.listdir("\\\\?\\" + dossier)
print("nombre de fichiers :", len(fichiers))

# 3- les mots qu'on cherche (sans "approvisionnement" qui est dans tous les statuts)
CAUSES = {
    "production": r"production|fabrication|usine|capacit",
    "demande": r"demande|consommation",
    "matiere_premiere": r"mati[eè]re premi[eè]re|principe actif",
    "qualite": r"d[eé]faut de qualit|non.conformit",
}

compte = {cause: 0 for cause in CAUSES}
exemples = {cause: [] for cause in CAUSES}

for nom in fichiers:
    with open("\\\\?\\" + os.path.join(dossier, nom), encoding="utf-8", errors="ignore") as f:
        html = f.read()
    # on enlève les balises html et les espaces en trop pour garder juste le texte
    texte = re.sub(r"<[^>]+>", " ", html)
    texte = re.sub(r"\s+", " ", texte).lower()
    for cause, motif in CAUSES.items():
        trouve = re.search(motif, texte)
        if trouve:
            compte[cause] += 1
            if len(exemples[cause]) < 3:
                debut = max(trouve.start() - 80, 0)
                exemples[cause].append(texte[debut:trouve.end() + 80])

# 4- résultats
print("\n---- pages qui parlent de chaque cause (sur", len(fichiers), ") ----")
for cause in CAUSES:
    print(cause, ":", compte[cause])

print("\n---- exemples ----")
for cause in CAUSES:
    print("\n#", cause)
    for e in exemples[cause]:
        print("  ...", e, "...")

#on va chercher alors sur le champ cause que l'ansm met sur certaines pages
import html as h
from collections import Counter

toutes_causes = Counter()
nb_pages_avec_cause = 0

for nom in fichiers:
    with open("\\\\?\\" + os.path.join(dossier, nom), encoding="utf-8", errors="ignore") as f:
        texte = re.sub(r"<[^>]+>", " ", f.read())
    texte = h.unescape(texte)                      # on remet les accents (&eacute; -> é)
    texte = re.sub(r"\s+", " ", texte).lower()
    trouve = re.search(r"causes?\s*:\s*([^;]+)", texte)
    if trouve:
        nb_pages_avec_cause += 1
        # une page peut avoir plusieurs causes séparées par des virgules
        for c in trouve.group(1).split(","):
            toutes_causes[c.strip()] += 1

print("\n---- champ causes ----")
print("pages avec un champ causes :", nb_pages_avec_cause, "sur", len(fichiers))
for cause, n in toutes_causes.most_common():
    print(n, ":", cause)

#causes ANSM : 13 pages sur 285, trop peu pour le modèle