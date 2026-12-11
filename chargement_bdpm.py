# chargement_bdpm.py
# Étape 1.b : nettoyer les fichiers BDPM et les charger dans MongoDB Atlas.
# Une collection par fichier, + une collection de métadonnées (dates des sources).
# Le script peut être relancé : chaque collection est vidée avant d'être rechargée.

import csv                          # pour lire le fichier MITM sans se tromper sur les guillemets
import html                         # pour décoder le HTML des informations importantes (&ecirc; → ê)
import json                         # pour lire bdpm-resume.json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from pymongo import MongoClient
from config import MDP_ATLAS        # mot de passe rangé dans config.py (jamais sur GitHub)

DOSSIER = Path("donnees_brut")
DB_NOM = "penuries_medicaments"     # nouvelle base, propre, pour tout le projet


# ---------- 1. Connexion à Atlas ----------
client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
client.admin.command("ping")
print("Connexion OK")
db = client[DB_NOM]


# ---------- 2. Fonctions utiles ----------
def lire_csv(nom_fichier):
    """Lit un CSV BDPM : séparateur ;, utf-8-sig, tout en texte (pour garder les zéros au début)."""
    return pd.read_csv(DOSSIER / nom_fichier, sep=";", encoding="utf-8-sig", dtype=str)


def charger(nom_collection, df):
    """Vide la collection, charge le DataFrame, crée un index sur cis, affiche le nombre de documents."""
    df = df.astype(object).where(df.notna(), None)    # NaN → null dans MongoDB
    collection = db[nom_collection]
    collection.delete_many({})                         # pour pouvoir relancer le script
    collection.insert_many(df.to_dict("records"))
    if "cis" in df.columns:
        collection.create_index("cis")                 # recherches et jointures ($lookup) plus rapides
    print(f"{nom_collection} : {collection.count_documents({})} documents")


# ---------- 3. Spécialités : une ligne par médicament ----------
specialites = lire_csv("bdpm-specialites.csv")
specialites["date_amm"] = pd.to_datetime(specialites["date_amm"], errors="coerce")
# "cutanée;orale;sublinguale" → ["cutanée", "orale", "sublinguale"] : une vraie liste dans MongoDB
specialites["voies_administration"] = specialites["voies_administration"].str.split(";")
specialites["titulaires"] = specialites["titulaires"].str.strip()
specialites["surveillance_renforcee"] = specialites["surveillance_renforcee"].eq("Oui")
charger("specialites", specialites)


# ---------- 4. Compositions : plusieurs substances par médicament ----------
# On ne transforme rien ici. Attention pour plus tard : SA (substance active) et FT (fraction
# thérapeutique) d'un même composant sont reliées par numero_liaison → ne pas compter deux fois.
compositions = lire_csv("bdpm-compositions.csv")
charger("compositions", compositions)


# ---------- 5. Génériques : les groupes de médicaments substituables ----------
generiques = lire_csv("bdpm-generiques.csv")
for col in ["type_generique", "numero_tri"]:
    generiques[col] = pd.to_numeric(generiques[col], errors="coerce")
charger("generiques", generiques)


# ---------- 6. Présentations (= CIS_CIP) : une ligne par boîte, avec le CIP13 ----------
presentations = lire_csv("bdpm-presentations.csv")
presentations["date_declaration_commercialisation"] = pd.to_datetime(
    presentations["date_declaration_commercialisation"], errors="coerce")
for col in ["prix_medicament", "prix_public", "honoraires_dispensation"]:
    presentations[col] = pd.to_numeric(presentations[col], errors="coerce")
# "oui" / "non" → True / False : agréé pour les collectivités (hôpitaux)
presentations["agrement_collectivites"] = presentations["agrement_collectivites"].eq("oui")
charger("presentations", presentations)


# ---------- 7. Conditions de prescription : plusieurs par médicament ----------
conditions = lire_csv("bdpm-conditions-prescription.csv")
# repère simple pour le modèle : la condition parle-t-elle d'usage ou de prescription hospitalière ?
conditions["hospitalier"] = conditions["condition_prescription_delivrance"].str.contains(
    "hospitali", case=False, na=False)
charger("conditions_prescription", conditions)


