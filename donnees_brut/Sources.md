# Sources des données

pour chaque source : d'où elle vient, quand je l'ai téléchargée, comment, et les pièges.
toutes les données sont publiques (open data)

note: le .md permet de garder une trace des sources, et de la façon dont elles ont été traitées pour arriver aux collections finales et est lu avec une mise en page pour github (markdown)

---- 1. BDPM - base de données publique des médicaments (ANSM)
- page : https://base-donnees-publique.medicaments.gouv.fr/index.php/telechargement
- téléchargé le : 23/11/2026
- format : fichiers txt / csv, séparateur tabulation, encodage à vérifier selon le fichier
- fichiers : specialites, compositions, presentations, generiques, conditions_prescription,
  informations_importantes, disponibilite
- méthode : téléchargement, puis chargement_bdpm.py
- pièges : tout lire en texte (les codes CIS / CIP13 commencent parfois par des zéros) ;
  c'est une photo à une date : les médicaments arrêtés disparaissent

---- 2. MITM - médicaments d'intérêt thérapeutique majeur (ANSM)
- page : https://base-donnees-publique.medicaments.gouv.fr/index.php/telechargement (fichier CIS_MITM.txt)
- téléchargé le : 25/11/2026 (CIS_MITM.txt) ; fichiers des signalements ansm (donnees_brut/ansm) : 23/11/2026
- format : csv, encodage cp1252
- pièges : la liste change dans le temps ; seuls les MITM ont une obligation de déclarer les ruptures
- pièges : pas de colonne cause ; 2019, 2020 et 2021 n'ont pas de CIP, seulement le nom et la DCI ;
  le fichier mélange risques de rupture et ruptures

donc étape 1
- rattachement au cis : 0 % pour 2019, 2020 et 2021 (pas de CIP dans ces fichiers), 99,4 à 99,7 % pour 2022-2025
  -> pour le modèle par molécule, on rattache 2019-2021 par la DCI (test_rattachement_dci.py)

- methode de rattachement par la DCI :
  on fabrique une "clé de molécule" des deux cotés (signalements ANSM et compositions BDPM) :
  minuscules, sans accents, sans ce qui est entre parenthèses, sans les mots de sel
  (chlorhydrate, sodique, fumarate...), mots triés
  ex : "bisoprolol (fumarate acide de)" et "FUMARATE ACIDE DE BISOPROLOL" -> "bisoprolol"

- pourquoi on enlève le sel :
  l'unité du modèle c'est la molécule, et l'ATC5 regroupe déjà les sels ensemble
  les deux fichiers n'écrivent pas le sel pareil, si on le garde le rattachement échoue
  le nom exact est gardé dans dci_liste, la clé sert seulement à faire le lien

- corrections de la clé :
  -> sels en anglais ajoutés (hydrochloride...) + noms anglais corrigés (metformin -> metformine...)
  -> on n'enleve pas sodium / potassium / calcium : ce sont aussi des substances actives (chlorure de potassium)
  -> règle des ions : "CALCIUM (FOLINATE DE)" -> on garde le folinate (sinon confondu avec le carbonate de calcium)
  
- formes d'eau ajoutées aux sels le 7/12 (hydrate, hémihydratée, monohydratée, dihydratée, trihydratée,
  pentahydratée, hexahydratée, sesquihydratée, anhydre) : c'est l'eau dans le cristal, pas une autre molécule

- 8/12 : détection systématique des molécules coupées en plusieurs clés, ~95 corrections ciblées (sels, esters, formes d'eau)

- controle : 2022-2025 (qui ont le cis) se rattachent aussi par la DCI
  -> 2019 : 94,1 %, 2020 : 92,7 %, 2021 : 95,7 % | 2022-2025 : 99,0 à 99,4 %
  -> non rattachés (~5 % en 2019-2021) : associations (ex irbesartan + hydrochlorothiazide),
     noms en anglais, produits sanguins, huiles, fautes de frappe dans la source (ex "doxycodone")
- resultat avec 93 à 96 %, on est largement au-dessus des 80 % visés (sinon modèle limité à 2022-2025)
  si plus de temps on pourrait encore améliorer le rattachement: limite est ce necessaire pour le modèle, mais pas pour l'analyse descriptive des ruptures

- risque : deux molécules différentes qui auraient la même clé
  -> verification (verification_cles_atc5.py) : une clé -> plusieurs atc5 ? 101 clés sur 1042 (médicaments à 1 substance)
  -> normal : usages différents (comprimé / collyre), changement des codes atc en 2022 (anticancéreux L01XE -> L01E*), codes atc incomplets
  -> 1 vraie fusion corrigée (folinate de calcium)
  -> 4 molécules coupées en 2 clés corrigées à la main (aspirine / dl-lysine, beclometasone, acide fusidique, diclofenac)
  -> fusions légères gardées : glucose, sels de fer ferreux
  101 clés sur 1042 donc clé molécules validées

- enregistrement dans mongo (enregistrement_cles_molecules.py) :
  -> signalements_ansm : cles_molecule + rattache_molecule (22 501 documents)
  -> medicaments : cles_molecule (15 845 documents, 2 sans clé)

- décision : l'unité du modèle = la clé de molécule (et pas l'atc5, qui change avec le temps)

