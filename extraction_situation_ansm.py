
# on lit les pages ANSM deja telechargées (pages_ansm) et on en sort la situation ville / hôpital
# on ne contacte pas le site ici et on travaille seulement sur les pages gardées en local
#
# ce qui change par rapport à l'ancien code (dans Recuperation_donnees_scraping-ansm.py) :
#   1 on part des liens de la BDPM et pas des fichiers du dossier -> chaque page est reliée à son lien donc à ses CIS
#      (et ça règle l'écart 285 fichiers / 274 pages : les vieux fichiers en trop sont ignorés)
#   2 on attrape aussi les formats sans deux-points ("Tension d'approvisionnement en ville")
#   3 on range les valeurs en catégories (rupture, tension, non impacté...)
#   4 on charge le résultat dans Atlas

import os, hashlib, re, unicodedata
import pandas as pd
from bs4 import BeautifulSoup
from pymongo import MongoClient
from config import MDP_ATLAS


# ---------- 1. les liens de la BDPM ----------
dispo = pd.read_csv("donnees_brut/bdpm-disponibilite.csv", sep=";", encoding="utf-8-sig", dtype={"cis": str})
dispo = dispo.rename(columns={"lien_ansm": "date_remise_dispo", "colonne_8": "lien_ansm"})  # colonnes mal nommées, comme d'hab
liens = dispo["lien_ansm"].dropna().unique()
print("Liens ANSM :", len(liens))


# ---------- 2. petites fonctions ----------
def nom_fichier(lien):
    """même règle que le téléchargement : fin du lien, coupée à 150 caractères + code md5 si trop long"""
    nom = lien.rstrip("/").split("/")[-1]
    if len(nom) > 150:
        nom = nom[:150] + "_" + hashlib.md5(lien.encode()).hexdigest()[:8]
    return nom + ".html"


def chemin_long(chemin):
    """windows limite les chemins à 260 caractères, et nos noms de pages sont longs
    le préfixe \\\\?\\ dit à windows d'accepter les chemins longs (il faut un chemin complet = abspath)
    sur linux (colab) pas besoin, donc on le met seulement sur windows (os.name == "nt")"""
    if os.name == "nt":
        return "\\\\?\\" + os.path.abspath(chemin)
    return chemin


def ouvrir(chemin):
    """ouvre une page html et la donne à BeautifulSoup"""
    with open(chemin_long(chemin), encoding="utf-8") as f:
        return BeautifulSoup(f, "html.parser")


def sans_accents(texte):
    """'À l'hôpital' -> 'a l'hopital' : pour comparer sans se soucier des accents ni des majuscules"""
    texte = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def categorie(valeur):
    """range le texte de l'ANSM dans une catégorie simple
    l'ordre compte : on teste d'abord 'non impacté' sinon 'rupture' pourrait passer avant"""
    if not isinstance(valeur, str):     # case vide (None ou NaN) -> pas de catégorie
        return None
    v = sans_accents(valeur)
    if any(m in v for m in ["non impact", "nom impact", "non concern", "pas d'impact", "distribution normale"]):
        return "non_impacte"        # "nom impactée" = faute de frappe sur une page, on l'attrape quand même
    if "rupture" in v:
        return "rupture"
    if "contingent" in v:
        return "contingentement"    # distribution contingentée = on donne au compte-gouttes
    if "tension" in v:
        return "tension"
    if "remise" in v or "disponib" in v or "retour" in v:
        return "disponible"
    if "arret" in v:
        return "arret"
    return "autre"                  # on regarde à la fin ce qui tombe là


# format sans les ":", ex : "Tension d'approvisionnement en ville" / "Distribution normale à l'hôpital"
# (.+?) = le statut, puis "en ville" ou "à l'hôpital" à la fin de la ligne
SANS_DEUX_POINTS = re.compile(r"^(.+?)\s+(en ville|a l'hopital)\s*[.;]?$")


