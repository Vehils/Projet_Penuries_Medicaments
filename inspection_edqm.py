# inspection du fichier EDQM (certificats CEP) nomme web texte
# on regarde juste ce qu'il y a dedans avant de le relier aux molécules

# 1 : les imports
import glob   # pour trouver le fichier sans taper son nom exact
import pandas as pd

# 2    :on cherche le fichier dans donnees_brut/edqm
fichiers = glob.glob("donnees_brut/edqm/*")
print("fichiers trouvés :", fichiers)

# 3 on le lit : séparé par des tabulations, encodage utf-8-sig (à cause du caractère invisible au début)
# dtype=str : on garde tout en texte, on ne veut pas que pandas transforme les numéros
cep = pd.read_csv(fichiers[0], sep="\t", encoding="utf-8-sig", dtype=str)

# 4 :taille et noms des colonnes
print("\nlignes, colonnes :", cep.shape)
print("\ncolonnes :", list(cep.columns))

# 5  : les 5 premières lignes, on affiche toutes les colonnes
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 250)
print(cep.head())

# 6 :pour chaque colonne : combien de vides et combien de valeurs différentes
print()
for col in cep.columns:
    print(col, ": vides =", cep[col].isna().sum(), "| différentes =", cep[col].nunique())

# 7: les colonnes avec peu de valeurs : on regarde lesquelles (on rajoute ces étapes)
print("\n--- types de CEP ---")
print(cep["Type CEP"].value_counts())
print("\n--- statuts ---")
print(cep["Status CEP"].value_counts())

# 8:le pays = les 2 dernières lettres du nom du fabricant
# on vérifie que c'est bien 2 majuscules à chaque fois, sinon on regarde les exceptions
cep["pays"] = cep["Certificate (CEP) Holder"].str.strip().str[-2:]
ok = cep["pays"].str.fullmatch(r"[A-Z]{2}")
print("\npays lisible :", ok.sum(), "/", len(cep))
print(cep.loc[~ok, "Certificate (CEP) Holder"].head(10))

# 9  :seulement les certificats valides : combien, et de quels pays (top 10)
valides = cep[cep["Status CEP"] == "Valid"]
print("\ncertificats valides :", len(valides))
print("\n--- types (valides) ---")
print(valides["Type CEP"].value_counts())
print("\n--- top 10 pays (valides) ---")
print(valides["pays"].value_counts().head(10))

# 10- quelques noms de substances chimiques, pour voir à quoi ils ressemblent
print("\n--- exemples de substances ---")
print(valides["Substance"].sample(15, random_state=1).tolist())