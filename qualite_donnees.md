# Qualité des données : les contrôles faits

> chaque contrôle fait pendant le projet, son résultat et la décision prise.
> 
> dans l'ordre du travail : chaque source, puis les liens entre les sources, puis les épidémies.
> 
> à chaque nouveau contrôle (neo4j, modèle...), on ajoute une ligne.




---- 1. chargement des sources

| étape | contrôle | résultat | décision |
|---|---|---|---|
| bdpm | codes cis / cip13 lus en texte | les zéros au début sont gardés | ok |
| bdpm | doublons (verification_doublons.py) | (à reporter) | (à reporter) |
| bdpm | périmètre des médicaments (verification_perimetres.py) | (à reporter) | (à reporter) |
| bdpm | fichier en double | bdpm-disponibilite.csv à la racine et dans donnees_brut | à ranger |
| mitm | encodage | cp1252 (sinon accents cassés) | lu en cp1252 |
| historique ansm | structure des fichiers excel | en 2019 et 2020, les titres sont à la ligne 4 | lecture adaptée |
| historique ansm | causes des ruptures (verification_causes_ansm.py) | pas de colonne cause | causes absentes : limite |
| historique ansm | contenu | le fichier mélange risques de rupture et ruptures | à garder en tête pour la cible du modèle |
| scraping ansm | pages récupérées | 295 liens, 274 pages ok, 21 en 404 (erreurs_scraping.csv) | ok, erreurs tracées |
| scraping ansm | nombre de fichiers | 285 fichiers dans le dossier pour 274 pages ok | écart à expliquer |
| scraping ansm | cause de rupture indiquée | seulement 13 pages sur 285 | trop peu pour le modèle |
| scraping ansm | corrections manuelles | 3 corrections, tracées | ok |
| open medic | nombres au format français (virgule) | lus avec try_cast dans spark | ok |
| open medic | anomalie 2025 sur les régions | corrigée par la source le 10/07/2026 | fichier retéléchargé le 03/12/2026 |
| open medic | stabilité des boîtes par an | entre 2,24 et 2,37 milliards de boîtes par an, 2018-2025 | cohérent |
| open medic | prix moyen par boîte | de 9,78 € à 13,51 € | cohérent (hausse progressive) |
| open medic | part des 0-19 ans | 7 à 8 %, 6,5 % en 2020 (covid) | cohérent |
| open medic | part des 60 ans et plus | environ 55 % | cohérent |
| open medic | part des prescripteurs salariés (code 90) | de 13,8 % à 20,2 % | code 90 à vérifier dans la doc |
| open medic | codes du champ generique | 7 valeurs (0, 1, 4, 9, G, R, S) | pas utilisé sans la table des codes |
| open medic | régions | 13 régions + codes 5, 0 et 99 | codes 5 / 0 / 99 à vérifier |
| open medic | totaux régions = total france | écart 0,0 | ok |
| open medic | doublons dans ref_atc | 1 411 codes, 0 doublon | ok |

---- 2. liens entre les sources

