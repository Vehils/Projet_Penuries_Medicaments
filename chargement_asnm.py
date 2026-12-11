# chargement_ansm.py
# etape 2.b : on harmonise les fichiers excel ANSM 2019-2025 et on les charge dans Atlas
#
# le probleme : les fichiers ne sont pas contruits de façon identique selon les années
#   - 2019, 2020, 2021  : Date Signalement, Laboratoire, Spécialité, DCI   -> pas de code CIP
#   - 2022 à 2025      : Date de déclaration, Nom Laboratoire, CIP, Nom, DCI  -> on peut faire CIP13 -> CIS
# donc on renomme de façon identtique et on met tout dans un même collection

from pathlib import Path
import pandas as pd        # read_excel utilise openpyxl en coulisse pour ouvrir les .xlsx
from pymongo import MongoClient
from config import MDP_ATLAS   # mdp dans config.py, jamais sur github

DOSSIER = Path("donnees_brut")
ANSM = DOSSIER / "ansm"        # les 5 fichiers excel sont rangés là


# ---------- 1. ou lire chaque année ----------
# une ligne  = une année : (année, fichier, onglet, ligne des titres)
# en 2019 et 2020 il y a 4 lignes de texte avant les titres -> titres sur la 5e ligne
# pandas compte à partir de 0 donc 5e ligne = header=4
# le fichier 2021-2022-2023 a un onglet par année donc il revient 3 fois
SOURCES = [
    (2019, "20211018-signalements-ruptures-de-stock-2019.xlsx", "Feuil1", 4),
    (2020, "20210909-signalements-ruptures-de-stock-2020-4.xlsx", "Signalements 2020", 4),
    (2021, "20251016-rs-liste-medicaments-2021-2022-2023.xlsx", "2021", 0),
    (2022, "20251016-rs-liste-medicaments-2021-2022-2023.xlsx", "2022", 0),
    (2023, "20251016-rs-liste-medicaments-2021-2022-2023.xlsx", "2023", 0),
    (2024, "20260401-rs-liste-ruptures-medicaments-2024.xlsx", "Feuil1", 0),
    (2025, "20260401-rs-liste-ruptures-medicaments-2025.xlsx", "Feuil1", 0),
]
# l'onglet "total par annee" on le prend pas : il affiche 0 partout (formules pas calculées)

# les 2 façons d'ecrire les titres -> un seul nom pour chaque colonne
RENOMMER = {
    "Date Signalement": "date_declaration",      # ancien format
    "Date de déclaration": "date_declaration",   # nouveau format
    "Laboratoire": "laboratoire",
    "Nom Laboratoire": "laboratoire",
    "Spécialité": "nom",
    "Nom": "nom",
    "CIP": "cip13",                              # seulement à partir de 2022
    "DCI": "dci",                                # la molécule
}
# les colonnes qu'on veut garder à la fin, dans cet ordre
COLONNES = ["date_declaration", "laboratoire", "cip13", "nom", "dci"]


# ---------- 2. lecture et harmonisation, année par année ----------
morceaux = []                  # on range ici le tableau de chaque année, on les colle après
for annee, fichier, onglet, ligne_titres in SOURCES:
    # dtype=str : tout en texte, sinon excel transforme les CIP en nombres
    df = pd.read_excel(ANSM / fichier, sheet_name=onglet, header=ligne_titres, dtype=str)
    df.columns = df.columns.str.strip()         # il y a parfois des espaces cachés dans les titres
    df = df.rename(columns=RENOMMER)            # on met les mêmes noms partout
    df = df.reindex(columns=COLONNES)           # reindex : garde nos 5 colonnes, et crée cip13 vide pour 2019-2021
    df = df.dropna(how="all")                   # on vire les lignes complètement vides en bas du tableau
    df["annee_fichier"] = annee                 # on garde de quelle année vient la ligne
    df["source"] = f"{fichier} / {onglet}"      # tracabilité : quel fichier, quel onglet
    print(f"{annee} : {len(df)} signalements lus")
    morceaux.append(df)

# concat : on colle les 7 tableaux les uns sous les autres
# ignore_index=True : on renumérote les lignes de 0 à la fin
ansm = pd.concat(morceaux, ignore_index=True)
print("Total :", len(ansm))


# ---------- 3. nettoyage ----------
# texte -> vraie date (errors="coerce" : si illisible ça devient vide au lieu de planter)
ansm["date_declaration"] = pd.to_datetime(ansm["date_declaration"], errors="coerce")