def extraire(soup):
    """cherche dans les puces (<li>) la situation ville et hôpital d'une page"""
    resultat = {"hopital": None, "ville": None}
    for li in soup.find_all("li"):
        texte = li.get_text(" ", strip=True).replace("’", "'")   # apostrophe courbe -> droite
        t = sans_accents(texte)
        if t.startswith("situation "):            # "Situation en ville : ..." -> "en ville : ..."
            t = t[len("situation "):]

        # formats AVEC deux-points (les 4 formats déjà connus)
        if ":" in t and t.startswith("a l'hopital"):
            resultat["hopital"] = texte.split(":", 1)[1].strip(" ;.")
        elif ":" in t and t.startswith("en ville"):
            resultat["ville"] = texte.split(":", 1)[1].strip(" ;.")

        # formats SANS deux-points, seulement sur des phrases courtes (sinon on attrape n'importe quoi)
        elif ":" not in t and len(t) < 80:
            m = SANS_DEUX_POINTS.match(t)
            if m:
                statut = texte[:len(m.group(1))].strip()          # on garde le texte d'origine, avec accents
                if m.group(2) == "en ville":
                    resultat["ville"] = resultat["ville"] or statut     # "or" : on écrase pas une valeur déjà trouvée
                else:
                    resultat["hopital"] = resultat["hopital"] or statut
    return resultat


# ---------- 3. on lit chaque page, à partir de son lien ----------
lignes = []
for lien in liens:
    chemin = os.path.join("pages_ansm", nom_fichier(lien))
    ligne = {"lien_ansm": lien, "page_trouvee": os.path.exists(chemin_long(chemin))}
    if ligne["page_trouvee"]:
        ligne.update(extraire(ouvrir(chemin)))
    else:
        ligne.update({"hopital": None, "ville": None})   # les 21 pages en 404
    lignes.append(ligne)

situation = pd.DataFrame(lignes)

# corrections à la main : 3 pages où l'info ville/hôpital est dans une phrase et pas dans une puce
# trouvées en cherchant dans le texte complet des pages (verif du 25/11)
# on corrige à la main plutot qu'avec une règle : pour 3 pages une règle serait fragile
# héparine calcique : pas corrigée, la phrase est trop ambiguë
CORRECTIONS = {
    # "contingentement quantitatif en ville. l'hopital et les drom ne sont pas impactes"
    "atropine-0-5-collyre-atropine-sulfate": {"ville": "Contingentement quantitatif", "hopital": "non impacté"},
    # "le circuit hospitalier ainsi que les drom ne sont pas impactes"
    "montelukast-comprime-5-mg-et-10-mg-monte": {"hopital": "non impacté"},
    # "boite de 1: contingentement quantitatif en ville boite de 20: rupture" -> on garde le plus grave
    "neosynephrine-2-5-faure-collyre-en-solut": {"ville": "Rupture (boite de 20), contingentement (boite de 1)"},
}

situation["correction_manuelle"] = False      # par défaut : pas corrigé à la main
for debut, valeurs in CORRECTIONS.items():
    # on retrouve la page avec le début de la fin du lien (le nom de la page)
    masque = situation["lien_ansm"].str.split("/").str[-1].str.startswith(debut)
    for colonne, valeur in valeurs.items():
        situation.loc[masque, colonne] = valeur
    situation.loc[masque, "correction_manuelle"] = True   # tracabilité : on sait ce qui a été touché à la main
    print("Correction manuelle :", debut, "->", masque.sum(), "page(s)")

# on range les valeurs en catégories (APRÈS les corrections, pour que les valeurs corrigées en aient une aussi)
situation["hopital_cat"] = situation["hopital"].map(categorie)
situation["ville_cat"] = situation["ville"].map(categorie)


# ---------- 4. contrôles ----------
print("\nPages trouvées :", situation["page_trouvee"].sum(), "sur", len(situation))
print("Pages avec info hôpital :", situation["hopital"].notna().sum())
print("Pages avec info ville :", situation["ville"].notna().sum())
print("\n--- catégories hôpital ---")
print(situation["hopital_cat"].value_counts(dropna=False).to_string())
print("\n--- catégories ville ---")
print(situation["ville_cat"].value_counts(dropna=False).to_string())