| étape | contrôle | résultat | décision |
|---|---|---|---|
| open medic -> cis | part des boîtes sans cis | 2018 : 4,5 % ; 2019 : 3,4 % ; 2020 : 2,5 % ; 2021 : 0,7 % ; 2022-2025 : ~0,1 % | demande calculée par molécule, pas par cis |
| open medic -> medicaments | exemple vérifié à la main | doliprane (cis 66567738) : 5,2 m de boîtes en 2018, prix moyen 1,16 € | ok |
| signalements -> cis | rattachement par le cip | 2019-2021 : 0 % ; 2022-2025 : 99,4 à 99,7 % | rattacher 2019-2021 par la molécule (dci) |
| signalements -> molécule | rattachement par la clé de molécule | 2019 : 94,1 % ; 2020 : 92,7 % ; 2021 : 95,7 % ; 2022-2025 : 99,0 à 99,4 % (contrôle) | au-dessus des 80 % visés : modèle sur 2019-2025 |
| clé de molécule | une clé -> plusieurs atc5 | 101 clés sur 1 042, dont 1 vraie fusion corrigée (folinate de calcium) | normal : usages différents, codes atc changés en 2022 |
| clé de molécule | molécules coupées en 2 clés | 4 corrigées à la main (aspirine / dl-lysine, beclometasone, acide fusidique, diclofenac) | ok |
| clé de molécule | formes d'eau (hémihydratée, dihydratée...) restées dans la clé | vu le 7/12 grâce à l'edqm : ex azithromycine coupée en 2 (monohydratee / dihydratee) | ajout dans les sels : 3 367 -> 3 339 clés |
| enregistrement mongo (7/12) | clés recalculées après la correction | 846 signalements et 485 médicaments mis à jour, taux identiques au test | ok | | enregistrement mongo | taux recalculés dans mongo = taux du test | identiques | ok |
| clé de molécule | solvants et notation (S) restés dans la clé (vu le 7/12 au soir) | darunavir coupé en 3 (ethanolate, glycolate propylene), dapagliflozine propanediol, cabazitaxel propanol solvate, "s sodium" = (S)-lactate de sodium | 6 corrections ciblées dans CORRECTIONS_CLES (pas dans SELS : risque d'effets de bord) : 3 339 -> 3 334 clés |
| clé de molécule | détection systématique des doublons (detection_doublons_cles.py, 8/12) | 314 doublons possibles, dont périndopril coupé en 4, bisoprolol, amlodipine, clavulanate en 3... | règle : meme partie active = fusion, autre substance = séparé ; ~95 corrections dans CORRECTIONS_CLES : 3 334 -> 3 237 clés ; après : 207 restants, uniquement voulus (B) ou hors modèle (C : homéopathie, phyto, vaccins, excipients) |
| medicaments | sans clé de molécule | 2 sur 15 845 | négligeable |

---- 3. épidémies

| étape | contrôle | résultat | décision |
|---|---|---|---|
| épidémies | chargement | 68 626 lignes (sentinelles 28 630, odissé 39 996), 1 341 résumés annuels | ok |
| épidémies | période couverte | sentinelles 2016-2026 ; ira, bronchiolite et grippe odissé seulement depuis 2020-2021 | sentinelles pour le modèle, odissé pour tableau et flask |
| épidémies | cohérence de la grippe avec les faits connus | 2021 très basse (covid, gestes barrières), 2025 la plus forte (épidémie 2024-2025) | ok |


---- 4. graphe neo4j (aura)

| étape | contrôle | résultat | décision |
|---|---|---|---|
| neo4j | médicaments chargés | 15 845 / 15 845 | ok |
| neo4j | relations VENDU_PAR | 15 845 (un labo par médicament) | ok |
| neo4j | relations CLASSE_DANS = cis avec un atc5 | 9 692 = 9 692 <| ok |
| neo4j | une seule clé par molécule après la correction du 7/12 | azithromycine et levofloxacine : 1 nœud chacune ; molecule 3 275 -> 3 254, contient 20 693 -> 20 690 | ok, graphe reconstruit |
| neo4j | taille du graphe | 22 600 noeuds, 54 419 relations (~11 % et 14 % des limites aura free) | ok |

## 4- Suite:  détail du graphe neo4j

### Construction
- script : construction_graphe_neo4j.py, source : collection medicaments (MongoDB Atlas)
- contraintes d'unicité sur Medicament.cis, Molecule.cle, Laboratoire.nom, ClasseATC.code, GroupeGenerique.id
  -> pas de doublon si on relance le script (MERGE)
- envoi par paquets de 1000 lignes, moins de 10 secondes

### Comptages après chargement| Nœuds          | Nombre |
|---|---|
| Medicament     | 15 845 |
| Molecule       | 3 250 |
| Fabricant      | 1 706 |
| GroupeGenerique | 1 543 |
| ClasseATC      | 1 267 |
| Laboratoire    | 670 |
| total          | 24 281 (limite Aura Free : 200 000) |

| Relations    | Nombre |
|---|---|
| CONTIENT     | 20 684 |
| VENDU_PAR    | 15 845 |
| CLASSE_DANS  | 9 692 |
| APPARTIENT_A | 8 189 |
| FABRIQUE     | 7 917 (6 463 valides) |
| total        | 62 327 (limite Aura Free : 400 000) |

### Contrôles
- 15 845 Medicament = 15 845 documents dans Mongo : rien de perdu
- VENDU_PAR = 15 845 : chaque médicament a bien un titulaire
- CONTIENT > nombre de médicaments : normal, un médicament peut contenir plusieurs molécules
- 2 médicaments sans clé molécule -> pas de relation CONTIENT
- CLASSE_DANS = 9 692 : 6 153 médicaments sans code ATC dans la BDPM (vérifier ok)
- test amoxicilline : 14 médicaments MITM, 3 laboratoires titulaires : apres rectification:
- 2 nd test amoxicilline : 14 médicaments MITM et 3 laboratoires avant la correction du 7/12 -> 105 médicaments et 15 laboratoires après
(les "amoxicilline trihydratée" avaient une clé à part)
  
- correction du 7/12 : les formes d'eau en français (hémihydratée, dihydratée...) restaient dans la clé
  -> l'azithromycine comptait pour 2 molécules (monohydratee et dihydratee). Découvert grâce au rattachement EDQM.
  -> ajout dans SELS, clés recalculées dans mongo (846 signalements, 485 médicaments), graphe reconstruit
  -> 3 367 -> 3 339 clés BDPM, 3 275 -> 3 254 nœuds Molecule, 20 693 -> 20 690 relations CONTIENT
  -> vérifié dans Aura : une seule azithromycine, une seule levofloxacine

### Limites
- les laboratoires sont les titulaires (qui vendent), pas les fabricants du principe actif -> à ajouter avec EDQM
- Aura Free : instance supprimée après 30 jours sans activité, snapshot à garder
  
---- 5. edqm (fabricants)

| étape | contrôle | résultat | décision |
|---|---|---|---|
| edqm | lecture du fichier | 9 607 lignes, 9 607 numéros de certificat différents | ok, 1 ligne = 1 certificat |
| edqm | pays (2 lettres à la fin du titulaire) | 9 600 / 9 607 lisibles, 7 exceptions (irlande, corée) | corrigées à la main au chargement |
| edqm -> molécule | rattachement aux clés | 78,4 % -> 91,0 % des certificats en 5 tours | ok, règles figées |
| edqm -> bdpm | contrôle croisé des clés | formes d'eau restées dans les clés bdpm | corrigé (voir section 2) |
| edqm -> bdpm | sels gardés dans les clés bdpm (bromure...) | cohérent dans la bdpm, gêne seulement le lien | pont de 27 clés, bdpm pas modifiée |
| neo4j -> mongo | indicateurs par molécule (indicateurs_graphe.py) | 3 250 molécules ; fabricants connus pour 748, dont 545 MITM sur 1 350 (40 %) | 0 fabricant = inconnu, pas zéro : champ fabricants_connus |
| edqm -> neo4j | chargement | 8 775 certificats dans mongo (fabricants_cep), 1 706 Fabricant et 7 917 FABRIQUE dans neo4j (6 463 valides) | ok, 3 lignes sans molécule ignorées |



---- 6. réseau des fabricants (networkx)

| étape | contrôle | résultat | décision |
|---|---|---|---|
| reproductibilité | ordre des liens et des molécules variable entre 2 lancements | louvain donnait un autre résultat avec la meme graine | tri avant calcul (sort_values, sorted) |
| pagerank | comparé à l'indicateur simple (somme des poids) | corrélation des rangs 0,92 | pagerank confirme l'indicateur simple, plus facile à expliquer |
| louvain v1 | stabilité sur 10 graines | groupe amoxicilline de 47 à 228 molécules, 3 à 8 bêta-lactamines sur 10 | instable : les fabricants généralistes (TAPI, Apitoria...) relient tout |
| louvain v2 | poids = 1 / nb de molécules du fabricant, 10 graines | groupe amoxicilline de 32 à 37 molécules, 10 / 10 bêta-lactamines à chaque fois | stable, gardé : communauté = molécules qui tomberaient ensemble |
| louvain v2 après fusion des clés | stabilité sur 10 graines | 10 / 10 bêta-lactamines toujours ensemble ; taille du groupe de 27 à 67 (frontière avec les produits de fermentation) | noyau stable présenté, frontière à affiner (résolution) |


---- 7. liens médicaments <-> épidémies

| étape | contrôle | résultat | décision |
|---|---|---|---|
| référentiel | table faite à la main d'après les usages | pas assez précise, contredite par la HAS (bronchiolite) | abandonnée -> plan hivernal ANSM |
| sentinelles ANSM | présence dans nos clés | 8 / 8 trouvées | ok |
| associations | molécules qui héritaient du lien (caféine, opium, ibuprofène) | via "paracétamol + ..." | seulement les médicaments à une seule molécule : 37 -> 28 -> 25 molécules liées (après fusion des clés) |
| epidemies_annee | nom du champ maladie | dans _id (créé par $group puis $out) | lu avec "_id.maladie" |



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



## 8- épidémies : table pour le modèle (epidemies_modele)

vérification faite avec verification_epidemies.py (lecture seule), table construite avec table_epidemies_modele.py

problèmes trouvés dans epidemies_annee (1341 lignes) :
- odisse grippe : classes d'âge qui se chevauchent (00-14 = 00-04 + 05-14, tous âges contient tout) -> additionner compterait 3 ou 4 fois
- deux écritures : "tous âges" et "Tous âges"
- grippe : deux sources à partir de 2021 qui ne mesurent pas la même chose (sentinelles = consultations, odisse = urgences)
- odisse grippe n'a pas de niveau france, seulement des régions
- ira et bronchiolite commencent en 2020 ; ira 2020 n'a que 38 semaines (début de la surveillance)
- 2026 incomplète (47 semaines), 2016 aussi (50 semaines), 2020 a 53 semaines

règles retenues :
- niveau france seulement (les signalements de pénurie sont nationaux)
- une source par maladie : grippe et ira -> sentinelles, bronchiolite -> odisse (moins de 1 an)
- pic et moyenne, pas total (le total dépend du nombre de semaines)
- ira 2020 mise à vide ; 2026 marquée annee_complete = False
- année civile gardée, alignée sur la cible (signalement en N+1) : les pics tombent surtout en décembre-février, donc l'année N contient surtout la fin de l'hiver N-1/N
- [perspective] découper par saison (semaine 40 à semaine 39) au lieu de l'année civile

résultat : 11 lignes (2016-2026). grippe complète, ira et bronchiolite à partir de 2020/2021.
à noter : grippe 2021, pic à 58 contre 300 à 600 les autres années -> l'hiver du confinement, presque pas de grippe

## 9- table de variables (table_variables)

une ligne = une molécule mitm x une année N (2019 à 2024) -> 7776 lignes (1296 molécules x 6 ans), 30 colonnes
construite avec table_variables.py, vérifications avec verification_cible.py

cible = au moins un signalement ansm de la molécule l'année N+1
- part de 1 selon les années : 31.9 % (N=2019) à 53.1 % (N=2022) -> équilibré, on garde "au moins 1"
- forte hausse dans le temps : en partie les obligations de déclaration renforcées depuis 2021, pas seulement plus de pénuries -> l'année est une variable du modèle, et on teste sur la dernière année
- le nombre de signalements dépend de la taille de la molécule (médiane 3, max 203 dans l'année) -> on prend "au moins 1" et nb_medicaments sert de contrôle

référence à battre : "signalée en N -> signalée en N+1" a raison dans 76.5 % des cas
- mais elle rate toutes les nouvelles pénuries : 1036 molécules non signalées en N le sont en N+1
- le modèle sera jugé aussi sur sa capacité à les repérer

fabricants inconnus pour 759 molécules sur 1296 (4554 lignes) :
- pour elles nb_fabricants, nb_pays, nb_fabricants_cn_in valent 0 alors que la vraie valeur est inconnue
- donc deux modèles : A (1296 molécules, sans les variables fabricants) et B (537 molécules, avec)
- la comparaison A / B dit si connaître la chaîne de fabrication aide à anticiper

anachronisme : la structure (fabricants, laboratoires, génériques) est celle d'aujourd'hui, la même pour toutes les années
-> [perspective / bonus] fabricants valides chaque année avec les dates des certificats edqm

demande (open medic, 2018-2025) :
- open medic = remboursements en ville seulement, pas l'hôpital -> 374 molécules mitm (29 %) n'ont aucune boite en ville : demande invisible, pas absente -> variable vendu_en_ville
- 1 ligne avec des boites négatives (régularisation) -> mise à 0
- evol_boites = log(boites N) - log(boites N-1), de -11 à +15.6 (molécules qui apparaissent ou disparaissent en ville) -> à plafonner pour le modèle
- prix_moyen_N jusqu'à 65 000 € la boite (traitements rares) -> log pour le modèle

classe atc : la plus fréquente parmi les médicaments de la molécule, aucune molécule sans classe
- atc1 (14 classes) pour le modèle, atc3 pour la description et tableau
- en tête : L (248), J (229), B (169), N (160)

lien hivernal : 25 molécules seulement (8 fort, 17 moyen) -> la variable grippe_x_lien pèsera peu dans le modèle, ces molécules sont surtout étudiées en analyse descriptive

à transformer ou retirer au moment du modèle :
- nb_fabricants_gmp presque toujours 0 (moyenne 0.02) -> description seulement
- communaute est un numéro de groupe, pas une quantité -> on utilise taille_communaute et nb_mitm_communaute
- nb_sig_N, nb_medicaments, prix_moyen_N très asymétriques -> log




