# test : est ce que les substances EDQM (anglais) retrouvent nos clés de molécule ?
# meme méthode que pour la DCI : on mesure un taux, puis on regarde ce qui ne colle pas

# 1/ les imports
import pandas as pd
from pymongo import MongoClient
import re
from config import MDP_ATLAS
from test_rattachement_dci import cle_molecule   # attention : l'import relance aussi le test DCI (des prints en plus, c'est normal)

# 2 :les clés de molécule déjà enregistrées dans mongo (distinct "aplatit" les listes)

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]
cles_bdpm = set(db["medicaments"].distinct("cles_molecule"))
print("clés de molécule dans la BDPM :", len(cles_bdpm))

# 3  on lit le fichier EDQM et on garde : valides, pas TSE seul, pas vétérinaire
cep = pd.read_csv("donnees_brut/edqm/EXPORT_WEB_CEP.txt", sep="\t", encoding="utf-8-sig", dtype=str)
cep = cep[(cep["Status CEP"] == "Valid")
          & (cep["Type CEP"] != "TSE")
          & (~cep["Substance"].str.lower().str.contains("veterinary"))]
print("certificats gardés :", len(cep))

# # 4- :on passe le nom anglais en "presque français" avant cle_molecule
# def en_vers_fr(nom):
#     t = nom.split(",")[0].lower()          # on coupe après la virgule (CIP-Solara, α-Form...)
#     mots = []
#     for m in t.split():
#         if m == "acid":                    # acid -> acide, comme dans la BDPM
#             m = "acide"
#         elif m.endswith("ic"):             # ascorbic -> ascorbique
#             m = m[:-2] + "ique"
#         elif m.endswith("in") and len(m) > 3:   # amoxicillin -> amoxicilline (len > 3 pour ne pas toucher "in")
#             m = m + "e"
#         mots.append(m)
#     return " ".join(mots)
#
# cep["cle"] = cep["Substance"].apply(lambda s: cle_molecule(en_vers_fr(s)))
# cep["rattache"] = cep["cle"].isin(cles_bdpm)

#4- on passe le nom anglais en "presque français" avant cle_molecule (puisque sinon soucis)

# les mots anglais en trop (sels, eau, "sterile"...) : on les enlève seulement ici
# on ne touche pas à SELS de cle_molecule, sinon les clés déjà dans mongo ne seraient plus les memes
# SELS_EN = {"hydrogen", "chloride", "bromide", "hydrobromide", "butylbromide", "sulfate", "sulphate",
#            "phosphate", "tartrate", "succinate", "hydrate", "hemihydrate", "sesquihydrate", "monohydrate",
#            "dihydrate", "trihydrate", "heptahydrate", "propylene", "glycol", "sterile", "micronised", "micronized"}
# IONS_EN = {"sodium", "disodium", "potassium", "calcium", "magnesium", "zinc"}
# CORRECTIONS_EN = {"hyoscine": "scopolamine"}
#on essaye de corriger les mots anglais qui ne sont pas dans la BDPM (ex : hyoscine -> scopolamine, caffeine -> cafeine, nitrous oxide -> protoxyde d'azote)
SELS_EN = {"hydrogen", "chloride", "bromide", "hydrobromide", "butylbromide", "sulfate", "sulphate", "hemisulfate",
           "phosphate", "tartrate", "succinate", "maleate", "hydrate", "hemihydrate", "sesquihydrate", "monohydrate",
           "dihydrate", "trihydrate", "pentahydrate", "heptahydrate", "dihydrochloride", "clathrate",
           "propylene", "glycol", "sterile", "micronised", "micronized",
           "for", "injection", "with", "crystallised", "from", "ethanol"}

IONS_EN = {"sodium", "disodium", "potassium", "calcium", "magnesium", "zinc"}
# un pont entre les clés bdpm et l'edqm
# dans la bdpm certaines clés gardent un sel (bromure tiotropium) : c'est cohérent dans la bdpm, on ne touche pas
# mais l'edqm écrit juste "tiotropium" -> on fait un dictionnaire version simple -> vraie clé bdpm
# on ne met pas les sels qui sont la partie active (dinitrate isosorbide, picosulfate, thiosulfate...)
MOTS_PONT = {"bromure", "butylbromure", "propanediol", "propanol", "solvate", "ethanolate",
             "metilsulfate", "etilsulfate", "hemisuccinate", "hydrogenosuccinate", "dimaleate",
             "dimesilate", "ditosilate", "hemicitrate", "digluconate", "mononitrate"}
