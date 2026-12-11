# /// Scraping ANSM : étape 1, télécharger les pages:
import os, time, requests, hashlib
import pandas as pd
from bs4 import BeautifulSoup # ordres des blocs sans importance pour les outils
from collections import Counter

from collections import Counter
# 1 On lit les liens ANSM depuis le fichier BDPM
#dispo = pd.read_csv("bdpm-disponibilite.csv", sep=";", encoding="utf-8-sig", dtype={"cis": str}) #plus le bon
dispo = pd.read_csv("donnees_brut/bdpm-disponibilite.csv", sep=";", encoding="utf-8-sig", dtype={"cis": str})  # un peu de rangement
dispo = dispo.rename(columns={"lien_ansm": "date_remise_dispo", "colonne_8": "lien_ansm"})

# 2 Chaque lien une seule fois (plusieurs médicaments partagent le même lien)
liens = dispo["lien_ansm"].dropna().unique()
print("Pages à lire :", len(liens))

# 3 Dossier où on range les pages brutes
os.makedirs("pages_ansm", exist_ok=True)

# 4 on se présente au site
entete = {"User-Agent": "Projet etudiant AJC - Elise Droneaud"}
# boucle mise en commentaire : scraping déjà fait (pages dans pages_ansm), pour ne pas re-télécharger
# 5 ttest sur 5 pages seulement
#for lien in liens[:5]: #on fait d'abord le test sur 5 pages

# 5 ttest sur 5 pages seulement
#for lien in liens[:5]: #on fait d'abord le test sur 5 pages
#erreurs = []   # liste des liens qui n'ont pas marché (ex erreurs 404)
#for lien in liens: #on fait sur tout ensuite

    # nom = lien.rstrip("/").split("/")[-1] + ".html"    # nom du fichier = fin du lien nom trop long
    #on gare nom = lien.rstrip("/").split("/")[-1]              # fin du lien
    #if len(nom) > 150:                                 # nom trop long pour Windows
    #     nom = nom[:150] + "_" + hashlib.md5(lien.encode()).hexdigest()[:8]
    # nom = nom + ".html" #nom moins long
    #
    # chemin = os.path.join("pages_ansm", nom)
    # if os.path.exists(chemin):                         # déjà téléchargée : on continue
    #     continue
    # r = requests.get(lien, headers=entete, timeout=30) # on télécharge la page
    # if r.status_code == 200:                           # 200 = la page a bien répondu
    #     with open(chemin, "w", encoding="utf-8") as f:
    #         f.write(r.text)
    #     print("OK :", nom)
    # else:
    #     print("Erreur", r.status_code, lien)
    #     erreurs.append({"lien": lien, "code": r.status_code}) # on visualise les erreus
    # time.sleep(3)                                      # pause de 3 secondes pour ne pas être déco
# pages manquantes (calculé à partir des fichiers, sans contacter le site)
manquants = []
for lien in liens:
    nom = lien.rstrip("/").split("/")[-1]
    if len(nom) > 150:
        nom = nom[:150] + "_" + hashlib.md5(lien.encode()).hexdigest()[:8]
    if not os.path.exists(os.path.join("pages_ansm", nom + ".html")):
        manquants.append(lien)

pd.DataFrame({"lien": manquants}).to_csv("erreurs_scraping.csv", sep=";", index=False, encoding="utf-8-sig")
print("Pages manquantes :", len(manquants))

# contrôle des formats : tous les débuts de ligne qui parlent d'hôpital ou de ville
from collections import Counter

debuts = Counter()
for nom in os.listdir("pages_ansm"):
    with open(os.path.join("pages_ansm", nom), encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")
    for li in soup.find_all("li"):
        t = li.get_text(" ", strip=True).replace("’", "'")
        if ":" in t and ("hôpital" in t.lower() or "ville" in t.lower()):
            debuts[t.split(":", 1)[0].strip()] += 1   # texte avant les deux-points

for debut, nb in debuts.most_common(30):
    print(nb, "|", debut)

# ===== Scraping ANSM : étape 2, extraire ville / hôpital =====
from bs4 import BeautifulSoup

resultats = []
for nom in os.listdir("pages_ansm"):
    with open(os.path.join("pages_ansm", nom), encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")
    ligne = {"page": nom, "hopital": None, "ville": None}
    for li in soup.find_all("li"):
        texte = li.get_text(" ", strip=True).replace("’", "'")   # apostrophe courbe → droite
        t = texte.lower()
        if t.startswith("situation "):          # 2e format : "Situation à l'hôpital : ..."
            t = t[len("situation "):]
        if t.startswith("à l'hôpital") and ":" in t:
            ligne["hopital"] = texte.split(":", 1)[-1].strip(" ;")
        elif t.startswith("en ville") and ":" in t:
            ligne["ville"] = texte.split(":", 1)[-1].strip(" ;")
    resultats.append(ligne)

situation = pd.DataFrame(resultats)
print(situation[["hopital", "ville"]])

# sauvegarde du résultat
situation.to_csv("situation_ansm.csv", sep=";", index=False, encoding="utf-8-sig")
print("Pages avec info hôpital :", situation["hopital"].notna().sum())
print("Pages avec info ville :", situation["ville"].notna().sum())

# contrôle : ce que contient chaque page
for nom in os.listdir("pages_ansm"):
    with open(os.path.join("pages_ansm", nom), encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")
    print("\n---", nom[:50])
    for li in soup.find_all("li"):
        t = li.get_text(" ", strip=True)
        if "hôpital" in t.lower() or "ville" in t.lower():
            print("   ", t[:100])

# pages sans info ville ni hôpital
vides = situation[situation["hopital"].isna() & situation["ville"].isna()]
print("Pages sans info :", len(vides), "sur", len(situation))
print(vides["page"].head(5).tolist())