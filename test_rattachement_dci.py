# test : pour tender de  rattacher les signalements par la molécule (dci) et pas par le cis qui n'est dispo qu'après 2023
# on transforme chaque nom de molécule en une "clé" : minuscules, sans accents,
# sans ce qui est entre parenthèses, sans les mots de sel (chlorhydrate, sodique...), mots triés
# puis on regarde combien de signalements trouvent leur clé dans les substances de la bdpm
# 2022-2025 servent de controle : la méthode doit marcher  pour eux aussi

import re, unicodedata # pour remplacer (...) en rien, enlever les accents, mettre en minuscules
from collections import Counter
from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
db = client["penuries_medicaments"]

# 1 les mots qu'on enlève : les sels et les formes chimiques (ils changent d'un fichier à l'autre)
SELS = {"de", "d", "du", "des", "l", "la", "le", "et", "sel", "forme", "base", "acide",
        "anhydre", "hydrate", "monohydrate", "dihydrate", "trihydrate", "hemihydrate", "sesquihydrate",
        "chlorhydrate", "dichlorhydrate", "bromhydrate", "sodique", "monosodique", "disodique",
        "trisodique", "potassique", "dipotassique", "calcique", "magnesique",
        "sulfate", "hydrogenosulfate", "fumarate", "maleate", "tartrate", "hydrogenotartrate",
        "mesilate", "mesylate", "besilate", "tosilate", "succinate", "citrate", "acetate",
        "phosphate", "nitrate", "lactate", "gluconate", "malate", "oxalate", "palmitate",
        "stearate", "propionate", "dipropionate", "valerate", "butyrate", "benzoate", "metasulfobenzoate",
        "hydrochloride", "dihydrochloride",
        "chlorure", "tetrahydrate", "recombinante", "cilexetil",   # ajout suite base edqm
        "hydrate", "hydratee", "hemihydrate", "hemihydratee", "monohydrate", "monohydratee",
        "dihydrate", "dihydratee", "trihydrate", "trihydratee", "tetrahydratee",
        "pentahydrate", "pentahydratee", "hexahydrate", "hexahydratee",
        "sesquihydrate", "sesquihydratee", "anhydre"
                            }

# 1b- les molécules écrites en anglais dans les vieux fichiers ansm -: le nom français de la bdpm (mot par mot)
CORRECTIONS = {"metformin": "metformine", "amoxicillin": "amoxicilline",
               "fluorouracil": "fluorouracile", "epinephrine": "adrenaline"}