# ce qui tombe dans "autre" : à regarder pour ajouter des règles si besoin
autres = pd.concat([situation.loc[situation["hopital_cat"] == "autre", "hopital"],
                    situation.loc[situation["ville_cat"] == "autre", "ville"]])
print("\n--- valeurs classées 'autre' ---")
print(autres.value_counts().head(15).to_string())


# ---------- 5. on relie aux médicaments (CIS) et au statut BDPM ----------
# un lien peut concerner plusieurs CIS (ex furosémide 20 et 40 mg) -> merge = une ligne par CIS
par_cis = dispo[["cis", "libelle_statut", "lien_ansm"]].merge(situation, on="lien_ansm", how="left")
print("\nLignes par CIS :", len(par_cis))

# hypothèse à vérifier : les pages sans info sont surtout des remises à disposition et des arrêts
sans_info = par_cis["page_trouvee"].eq(True) & par_cis["hopital"].isna() & par_cis["ville"].isna()
print("\n--- statut BDPM des pages SANS info ville/hôpital ---")
print(par_cis.loc[sans_info, "libelle_statut"].value_counts().to_string())


# ---------- 6. sauvegarde + chargement dans Atlas -----
par_cis.to_csv("donnees_brut/situation_ansm_par_cis.csv", sep=";", index=False, encoding="utf-8-sig")

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
client.admin.command("ping")
print("\nConnexion OK")
collection = client["penuries_medicaments"]["situation_ansm"]
par_cis = par_cis.astype(object).where(par_cis.notna(), None)   # NaN -> null
collection.delete_many({})                                      # on vide avant pour pouvoir relancer
collection.insert_many(par_cis.to_dict("records"))
collection.create_index("cis")
print("situation_ansm :", collection.count_documents({}), "documents")
client.close()


# verifs faites le 25/11 : les pages sans info ne parlent vraiment pas de ville/hopital (118 sur 127)
# sauf 3 pages où l'info est dans une phrase -> corrigées à la main plus haut

# # verif : pages "Tension" sans info -> l'info est elle ailleurs que dans les puces (<li>) ?
# # on regarde 5 pages et tous les éléments qui parlent de ville ou d'hôpital (paragraphes, titres, tableaux...)
# a_voir = par_cis.loc[sans_info & par_cis["libelle_statut"].eq("Tension d'approvisionnement"), "lien_ansm"].unique()[:5]
# for lien in a_voir:
#     soup = ouvrir(os.path.join("pages_ansm", nom_fichier(lien)))
#     print("\n---", lien.split("/")[-1][:60])
#     for el in soup.find_all(["p", "li", "td", "h2", "h3", "strong"]):
#         t = el.get_text(" ", strip=True)
#         if "ville" in sans_accents(t) or "hopital" in sans_accents(t):
#             print("   ", el.name, "|", t[:150])   # el.name = le type de balise (p, li, td...)
#
# # verif complète : on cherche "ville" ou "hôpital" dans le texte de la page (pas seulement certaines balises)
# # sur toutes les pages sans info, pas seulement 5, c'est plus long mais ça permet de voir si on a raté des infos
# pages_sans_info = par_cis.loc[sans_info, "lien_ansm"].unique()
# trouve = 0
# for lien in pages_sans_info:
#     texte = sans_accents(ouvrir(os.path.join("pages_ansm", nom_fichier(lien))).get_text(" ", strip=True))
#     for mot in ["en ville", "a l'hopital", "hospitalier"]:
#         position = texte.find(mot)          # find : position du mot dans le texte, -1 si absent
#         if position != -1:
#             trouve += 1
#             # on affiche le mot avec un peu de texte autour pour comprendre le contexte
#             print(lien.split("/")[-1][:40], "|", texte[max(0, position - 60):position + 60])
#             break                           # une seule fois par page suffit
# print("\nPages sans info qui contiennent quand même un de ces mots :", trouve, "sur", len(pages_sans_info))