---- 4. Pages "disponibilité des médicaments" (ANSM) - scraping
- page : https://ansm.sante.fr/disponibilites-des-produits-de-sante/medicaments
- récupéré le : 23/11/2026 (date des pages dans pages_ansm)
-  méthode : scraping avec mon script (Recuperation_donnees_scraping-ansm.py) : robots.txt vérifié,
  pause de 3 s, user-agent honnête, test sur 5 pages ; 295 liens, 274 pages ok, 21 en 404
  (voir erreurs_scraping.csv) ; puis extraction_situation_ansm.py -> collection situation_ansm
- pièges : seulement les MITM sans alternative ; certaines pages sans info ville / hôpital ;
  la cause de la rupture n'est indiquée que sur 13 pages sur 285 ; 3 corrections manuelles tracées

---- 5. Open Medic 2018-2025 (Assurance Maladie)
- page : https://www.data.gouv.fr/datasets/open-medic-base-complete-sur-les-depenses-de-medicaments-interregimes
- (re)téléchargé le : 03/12/2026 (dans colab, notebook Open_Medic_periode_2018_2025)
- format : zip -> csv d'environ 460 Mo par an, séparateur ";", encodage ISO-8859-1, 21 colonnes
- méthode : spark dans colab, agrégation par CIP13 -> collections consommation, consommation_region, ref_atc
- pièges :
  - les liens de téléchargement ont un token temporaire, et un token n'autorise qu'un nombre limité
    de téléchargements -> recopier les liens depuis le site avant chaque exécution
    

-- 6. Épidémies : réseau Sentinelles et Odissé (Santé publique France)
- sentinelles : https://www.sentiweb.fr (réseau Sentinelles, IPLESP, INSERM, Sorbonne Université, données IQVIA)
  - fichiers json inc-<indicateur>-<PAY ou RDD>-ds2.json : PAY = france, RDD = régions
  - indicateurs : 3 = syndromes grippaux, 6 = diarrhée aiguë, 7 = varicelle, 25 = infections respiratoires aiguës
  - période : semaine 3 de 2016 -> semaine 47 de 2026, une ligne par semaine (et par région)
  - champs : week (ex 202647), geo_insee (code région insee), inc (cas estimés), inc100 (cas pour 100 000 habitants), intervalles (_low, _up)
- odissé : https://odisse.santepubliquefrance.fr
  - bronchiolite (france et régions, 0 an) depuis fin 2019 ; grippe (régions, par âge) depuis 2021
  - taux de passages aux urgences, d'hospitalisations, et d'actes sos médecins (à vérifier : pour 100 000 passages / actes)
