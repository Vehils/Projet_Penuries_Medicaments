# détection des molécules coupées en plusieurs clés (comme darunavir / darunavir ethanolate)
# idée : une clé de plusieurs mots dont une partie existe aussi comme clé seule = doublon possible
# le script ne corrige rien : il fait une liste, on la relit à la main avant de toucher à CORRECTIONS_CLES

# 1 : les imports
from itertools import combinations
from collections import defaultdict
import pandas as pd
from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 2:  les clés, et combien de médicaments contiennent chacune (pour juger de l'importance)
nb_med = defaultdict(int)
# for med in db["medicaments"].find({}, {"cles_molecule": 1}):  # perimetre choisi non respecté
for med in db["medicaments"].find({"perimetre": True}, {"cles_molecule": 1}):   # périmètre : sans homéopathie ni phyto
    for c in med.get("cles_molecule") or []:
        nb_med[c] += 1
cles = set(nb_med)
print("clés :", len(cles))

# 3 : pour chaque clé de 2 mots ou plus : ses sous-parties qui sont aussi des clés
# les mots d'une clé sont triés par ordre alphabétique -> une sous-partie aussi, on peut comparer directement
IONS = {"sodium", "potassium", "calcium", "magnesium", "zinc", "fer", "lithium"}
candidats = []
for c in cles:
    mots = c.split()
    if len(mots) < 2:
        continue
    for n in range(len(mots) - 1, 0, -1):     # on commence par les plus grandes sous-parties
        trouve = False
        for sous in combinations(mots, n):
            courte = " ".join(sous)
            # si la partie trouvée n'est qu'un ion (bicarbonate sodium -> sodium) : c'est voulu, on ne signale pas
            if courte in cles and not set(sous) <= IONS:
                en_plus = " ".join(m for m in mots if m not in sous)
                candidats.append({"mot_en_plus": en_plus, "cle_longue": c, "cle_courte": courte,
                                  "nb_med_longue": nb_med[c], "nb_med_courte": nb_med[courte]})
                trouve = True
        if trouve:
            break                              # on garde seulement la plus grande sous-partie trouvée
print("doublons possibles :", len(candidats))

# 4 :regroupés par mot en plus : un mot qui revient souvent (disodium, lactobionate...) = sans doute un sel
df = pd.DataFrame(candidats)
df["nb_meme_mot"] = df.groupby("mot_en_plus")["cle_longue"].transform("count")
df = df.sort_values(["nb_meme_mot", "mot_en_plus", "nb_med_longue"], ascending=[False, True, False])
for mot, groupe in df.groupby("mot_en_plus", sort=False):
    print(f"\n[{mot}] ({len(groupe)})")
    for _, r in groupe.iterrows():
        print(f"   {r['cle_longue']} ({r['nb_med_longue']} méd.)  ->  {r['cle_courte']} ({r['nb_med_courte']} méd.)")

# 5 : on garde aussi la liste dans un fichier, pour la relire tranquillement (colonne "decision" à remplir)
df["decision"] = ""
df.to_csv("doublons_cles_a_relire.csv", index=False, sep=";", encoding="utf-8-sig")
print("\nfichier : doublons_cles_a_relire.csv")
client.close()