# Pénuries de médicaments essentiels en France

Projet final de la POEC Data Analyst (AJC Formation), décembre 2026.

**La question :** quels médicaments essentiels risquent la pénurie en France et pourquoi ?

**Le projet :** pour chacune des 1 296 molécules d'intérêt thérapeutique majeur (MITM), un faisceau d'indicateurs pour constater les pénuries, comprendre ce qui les favorise et anticiper celles de l'année suivante.

## Les données (toutes publiques)

| Source | Contenu | Format |
|---|---|---|
| BDPM + liste MITM | médicaments, compositions, génériques, prix | CSV `;` + TXT tabulé + JSON |
| ANSM | signalements de ruptures 2019-2025, situation ville / hôpital | XLSX par année + pages HTML |
| Open Medic | boîtes remboursées par an (ville seulement) | CSV d'environ 460 Mo par an (ZIP) |
| EDQM | certificats CEP des fabricants de principes actifs | TXT tabulé |
| Sentinelles | grippe, IRA, par semaine | JSON |
| Odissé | bronchiolite, grippe aux urgences | Parquet |

Le lien entre les sources : une clé molécule. 91 % des certificats de fabricants et plus de 90 % des signalements sont rattachés.

## L'architecture (médaillon)

- **bronze** : les sources brutes dans MongoDB Atlas, une collection par source
- **argent** : les données nettoyées et reliées dans Atlas (medicaments, mitm, signalements rattachés, fabricants) et le graphe Neo4j Aura (molécules, médicaments, laboratoires, fabricants)
- **or** : table_variables (une ligne par molécule et par année) et les indicateurs du graphe
- **analyse** : Python (pandas, scikit-learn, NetworkX), Spark dans Colab pour Open Medic
- **restitution** : CSV pour Tableau (12 tableaux de bord + 1 histoire), chaîne Databricks planifiée

## Se repérer dans le code

Les 43 scripts sont à la racine. Le début du nom dit leur rôle :

| Étape | Scripts |
|---|---|
| 1 : récupérer | `Recuperation_donnees_scraping-ansm.py`, `extraction_situation_ansm.py` |
| 2 : inspecter les sources | `inspection_*.py` |
| 3 : charger dans Atlas | `chargement_*.py`, `ajout_consommation_medicaments.py`, `pipeline_bdm_dispo.py` |
| 4 : préparer et relier | `contruction_medicaments.py`, `enregistrement_cles_molecules.py`, `detection_douclons_cles.py`, `comptage_mitm.py`, `table_atc_epidemies.py`, `table_epidemies_modele.py` |
| 5 : graphe Neo4j | `construction_graphe_neo4j.py`, `indicateurs_graphe.py`, `reseau_fabricants.py`, `test_resistance.py` |
| 6 : variables et analyses | `table_variables.py`, `analyses_descriptives.py`, `saisonnalite.py`, `concentration_persistance.py`, `clustering.py`, `modele_penuries.py` |
| 7 : contrôler | `verification_*.py`, `test_rattachement_*.py` |
| 8 : exporter | `export_tableau.py` → dossier `tableau` |

Les dossiers : `donnees_brut` (sources), `pages_ansm` (pages ANSM téléchargées), `graphiques` et `figures` (images), `tableau` (CSV pour Tableau), `databricks` (notebook exporté).

## La documentation

| Fichier | Ce qu'il contient |
|---|---|
| `donnees_brut/Sources.md` | chaque source : d'où elle vient, quand, comment, les pièges, la clé de molécule |
| `qualite_donnees.md` | chaque contrôle fait, son résultat et la décision prise |
| `resultats_analyses.md` | les résultats des analyses, du modèle, du clustering et du test de résistance |
| `requetes_atlas.md` | les requêtes MongoDB |
| `idees_et_perspectives.md` | les idées notées pendant le projet et l'architecture cible |

## Pour lancer le projet

1. installer les librairies : `pip install -r requirements.txt`
2. créer un fichier `config.py` à la racine avec le mot de passe Atlas (`MDP_ATLAS = "..."`) : ce fichier n'est pas sur GitHub
3. lancer les scripts dans l'ordre des étapes ci-dessus

## Les résultats principaux

- 77,6 % des MITM signalées au moins une fois entre 2019 et 2025, 163 signalées les 7 années
- 2 certificats de fabricants sur 3 viennent d'Inde ou de Chine
- prédire l'année suivante : AUC 0,868 (régression logistique) contre 0,764 pour la règle simple
- sur les nouvelles pénuries : les 20 % de molécules les plus à risque en contiennent 43 à 45 %
- les fabricants n'améliorent pas la prédiction (AUC 0,837 sans, 0,836 avec) : ils mesurent la vulnérabilité en cas de crise (test de résistance : sans l'Inde et la Chine, 383 molécules sur 537 perdent au moins la moitié de leurs fabricants)

## Les limites

- un signalement n'est pas une pénurie réelle : les obligations de déclaration sont renforcées depuis 2021
- fabricants connus pour 537 molécules sur 1 296, sans volumes ni stocks
- consommation Open Medic : ville seulement, pas l'hôpital

## Ce que je ferais ensuite

- un dossier par étape, les CSV produits dans `sorties/`, une seule connexion Atlas dans `connexion.py`
- un script `mise_a_jour.py` qui enchaîne les étapes
- automatiser la mise à jour des données Sentinelles chaque semaine
- les contrôles en tests automatiques (pytest)
- une application Flask à partir de la fiche molécule
