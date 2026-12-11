# résultats des analyses descriptives (08/12)

script :  analyses_descriptives.py, graphiques dans graphiques/
unité  : molécules MITM (1296). pour les comparaisons, une ligne par molécule : signalée au moins une fois 2019-2025
au total : 77.6 % des molécules MITM ont été signalées au moins une fois en 7 ans

## 1 : évolution (01_evolution_signalements)
la part des molécules MITM signalées passe de 29 % (2019) à 53 % (2023), puis 48 % (2025)
-> en partie le renforcement des obligations de déclaration depuis 2021, pas seulement plus de pénuries

## 2 :  structure (02_structure)
plus une molécule a de laboratoires, plus elle est signalée : 60 % (1 labo), 82 % (2 à 3), 97 % (4 et plus), p < 0.001
-> ça tient à taille égale (même nombre de médicaments) : 55 % contre 97 % pour 6 à 15 médicaments
-> explication probable : un signalement est une déclaration d'un laboratoire, pas un manque pour le patient. plus de laboratoires = plus de déclarants
génériques : 92 % avec, 67 % sans, mais à taille égale l'écart tombe à 5 à 12 points -> surtout un effet de taille
chine inde (537 molécules à fabricants connus) : 93 % contre 97 %, p = 0.049 -> effet plafond, on ne conclut pas

## 3 : classes atc (03_classes_atc)
les plus signalées : cardiovasculaire (93 %), organes des sens, génito-urinaire, système nerveux -> classes anciennes, très génériquées
les moins signalées : anticancéreux (62 %) -> molécules récentes, souvent un seul médicament, surtout hospitalières

## 4 :  hiver (04_hiver)
les 25 molécules du plan hivernal sont toujours 2 fois plus signalées que les autres (64 % à 92 % contre 28 % à 52 %)
mais leurs signalements ne suivent pas l'intensité de la grippe : 2021, presque sans grippe (pic 58), elles montent quand même à 80 %
-> fragiles en permanence (très demandées), l'effet d'un hiver fort ne se voit pas à l'échelle de l'année
-> [perspective] données au mois

## 5 :  prix (05_prix), molécules vendues en ville seulement (908)
92 % des moins chères (moins de 6 € la boite) sont signalées, contre 63 % des plus chères (plus de 133 €), p < 0.001
-> ça tient à taille égale : 82 % contre 41 % pour les molécules à 1 ou 2 médicaments
-> association, pas une preuve de cause : prix bas, génériques et nombre de laboratoires vont ensemble

## 6 :  nouvelles pénuries (06_nouvelles_penuries)
4505 lignes non signalées en N, dont 1036 le deviennent en N+1
- déjà signalée avant : 38 % contre 18 % jamais signalée
- 4 laboratoires et plus : 45 % contre 15 % avec 1 labo
- prix médian : 23 € contre 48 €
- l'évolution de la demande en ville ne joue pas (p = 0.20)
-> le modèle a du signal : historique, laboratoires, prix
attention : une même molécule apparait plusieurs années -> les p sont un peu trop optimistes

## limites
- signalement = déclaration d'un laboratoire, pas pénurie pour le patient
- effet de taille : toujours comparer à taille égale
- open medic = ville seulement
- année civile : l'effet d'un hiver est dilué
  
## 7 : modèles (07_modeles, 08_importance_variables) - modele_penuries.py
entrainement N = 2019-2023, test N = 2024 (cible 2025), comparé à la règle simple "signalée en N -> signalée en N+1"
modèle A (1296 molécules) :
- accuracy : règle 76.3 %, logistique 77.1 %, random forest 78.6 % -> gain modeste
- auc : 0.764 -> 0.868 (logistique et random forest) -> le modèle classe bien mieux les molécules par risque
- nouvelles pénuries (628 non signalées en 2024, 129 signalées en 2025) : les 20 % jugées les plus à risque contiennent 45 % des nouvelles pénuries, contre 22 % au hasard
- logistique aussi bonne que random forest -> un modèle simple et lisible suffit
- variables qui comptent : historique (signalements en N, années déjà signalées), taille (médicaments, boites), nombre de laboratoires
- grippe_x_lien ne compte pas (à l'échelle de l'année), le prix n'ajoute rien une fois la taille, les labos et l'historique pris en compte
- attention : variables très liées entre elles -> on ne commente pas les signes des coefficients un par un
modèle B (537 molécules à fabricants connus) : les variables fabricants n'améliorent pas (auc 0.837 sans, 0.836 avec)
-> les fabricants ne servent pas à prédire quand une pénurie est déclarée, mais à mesurer la vulnérabilité en cas de crise (voir test de résistance)
-> limites : fabricants d'aujourd'hui (anachronisme), petit échantillon (54 nouvelles pénuries)

## 8 : saisonnalité au mois (09_saisonnalite, 10_hiver_mois_grippe) - saisonnalite.py
dates des signalements fiables (date la plus fréquente : 81 signalements sur 24 924)
toutes molécules mitm : effet du mois faible (7.1 % en mai à 9.8 % en décembre)
25 molécules de l'hiver (1700 signalements) : 33.8 % de novembre à janvier contre 25.8 % pour les autres, p < 0.001
-> à l'échelle du mois l'hiver se voit, alors qu'il était invisible à l'échelle de l'année
part des signalements de l'hiver dans le mois contre épidémie (spearman), plus forte avec 1 mois de décalage :
- bronchiolite r = 0.32 (p = 0.007), grippe r = 0.25 (p = 0.025)
-> les signalements des molécules de l'hiver suivent l'épidémie avec environ un mois de retard
précautions : liaison modérée, 6 tests (seule la bronchiolite à 1 mois reste solide après correction), grippe et bronchiolite en même temps, mois successifs liés
-> signal d'alerte : quand l'épidémie démarre (sentinelles, chaque semaine), prévoir plus de signalements le mois suivant