pont = {}
for c in cles_bdpm:
    if not c:
        continue
    reste = [m for m in c.split() if m not in MOTS_PONT]
    # le pont seulement s'il reste une vraie molécule, pas juste un ion (bromure potassium reste tel quel)
    if reste and len(reste) < len(c.split()) and not set(reste) <= IONS_EN:
        pont[" ".join(sorted(reste))] = c
print("pont bdpm :", len(pont), "clés")

CORRECTIONS_EN = {"hyoscine": "scopolamine", "caffeine": "cafeine", "nitrous": "protoxyde", "oxide": "azote",
                  "dextromethorphan": "dextromethorphane"}


def en_vers_fr(nom, garder_ions=True):
    t = nom.split(",")[0].lower()          # on coupe après la virgule (CIP-Solara, α-Form...)
    t = re.sub(r"[^a-z ]", " ", t)         # on garde que les lettres (2.5-hydrate -> hydrate)
    mots = []
    for m in t.split():
        m = CORRECTIONS_EN.get(m, m)
        if m in SELS_EN:
            continue
        if m in IONS_EN and not garder_ions:
            continue
        if m == "acid":                    # acid -> acide, comme dans la BDPM
            m = "acide"
        elif m.endswith("ic"):             # ascorbic -> ascorbique
            m = m[:-2] + "ique"
        elif m.endswith("in") and len(m) > 3:   # amoxicillin -> amoxicilline
            m = m + "e"
        elif m.endswith("en") and len(m) > 4:   # ibuprofen -> ibuprofene
            m = m + "e"
        # elif m.endswith("an") and len(m) > 4:   # dextromethorphan -> dextromethorphane # rajout suite test
        #     m = m + "e" #soucis car abime les molecules fr
        elif m.endswith("id") and len(m) > 4:   # isoniazid -> isoniazide
            m = m + "e"
        elif m.endswith("im") and len(m) > 4:   # trimethoprim -> trimethoprime
            m = m + "e"
        mots.append(m)
    return " ".join(mots)

# on essaie 2 versions : avec les ions (calcium folinate) puis sans (pantoprazole sodium -> pantoprazole)
# on garde la 1re qui existe dans la bdpm, sinon la version avec ions pour pouvoir la regarder
def cle_edqm(nom):
    cle1 = cle_molecule(en_vers_fr(nom, garder_ions=True))
    if cle1 in cles_bdpm:
        return cle1
    cle2 = cle_molecule(en_vers_fr(nom, garder_ions=False))
    if cle2 in cles_bdpm:
        return cle2
    for c in (cle1, cle2):        # dernière chance : le pont (tiotropium -> bromure tiotropium) croisons les doigts
        if c in pont:
            return pont[c]
    return cle1

cep["cle"] = cep["Substance"].apply(cle_edqm)
cep["rattache"] = cep["cle"].isin(cles_bdpm)

# 5 /  les taux : par certificat et par substance
print("\ntaux de rattachement (certificats) :", round(cep["rattache"].mean() * 100, 1), "%")
subs = cep.drop_duplicates("Substance")
print("taux de rattachement (substances) :", round(subs["rattache"].mean() * 100, 1), "%",
      "-", subs["rattache"].sum(), "/", len(subs))

# 6/  les 40 substances non rattachées qui ont le plus de certificats : c'est là qu'il faut corriger en premier
pas_ok = cep[~cep["rattache"]]
print("\n--- non rattachées, les plus fréquentes ---")
top = pas_ok.groupby(["Substance", "cle"]).size().sort_values(ascending=False).head(40)
print(top.to_string())

# 7- vérif : comment ces molécules sont écrites dans les clés de la bdpm ?
# for mot in ["levofloxacine", "azithromycine", "cefixime", "mycophenol", "torasemide", "trazodone", "ziprasidone"]:
#     print(mot, "->", [c for c in cles_bdpm if c and mot in c])
# 2 nd essais
# for mot in ["dapagliflozine", "glycopyrronium", "pyridostigmine", "xylometazoline", "tapentadol",
#             "nortriptyline", "dextromethorphane", "isoniazide", "trimethoprime"]:
#         print(mot, "->", [c for c in cles_bdpm if c and mot in c])
#3eme essais
# for mot in ["bromure", "iodure", "propanediol", "solvate", "ethanol", "acetate", "nitrate", "sulfate",
#             "maleate", "mesilate", "tosilate", "citrate", "lactate", "gluconate", "succinate"]:
#     print(mot, "->", [c for c in cles_bdpm if c and mot in c])
# client.close()
#decision pont

#on va modifier le rattachement DCI pour corriger les molécules qui ne sont pas rattachées par EDQM et par sel non précisé en dehors