# ---------- 8. Informations importantes : on extrait le titre et le lien du HTML ----------
infos = lire_csv("bdpm-informations-importantes.csv")
for col in ["date_debut", "date_fin"]:
    infos[col] = pd.to_datetime(infos[col], errors="coerce")
# le lien est entre href='...' ; le titre est entre > et </a>
infos["lien"] = infos["texte_et_lien"].str.extract(r"href='([^']+)'", expand=False)
infos["titre"] = infos["texte_et_lien"].str.extract(r">([^<]+)</a>", expand=False).map(
    lambda t: html.unescape(t).strip() if isinstance(t, str) else t)
# alerte liée à l'approvisionnement : rupture, ou tension(s) d'approvisionnement
infos["alerte_appro"] = infos["texte_et_lien"].str.contains(
    r"rupture|tensions? d.approvisionnement", case=False, na=False)
infos = infos.drop(columns=["texte_et_lien"])          # le HTML brut ne sert plus
charger("informations_importantes", infos)


# ---------- 9. MITM : fichier officiel, tabulations, sans en-tête, encodage windows-1252 ----------
mitm = pd.read_csv(DOSSIER / "CIS_MITM.txt", sep="\t", header=None,
                   encoding="cp1252", dtype=str, quoting=csv.QUOTE_NONE)
mitm.columns = ["cis", "code_atc", "denomination", "titulaire", "exploitant", "date", "lien_bdpm"]
mitm = mitm.apply(lambda col: col.str.strip())        # enlève les espaces autour des valeurs
# la date est au format français jour/mois/année (son sens exact reste à vérifier)
mitm["date"] = pd.to_datetime(mitm["date"], format="%d/%m/%Y", errors="coerce")
# niveau ATC : 5 caractères = groupe (ex. A02AH), 7 caractères = substance (ex. A02BC01)
mitm["niveau_atc"] = mitm["code_atc"].str.len()
charger("mitm", mitm)


# ---------- 10. Métadonnées : d'où viennent les données et de quand elles datent ----------
with open(DOSSIER / "bdpm-resume.json", encoding="utf-8") as f:
    resume = json.load(f)
telechargement = datetime.now(timezone.utc)
meta = []
for nom, infos_fichier in resume["fichiers"].items():
    meta.append({"fichier": infos_fichier["fichier"],
                 "source_officielle": infos_fichier["source"],
                 "lignes": infos_fichier["lignes"],
                 "mise_a_jour": infos_fichier["miseAJour"],
                 "converti_le": resume["converti"],
                 "charge_le": telechargement})
# le MITM ne vient pas de la conversion : date relevée sur la page de téléchargement
meta.append({"fichier": "CIS_MITM.txt", "source_officielle": "CIS_MITM.txt",
             "lignes": len(mitm), "mise_a_jour": "2026-10-13",
             "converti_le": None, "charge_le": telechargement})
charger("metadonnees_sources", pd.DataFrame(meta))


# ---------- 11. Contrôles : les fichiers se relient-ils bien par le CIS ? ----------
cis_spe = set(specialites["cis"])
print("\n--- Contrôles de liaison (par rapport aux spécialités) ---")
for nom, df in [("compositions", compositions), ("generiques", generiques),
                ("presentations", presentations), ("conditions", conditions),
                ("informations", infos), ("mitm", mitm)]:
    cis = set(df["cis"])
    absents = cis - cis_spe
    print(f"{nom} : {len(cis)} CIS, dont {len(absents)} absents des spécialités")

sans_compo = cis_spe - set(compositions["cis"])
sans_presentation = cis_spe - set(presentations["cis"])
print(f"Spécialités sans composition : {len(sans_compo)}")
print(f"Spécialités sans présentation : {len(sans_presentation)}")
print("  dont état de commercialisation :")
print(specialites.loc[specialites["cis"].isin(sans_presentation), "etat_commercialisation"]
      .value_counts().to_string())

print(f"\nInformations importantes liées à l'approvisionnement : "
      f"{infos.loc[infos['alerte_appro'], 'cis'].nunique()} CIS")
print(f"MITM par niveau ATC :\n{mitm['niveau_atc'].value_counts().to_string()}")

client.close()