## 9 : test de résistance du réseau (11_test_resistance) - test_resistance.py
537 molécules mitm à fabricants connus, 1133 fabricants (certificats edqm valides), 33 molécules avec un seul fabricant
criticité simple : somme de 1 / nb de fabricants de chaque molécule du fabricant
-> top 3 : TAPI (Pays-Bas), Apitoria (Inde), Olon (Italie), le même trio que le pagerank : validation croisée
-> 8 des 10 fabricants les plus critiques sont indiens
scénarios (molécules sans aucun fabricant connu / qui perdent au moins la moitié de leurs fabricants) :
- sans le fabricant le plus critique : 2 / 3
- sans les 10 plus critiques : 5 / 23
- sans l'Inde : 28 / 240 (45 %)
- sans la Chine : 5 / 72
- sans la Chine et l'Inde : 55 (10 %) / 383 (71 %), 426 médicaments mitm touchés
-> le réseau résiste à la perte d'un fabricant, pas à celle d'un pays : le risque est la concentration géographique
-> dans ces données l'Inde pèse plus que la Chine, mais la Chine fournit souvent l'amont (matières premières), invisible dans les certificats edqm
exemples : enoxaparine (48 médicaments mitm) = 2 fabricants, un en Chine, un en Inde -> plus rien sans ces deux pays
amoxicilline : 16 fabricants, garde des fabricants dans tous les scénarios
limite : "sans fabricant connu" = sans certificat edqm valide, il peut exister d'autres fabricants hors de cette procédure
-> complète le modèle B : les fabricants ne prédisent pas quand une pénurie est déclarée, ils mesurent l'ampleur d'une crise

## 11 : clustering (14_clustering) - clustering.py
k-means sur la structure seulement (médicaments, laboratoires, génériques, ville, prix, volume), pas sur les signalements
-> puis on regarde les signalements de chaque groupe : validation externe
k = 3 (meilleure silhouette 0.49), stabilité parfaite (rand ajusté = 1.0 sur 10 graines), acp : 84 % de l'information sur 2 axes
- groupe 0, hospitalières spécialisées (382) : 1 labo, pas de générique, 3 % en ville (anticancéreux, sang, anti-infectieux injectables) -> 68 % signalées, 4 % chroniques
- groupe 1, génériques de masse (359) : 23 médicaments, 10 labos, 8.80 € la boite (amlodipine, périndopril, amoxicilline, bisoprolol) -> 97 % signalées, 5.5 années sur 7, 38 % chroniques
- groupe 2, spécialités de ville (555) : 1 labo, pas de générique, 42 € la boite, souvent biotechnologies (époétine, étanercept) -> 72 % signalées, 2 % chroniques
-> les groupes, faits sans les signalements, séparent les pénuries chroniques : 38 % contre 2 à 4 %
-> les pénuries chroniques touchent les vieux médicaments du quotidien, génériqués, peu chers, avec beaucoup de laboratoires : toutes les analyses convergent
précaution : une partie de l'effet vient du nombre de déclarants, mais ce sont aussi les médicaments qui touchent le plus de patients


## 12 : validation glissante, risque 2026 et test grandeur nature - modele_penuries.py, verification_2026.py
validation glissante (entrainement sur les années avant N, test sur N), 4 années testées (cibles 2022 à 2025) :
- auc entre 0.843 et 0.879 chaque année, toujours 0.08 à 0.10 au-dessus de la règle simple
- nouvelles pénuries dans le top 20 % : 37 à 45 % selon l'année (20 % au hasard)
-> le modèle est stable dans le temps, pas juste chanceux sur 2025
risque 2026 : modèles réentrainés sur N = 2019-2024, appliqués aux variables de 2025
- logistique et random forest d'accord (spearman 0.975)
- niveaux par rang : élevé (20 %, 259), moyen (30 %, 389), faible (50 %, 648)
- en tête : génériques cardiovasculaires (valsartan, amlodipine, périndopril), amoxicilline, prégabaline -> les chroniques
- pas signalées en 2025 mais à risque : estradiol, codéine, zolmitriptan, hydroxyzine, métoprolol -> toutes déjà signalées avant : retours probables, pas des pénuries inédites
- raisons du score : contributions de la logistique (indication seulement, les variables liées se partagent l'effet)
- risques affichés 1.000 = arrondis, écrire >= 0.99 ; sodium, arginine, alanine = solutés, pas des exemples
test grandeur nature sur situation_ansm (tensions et ruptures affichées par l'ansm fin 2026, jamais vues par le modèle) :
- 167 molécules mitm en tension ou rupture aujourd'hui
- en tension : 6 % des molécules à risque faible, 19 à 20 % des risques moyen et élevé (trois fois plus)
- auc 0.68 (règle simple 0.65) ; sur les non signalées en 2025 : 0.69
-> plus faible que sur les déclarations (0.87) car ce n'est pas la même mesure : liste publique, plus grave, à une date, plus proche du patient
-> mesure la limite "déclaration contre pénurie pour le patient" ; perspective : une cible construite sur les tensions publiques avec leur historique