# CIP13 = 13 chiffres
# excel l'a parfois gardé comme un nombre à virgule ("3400937152778.0") donc on enleve le .0 à la fin
ansm["cip13"] = ansm["cip13"].str.replace(r"\.0$", "", regex=True).str.strip()
# si ce n'est pas exactement 13 chiffres, on met vide (None) : on garde pas un code faux
ansm.loc[~ansm["cip13"].str.fullmatch(r"\d{13}", na=False), "cip13"] = None

# laboratoire : "Teva Santé" et "TEVA SANTE" même labo
# on garde le nom d'origine avec une version harmonisée pour compter
ansm["laboratoire"] = ansm["laboratoire"].str.strip()
ansm["laboratoire_norm"] = (ansm["laboratoire"].str.upper()        # tout en majuscules
                            .str.normalize("NFKD")                  # sépare la lettre et l'accent (é -> e + ´)
                            .str.encode("ascii", "ignore")          # on jette les accents
                            .str.decode("ascii")                    # et on revient à du texte normal
                            .str.replace(r"\s+", " ", regex=True))  # plusieurs espaces -> un seul

# DCI : en 2023 plusieurs molécules sont collées avec "|" (ex "indapamide|périndopril arginine")
# on garde le texte d'origine + une vraie liste pour MongoDB
ansm["dci"] = ansm["dci"].str.strip()
ansm["dci_liste"] = ansm["dci"].str.split("|").map(
    lambda l: [x.strip() for x in l] if isinstance(l, list) else None)   # si DCI vide, pas de liste


# ---------- 4. lien CIP13 -> CIS avec les presentations de la BDPM ----------
# presentations = une ligne par boite, avec son cip13 et le cis du médicament
presentations = pd.read_csv(DOSSIER / "bdpm-presentations.csv", sep=";",
                            encoding="utf-8-sig", dtype=str, usecols=["cis", "cip13"])
presentations = presentations.drop_duplicates("cip13")    # sécurité : un CIP13 = une seule boite
cip_vers_cis = presentations.set_index("cip13")["cis"]    # une sorte de dictionnaire cip13 -> cis
# map :  pour chaque cip13 on va chercher son cis (vide si pas trouvé ou si pas de cip)
ansm["cis"] = ansm["cip13"].map(cip_vers_cis)


# ---------- 5. contrôles  -
# par année : combien de lignes, combien avec un CIP, combien reliées à un CIS
print("\n--- Contrôles par année ---")
controle = ansm.groupby("annee_fichier").agg(
    signalements=("nom", "size"),          # size compte toutes les lignes
    avec_cip=("cip13", "count"),           # count compte seulement les cases remplies
    relies_cis=("cis", "count"),
    dates_illisibles=("date_declaration", lambda s: s.isna().sum()),
)
controle["%_relies"] = (100 * controle["relies_cis"] / controle["signalements"]).round(1)
print(controle.to_string())

# la date doit tomber dans l'année du fichier: sinon on le note (on supprime rien)
decalees = ansm["date_declaration"].dt.year != ansm["annee_fichier"]
print("\nDates dont l'année ne correspond pas au fichier :", (decalees & ansm["date_declaration"].notna()).sum())

# CIP présent mais pas trouvé dans la BDPM , sans doute des médicaments retirés depuis
introuvables = ansm["cip13"].notna() & ansm["cis"].isna()
print("CIP introuvables dans la BDPM :", introuvables.sum())
print(ansm.loc[introuvables, ["annee_fichier", "cip13", "nom"]].head(5).to_string())

# doublons : même date + même CIP + même nom
doublons = ansm.duplicated(subset=["date_declaration", "cip13", "nom"]).sum()
print("\nLignes en double (même date, même CIP, même nom) :", doublons)
# combien de labos avant / après harmonisation (si ça baisse, l'harmonisation sert à qqch)
print("Laboratoires différents : brut", ansm["laboratoire"].nunique(),
      "| harmonisés", ansm["laboratoire_norm"].nunique())


# ---------- 6. chargement dans Atlas ----------
client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
client.admin.command("ping")
print("\nConnexion OK")
collection = client["penuries_medicaments"]["signalements_ansm"]   # nouvelle collection, créée toute seule

ansm = ansm.astype(object).where(ansm.notna(), None)  # cases vides (NaN, NaT) -> null dans MongoDB
collection.delete_many({})                            # on vide avant, pour pouvoir relancer sans doublons
collection.insert_many(ansm.to_dict("records"))       # une ligne du tableau = un document
# index pour chercher vite par médicament, par boite ou par date
for champ in ["cis", "cip13", "date_declaration"]:
    collection.create_index(champ)
print("signalements_ansm :", collection.count_documents({}), "documents")

client.close()