- téléchargé le : 26/11/2026
- méthode : chargement_epidemies.py -> collections epidemies (une ligne par semaine) et epidemies_annee (résumé par année)
- choix :
  -> sentinelles = source du modèle (couvre 2018-2025, nécessaire car le modèle utilise l'année N-1)
  -> odissé = tableau et page alerte de flask (trop court pour le modèle : bronchiolite seulement à partir de 2021 en N-1)
- pièges :
  -> 2016 et 2026 incomplètes (moins de 52 semaines)
  -> les régions sont en codes insee comme BEN_REG dans open medic (lien possible pour la métropole) ;
     les outre-mer sont séparés ici (01, 02, 03, 04, 06), à comparer avec les codes 5 / 0 / 99 d'open medic
  -> l'hiver 2020-2021 est très bas pour la grippe (covid, gestes barrières) : à garder en tête pour le modèle
  -> les signalements de rupture ansm sont nationaux : les régions servent à la demande, pas aux ruptures
-   -> ira (indicateur 25) seulement depuis 2020 : dans le modèle à partir de 2021 (en N-1)
  -> résumé par année civile : un hiver est coupé en deux (ex hiver 2024-2025) ; alternative possible : raisonner par saison
- résultat du chargement : 68 626 lignes (sentinelles 28 630, odissé 39 996), 1 341 résumés annuels
- contrôle de cohérence : grippe france 2021 très basse (total 1 249, pic 58 : covid et gestes barrières),
  2025 la plus forte (6 126 : épidémie 2024-2025) -> les données correspondent à la réalité
  

-- 7. EDQM : certificats de conformité (CEP) des fabricants de principes actifs
- page : https://extranet.edqm.eu/publications/recherches_CEP.shtml (lien "Download CEP data file")
- fichier : EXPORT_WEB_CEP.txt, rangé dans donnees_brut/edqm/, gardé tel quel
- téléchargé le : 03/12/2026 (fichier mis à jour chaque jour par l'edqm)
- conditions : usage libre (même commercial) si la source est citée, les informations d'origine ne sont pas modifiées,
  et avec l'avertissement que l'EDQM / Conseil de l'Europe décline toute responsabilité
- méthode : téléchargement manuel (pas de scraping : le robots.txt du site n'autorise pas les robots)
- format : texte séparé par des tabulations, utf-8-sig, 9 607 certificats, 11 colonnes
- ce que ça apporte : les fabricants du principe actif (pas les labos qui vendent) et leur pays
- pièges : noms des substances en anglais (ex amoxicillin trihydrate) -> à relier avec la clé de molécule ;
  tous les fabricants ne passent pas par un CEP (certains par l'ASMF) -> le nombre de fabricants est sous-estimé ;
  on compte des certificats, pas des volumes produits ;
  on ne sait pas quel fabricant fournit quel médicament vendu en france

- rattachement aux clés de molécule (test_rattachement_edqm.py) :
  -> filtres : statut Valid, pas TSE seul, pas vétérinaire -> 7 109 certificats
  -> nom anglais -> presque français : on coupe après la virgule, acid -> acide, -ic -> -ique,
     -in / -en / -id / -im + e, sels et formes d'eau anglais enlevés, quelques corrections (hyoscine -> scopolamine...)
  -> 2 essais : avec puis sans l'ion (calcium folinate garde son calcium, pantoprazole sodium -> pantoprazole)
  -> pont pour les clés bdpm qui gardent un sel (bromure tiotropium) : 27 clés, sans toucher aux clés bdpm
  -> résultat : 91,0 % des certificats, 85,6 % des substances (2 446 / 2 859)
  -> non rattachés : molécules pas vendues en france, excipients, usage vétérinaire

- premier constat : sur 7 659 certificats valides, 3 095 en Inde et 1 409 en Chine (59 %), 197 en France
- signal à garder : 42 certificats suspendus ou retirés par l'EDQM pour non-respect des bonnes pratiques
  
-- 8. ANSM : plan hivernal (liens médicaments <-> épidémies)
- documents : plan hivernal 2026-2027 (ansm.sante.fr/uploads/2026/10/16/20261016-plan-hiver-saison-2026-2027.pdf)
  et point de situation du 23/10/2026 (ansm.sante.fr/uploads/2026/10/30/20261030-plan-hivernal-situation-23-10-2026.pdf)
- consultés le : 07/12/2026
- ce que ça apporte : la liste officielle des molécules "sentinelles" de l'hiver (amoxicilline, clavulanate,
  azithromycine, clarithromycine, paracétamol, prednisolone, fluticasone, salbutamol) et leurs classes thérapeutiques
- utilisation (table_atc_epidemies.py) : sentinelles -> lien fort ; autres molécules de leurs classes ATC
  (J01CA, J01CR, J01FA, N02BE, H02AB, R03AC, R03BA) -> lien moyen ; seulement les médicaments à une seule molécule
- épidémies reliées : grippe, ira, bronchiolite (pathologies hivernales du plan)
- limites : l'ANSM ne relie pas chaque molécule à une maladie précise ; diarrhée et varicelle : pas de lien officiel,
  donc pas reliées ; une première table faite à la main a été abandonnée (pas assez précise, contredite par la HAS
  sur la bronchiolite)


-- 9. table de variables (08/12)
- cible : signalements ansm 2019-2025 (signalements_ansm), au moins un signalement l'année N+1
- demande : open medic 2018-2025 (consommation_par_cis), boites et base de remboursement par cis puis par molécule ; ville seulement
- épidémies : sentinelles pour grippe et ira, odisse pour bronchiolite (moins de 1 an), niveau france (epidemies_modele)
- classe atc : bdpm (medicaments), classe la plus fréquente par molécule
- structure : indicateurs_molecules (graphe neo4j + edqm)
