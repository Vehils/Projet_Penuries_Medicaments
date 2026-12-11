# inspection_ansm.py
# Etape 2.a : ron regarde les fichiers Excel ANSM AVANT de les nettoyer.
# les fichiers ne se ressemblent pas : titres pas toujours sur la 1re ligne, plusieurs onglets...
# donc on ne suppose rien : pour chaque onglet, on affiche les premières lignes BRUTES.

from pathlib import Path
import pandas as pd        # read_excel utilise openpyxl en coulisses pour ouvrir les .xlsx
                           # installation (une seule fois dans le terminal du projet) : pip install openpyxl

DOSSIER = Path("donnees_brut") / "ansm"

fichiers = sorted(DOSSIER.glob("*.xls*"))          # .xls et .xlsx
if not fichiers:
    print(f"Aucun fichier Excel trouvé dans {DOSSIER.resolve()}")

for fichier in fichiers:
    print("=" * 70)
    print(f"FICHIER : {fichier.name}")
    print("=" * 70)

    # sheet_name=None : on lit TOUS les onglets d'un coup (un dictionnaire nom -> tableau)
    # header=None : on ne dit pas à pandas où sont les titres, on veut voir le fichier tel quel
    # nrows=8 : seulement les 8 premières lignes, pour aller vite
    onglets = pd.read_excel(fichier, sheet_name=None, header=None, nrows=8, dtype=str)
    print(f"Onglets : {list(onglets.keys())}")

    for nom_onglet, df in onglets.items():
        print(f"\n--- Onglet : {nom_onglet} ---")
        with pd.option_context("display.max_columns", None, "display.width", 250,
                               "display.max_colwidth", 40):
            print(df)

    # nombre total de lignes par onglet (lecture complète, mais seulement pour compter)
    tailles = pd.read_excel(fichier, sheet_name=None, header=None, usecols=[0])
    for nom_onglet, df in tailles.items():
        print(f"Lignes dans l'onglet {nom_onglet} : {len(df)}")
    print()