# 1c quelques clés entières en anglais : on corrige au cas par cas
# on n'enleve pas sodium/potassium partout : ce sont aussi des substances actives (ex chlorure de potassium)
# CORRECTIONS_CLES = {"losartan potassium": "losartan",
#                     "fluvastatin sodium": "fluvastatine"}  #on continue à affiner avec les résultats de verification_cles_atc5.py
CORRECTIONS_CLES = {"losartan potassium": "losartan",
                    "fluvastatin sodium": "fluvastatine",
                    "beclomethasone": "beclometasone",           # 2 orthographes
                    "fusidate sodium": "fusidique",              # meme molécule : acide fusidique
                    "diclofenac epolamine": "diclofenac",
                    "dl lysine": "acetylsalicylique",            # acetylsalicylate de dl-lysine = aspirine
                    "darunavir ethanolate": "darunavir", "darunavir glycolate propylene": "darunavir", #suite pb de nom molecules
                    "darunavir propyleneglycol": "darunavir", "dapagliflozine propanediol": "dapagliflozine",
                    "cabazitaxel propanol solvate": "cabazitaxel", "s sodium": "sodium",
    # détection du 8/12 : meme partie active écrite autrement (sel, ester, forme d'eau, formulation)
                    "bromure ipratropium": "ipratropium", "bromure rocuronium": "rocuronium",
                    "bromure pinaverium": "pinaverium", "bromure tiotropium": "tiotropium",
                    "bromure cethexonium": "cethexonium", "benzododecinium bromure": "benzododecinium",
                    "carbonate sevelamer": "sevelamer", "carbonate lanthane": "lanthane",
                    "alendronate sodium": "alendronate", "clodronate sodium": "clodronate",
                    "bitartrate mercaptamine": "mercaptamine", "bitartrate nicotine": "nicotine",
                    "nicotine resinate": "nicotine", "nicotine polacrilex": "nicotine", "betadex nicotine": "nicotine",
                    "promethazine resinate": "promethazine", "levofolinate": "calcium levofolinate",
                    "caproate prednisolone": "prednisolone", "pivalate prednisolone": "prednisolone",
                    "caproate fluocortolone": "fluocortolone", "fluocortolone trimethylacetate": "fluocortolone",
                    "pivalate tixocortol": "tixocortol", "aceponate hydrocortisone": "hydrocortisone",
                    "acetonide triamcinolone": "triamcinolone", "hexacetonide triamcinolone": "triamcinolone",
                    "betamethasone disodium": "betamethasone", "hemisuccinate methylprednisolone": "methylprednisolone",
                    "decanoate flupentixol": "flupentixol", "decanoate haloperidol": "haloperidol",
                    "chlorhexidine digluconate solution": "chlorhexidine", "chlorhexidine digluconate": "chlorhexidine",
                    "chlorhexidine solution": "chlorhexidine", "dihydrogenophosphate rilmenidine": "rilmenidine",
                    "diisethionate hexamidine": "hexamidine", "diisetionate hexamidine": "hexamidine",
                    "diisethionate pentamidine": "pentamidine", "hemipentahydrate risedronate": "risedronate",
                    "hemipentahydrate pemetrexed": "pemetrexed", "dantrolene hemiheptahydrate": "dantrolene",
                    "esomeprazole magnesium": "esomeprazole", "magnesium omeprazole": "omeprazole",
                    "hydroxyde methylthioninium": "methylthioninium", "fosfomycine trometamol": "fosfomycine",
                    "iloprost trometamol": "iloprost", "dexketoprofene trometamol": "dexketoprofene",
                    "ketorolac trometamol": "ketorolac", "arginine perindopril": "perindopril",
                    "butylamine perindopril tert": "perindopril", "erbumine perindopril": "perindopril",
                    "arginine etrasimod": "etrasimod", "arginine tidiacic": "tidiacic",
                    "axetil cefuroxime": "cefuroxime", "amlodipine besylate": "amlodipine", "beta estradiol": "estradiol",
                    "betacyclodextrine piroxicam": "piroxicam", "betacyclodextrine complexe piroxicam": "piroxicam",
                    "betadex clathrate ethinylestradiol": "ethinylestradiol", "camphosulfonate codeine": "codeine",
                    "diclofenac diethylamine": "diclofenac", "clavulanate dilue potassium": "clavulanate potassium",
                    "clavulanate": "clavulanate potassium", "ditartrate vinorelbine": "vinorelbine",
                    "enantate testosterone": "testosterone", "testosterone undecanoate": "testosterone",
                    "erythromycine lactobionate": "erythromycine", "fluticasone furoate": "fluticasone",
                    "bisoprolol hemifumarate": "bisoprolol", "hemitartrate rasagiline": "rasagiline",
                    "doxycycline hyclate": "doxycycline", "hydrogenofumarate ketotifene": "ketotifene",
                    "almotriptan hydrogenomalate": "almotriptan", "doxylamine hydrogenosuccinate": "doxylamine",
                    "ibuprofene lysinate": "ibuprofene", "aztreonam lysine": "aztreonam",
                    "meglumine tafamidis": "tafamidis", "delafloxacine meglumine": "delafloxacine",
                    "metilsulfate neostigmine": "neostigmine", "mofetil mycophenolate": "mycophenolate",
                    "mononitrate thiamine": "thiamine", "ciclopirox olamine": "ciclopirox",
                    "pamoate triptoreline": "triptoreline", "tetrachlorhydrate trientine": "trientine",
                    "gozetotide trifluoroacetate": "gozetotide", "agomelatine citrique co cristal": "agomelatine",
                    "agomelatine citrique": "agomelatine", "irinotecan sucrosofate": "irinotecan",
                    "rosuvastatine zincique": "rosuvastatine", "cabazitaxel ethyle": "cabazitaxel",
                    "benzathine benzylpenicilline": "benzylpenicilline",
                    "benzathine phenoxymethylpenicilline": "phenoxymethylpenicilline",
                    "amphotericine b liposomale": "amphotericine b", "humaine insuline isophane": "humaine insuline",
                    "humaine insuline neutre": "humaine insuline", "humaine insuline soluble": "humaine insuline",
                    "biphasique humaine insuline isophane": "humaine insuline",
                    "asparte biphasique insuline isophane": "asparte insuline",
                    "lactulose liquide": "lactulose", "cholecalciferol concentrat pulverulente": "cholecalciferol",
                    "cholecalciferol pulverulente": "cholecalciferol"
                                                }
 #erreur  donc
# 1d- les ions : si hors des parenthèses il ne reste qu'un ion, la vraie molécule est dans les parenthèses
# ex "CALCIUM (FOLINATE DE)" : il faut garder folinate, sinon on le confond avec le carbonate de calcium
IONS = {"calcium", "sodium", "potassium", "magnesium", "zinc", "fer", "lithium"}

# 2: la fonction qui fabrique la clé d'une molécule
def cle_molecule(nom):
    if not nom:
        return None
    t = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()  # sans accents
    # t = re.sub(r"\(.*?\)", " ", t)          # on enleve ce qui est entre parenthèses: erreur,
    # on doit garder les ions dans les parenthèses, mais on corrige après
    dedans = " ".join(re.findall(r"\((.*?)\)", t))      # ce qui est entre parenthèses
    dehors = re.sub(r"\(.*?\)", " ", t)                  # le reste
    mots_dehors = set(re.sub(r"[^a-z ]", " ", dehors).split()) - SELS
    if mots_dehors <= IONS:          # dehors il ne reste qu'un ion (ou rien) : on garde le dedans
        t = dehors + " " + dedans
    else:                            # sinon on enleve ce qui est entre parenthèses, comme avant
        t = dehors

    t = re.sub(r"[^a-z ]", " ", t)          # on garde que les lettres
    # mots = [m for m in t.split() if m not in SELS]
    # return " ".join(sorted(mots)) or None    # mots triés : l'ordre ne compte plus
    mots = [CORRECTIONS.get(m, m) for m in t.split() if m not in SELS]  # on corrige les noms anglais
    if not mots:                      # sécurité : si on a tout enlevé, on garde le nom entier
        mots = t.split()
    cle = " ".join(sorted(mots)) or None     # mots triés : l'ordre ne compte plus
    return CORRECTIONS_CLES.get(cle, cle)    # on corrige les clés entières en anglais

# petit test sur les exemples qu'on a vus
# for exemple in ["chlorhydrate de prazosine", "CHLORHYDRATE DE PRAZOSINE",
#                 "bisoprolol (fumarate acide de)", "FUMARATE ACIDE DE BISOPROLOL",
#                 "prednisolone (métasulfobenzoate sodique de)"]:
for exemple in ["chlorhydrate de prazosine", "CHLORHYDRATE DE PRAZOSINE",
                    "bisoprolol (fumarate acide de)", "FUMARATE ACIDE DE BISOPROLOL",
                    "prednisolone (métasulfobenzoate sodique de)",
                    "metformin hydrochloride", "losartan potassium",
                    "chlorure de potassium", "chlorure de sodium",
                    # "bicarbonate de sodium", "bicarbonate de potassium"]:  erreur que l'on a corrigée
                    "bicarbonate de sodium", "bicarbonate de potassium",
                    "CALCIUM (FOLINATE DE)", "FOLINATE DE CALCIUM", "CALCIUM (CARBONATE DE)"]:
    print(exemple, "->", cle_molecule(exemple))

# 3 : toutes les clés des substances de la bdpm
cles_bdpm = {cle_molecule(c["denomination_substance"])
             for c in db["compositions"].find({}, {"denomination_substance": 1})}
print("\nclés de molécules dans la bdpm :", len(cles_bdpm))

# 4  :pour chaque année : combien de signalements ont toutes leurs molécules trouvées dans la bdpm
non_trouvees = Counter()
par_annee = {}
for s in db["signalements_ansm"].find({}, {"annee_fichier": 1, "dci_liste": 1}):
    annee = s["annee_fichier"]
    cles = [cle_molecule(d) for d in (s.get("dci_liste") or [])]
    ok = len(cles) > 0 and all(c in cles_bdpm for c in cles)
    total, trouves = par_annee.get(annee, (0, 0))
    par_annee[annee] = (total + 1, trouves + ok)
    if not ok:
        for c in cles:
            if c not in cles_bdpm:
                non_trouvees[c] += 1

print("\n---- rattachement par la molécule, par année ----")
for annee in sorted(par_annee):
    total, trouves = par_annee[annee]
    print(annee, "| total :", total, "| trouvés :", trouves, "|", round(100 * trouves / total, 1), "%")

# 5 les molécules non trouvées les plus fréquentes (pour voir ce qu'il faudrait corriger)
print("\n---- les 20 clés non trouvées les plus fréquentes ----")
for cle, n in non_trouvees.most_common(20):
    print(n, ":", cle)

client.close()