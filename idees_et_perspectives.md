# Idées et perspectives

> les idées notées pendant le projet 
> on n'y touche que si le cœur du projet est fini 
> -> sert aussi pour la diapo "perspectives" de la soutenance, et pour continuer le projet après sur github

légende : [bonus] si le temps le permet avant le 9 | [après] après la soutenance | [perspective] à dire à l'oral seulement

---- 1. outils
- [bonus] tester databricks (45 min) : charger un fichier, se connecter à atlas, voir si structured streaming marche en version gratuite
- [bonus] spark sql : refaire quelques calculs d'open medic en sql dans le notebook (montrer python et sql côte à côte)
- [bonus] comparatif spark / polars sur open medic (conseil du prof) + parquet partitionné par année
- [après] refaire l'étape spark d'open medic sur databricks

---- 2. mises à jour automatiques
- [bonus] github actions : chaque semaine, télécharger les nouvelles semaines sentinelles et odissé et les ajouter dans atlas
  (petites données : un script python suffit, pas besoin de spark)
- [bonus] open medic : détection des corrections une fois par mois (api data.gouv : date de modif + taille)
  -> on relance spark seulement pour l'année qui a changé
- [après] mise à jour automatique de la situation ansm (mon script de scraping, planifié)

---- 3. temps réel (données simulées, à indiquer partout)
- [bonus / après] flux simulé de ventes en pharmacie (~20 000 pharmacies), basé sur les vraies proportions d'open medic
  -> spark structured streaming : boîtes par molécule et par région sur des fenêtres de temps
  -> alerte quand une molécule dépasse sa vente habituelle
  -> démo : injecter un pic épidémique simulé (ex bronchiolite en île-de-france)
- [bonus / après] même générateur avec des hôpitaux (attention : aucune vraie donnée hospitalière pour calibrer)

---- 4. application et visualisation
- [bonus] mettre flask en ligne (render, pythonanywhere...)
- [bonus] page usagers / données simulées si doctoome ne répond pas
- [après] tableau public : lien sur github, linkedin et le cv

---- 5.a données qui manquent (perspectives pour la soutenance)
- [perspective] snds (via le health data hub) : chaque délivrance, de l'ordre du milliard de lignes par an -> vrai big data
- [perspective] dp-ruptures (ordre des pharmaciens) : les ruptures vues en pharmacie, en direct
- [perspective] stocks des laboratoires, des grossistes et des hôpitaux
- [perspective] consommation des hôpitaux (pmsi, pharmacies d'hôpital) : open medic ne couvre que la ville
- [perspective] causes des ruptures (absentes des fichiers publics)
- [perspective] sites de fabrication des principes actifs (edqm)
- [perspective] sites de fabrication des principes actifs : edqm fait (cep) ; il manque les asmf (confidentiels) et les volumes produits
- [perspective] avec ces données : spark sur un vrai cluster, stockage distribué (hdfs, s3), traitement en flux
- 
---- 5b. comparaison avec les états-unis
- [après] est-ce que les mêmes molécules manquent en france et aux états-unis ?
  -> si oui : cause plutôt mondiale (peu de fabricants de principes actifs dans le monde)
  -> si non : cause plutôt française, par exemple des prix plus bas
- [après] comparer les prix : prix moyen par boîte en france (open medic) et prix publics aux us (nadac)
- [après] sources us : liste des pénuries de la fda (accès via openfda, à vérifier) et nadac pour les prix
- [après] difficulté : les us n'utilisent ni le cis ni l'atc (codes ndc / rxnorm)
  -> rattacher par la molécule, comme avec la clé dci
  
---- 5c fabricants de principes actifs (en amont des titulaires)
- [fait le 03/12] base des CEP de l'edqm téléchargée (export complet, mis à jour chaque jour, réutilisation libre si source citée)
  -> à relier aux clés de molécule (noms en anglais) : nombre de fabricants certifiés, pays (inde, chine...), retraits au fil des années
  -> à décider : indicateur du cœur du projet (famille dépendance) ou bonus
-    -> [fait le 07/12] cœur du projet : 91 % des certificats reliés, 1 706 fabricants dans neo4j, indicateurs par molécule
     (nb de fabricants, part chine + inde, suspensions pour non-respect des bonnes pratiques), pagerank et louvain
- [bonus / après] liste des dmf de la fda (états-unis) : publique et téléchargeable en excel
  -> complète l'edqm pour une vision mondiale des fabricants (beaucoup de fabricants indiens et chinois)
  -> rejoint la comparaison avec les états-unis (section 5b)
- [après] eudragmdp (agence européenne du médicament) : certificats de bonnes pratiques de fabrication des sites, y compris hors europe
  -> consultable en ligne ; téléchargement complet à vérifier (robots.txt et conditions d'utilisation)
- [perspective] les dossiers asmf sont confidentiels : le nombre de fabricants reste sous-estimé, même avec l'edqm et la fda

---- 6. github et portfolio (après la soutenance)
- [après] rendre le dépôt public, readme propre, captures vérifiées (pas de mot de passe visible)
- [après] readme de profil github (vehils/vehils) : outils, projets, parcours
- [après] bio et photo du profil github, lien linkedin
- [après] mettre les anciens projets openclassrooms sur github
  

---- 7. choix techniques du 04/12
- neo4j sur aura (cloud) et pas desktop : colab et databricks sont dans le cloud, ils ne peuvent pas joindre une base sur mon pc
  -> pagerank et louvain avec networkx en python (la bibliothèque gds n'est pas dans aura gratuit)
  -> instance desktop "penuries" gardée en secours pour la démo
- databricks dans le cœur du projet : notebook open medic (spark + spark sql), relié à atlas et à neo4j aura
- edqm dans le cœur du projet : base cep complète, reliée aux clés de molécule (fabricants, pays)
- [perspective] hadoop / hdfs : pas utile pour mon volume (quelques go), utile avec de vrais volumes (snds, données quotidiennes des pharmacies)

---- 8. mises à jour automatiques : architecture cible (pour les diapos)
- sentinelles, odissé : chaque semaine -> github actions (script python), on ajoute les nouvelles semaines
- situation ansm (scraping) : chaque semaine -> github actions (mon script, avec ses pauses)
- open medic : chaque mois -> api data.gouv (date de modif) ; si changé : databricks job (spark) seulement pour l'année concernée
- bdpm, mitm, edqm : chaque mois -> github actions (date ou taille du fichier)
- indicateurs + modèle : recalculés après chaque mise à jour -> databricks job
- règles :
  -> garder les versions brutes datées (couche bronze)
  -> pouvoir relancer sans doublons (upsert avec une clé)
  -> vérifier avant d'écrire (contrôles qualité automatiques)
  -> garder une trace (collection journal_mises_a_jour)
  -> prévenir en cas d'échec (e-mail de github / databricks)
  -> mots de passe dans les secrets, jamais dans le code
- [bonus] une seule en démo avant la soutenance : les épidémies chaque semaine
  
---- 9. architecture à grande échelle (si on avait toutes les données et leurs mises à jour)
-> [perspective] pour la diapo finale : montrer comment le même projet passerait à l'échelle

- les données en plus :
  -> snds (via le health data hub) : chaque délivrance en pharmacie, au jour le jour (de l'ordre du milliard de lignes par an)
  -> dp-ruptures : les ruptures vues par les pharmaciens, en direct
  -> stocks des laboratoires, des grossistes et des hôpitaux
  -> consommation des hôpitaux (pmsi, logiciels des pharmacies d'hôpital)
  -> causes des ruptures, sites de fabrication (edqm, fda)

- 1. arrivée des données (ingestion)
  -> flux en continu (ventes en pharmacie, ruptures dp) : kafka
  -> fichiers par lots (snds, bdpm, open medic, edqm) : nifi ou airflow, chaque jour / semaine / mois

- 2. stockage (data lake)
  -> hdfs (hadoop) ou s3 / azure : les données découpées et réparties sur plusieurs machines
  -> format delta lake ou parquet, partitionné par date
  -> couches bronze (brut, daté) / argent (nettoyé, relié) / or (indicateurs prêts pour les tableaux de bord)

- 3. traitement
  -> spark sur un vrai cluster (databricks) : calculs par lots sur des milliards de lignes
  -> spark structured streaming : alertes en temps réel (pic de ventes d'une molécule dans une région)

- 4. bases spécialisées
  -> mongodb : fiches médicaments (documents)
  -> neo4j : réseau molécules / fabricants / laboratoires (dépendances, alternatives)

- 5. orchestration : airflow ou databricks workflows
  -> lance chaque étape dans l'ordre, relance en cas d'échec, prévient par e-mail

- 6. modèle
  -> réentraîné chaque mois, suivi des versions et des performances (mlflow)

- 7. restitution
  -> api + application (flask) : fiche médicament, niveau de vigilance, alertes
  -> tableau / power bi : tableaux de bord pour l'ansm, les ars, les pharmacies d'hôpital

- 8. sécurité et rgpd
  -> données de santé : anonymisation, accès contrôlé, hébergement certifié (hds)
  -> traçabilité de qui consulte quoi



---- 10. pistes vues les 07 et 08/12
- [après] medi (vanderbilt) : référentiel ouvert médicaments <-> indications (codes cim-10 + atc)
  -> relier toutes les maladies (diarrhée, varicelle...) et pas seulement les pathologies hivernales de l'ansm
  -> limite : données des états-unis, et une indication n'est pas une consommation réelle
- [bonus / après] valider les liens épidémies par les données : est-ce que la consommation open medic des classes
  liées monte les années de forte épidémie ? (régions x années)
- [bonus] louvain : affiner la frontière des communautés (résolution, ou garder le découpage le plus fréquent sur 10 graines)
  -> le noyau est stable (bêta-lactamines), la taille du groupe varie de 27 à 67 molécules
- [après] périmètre : il reste quelques produits homéopathiques avec perimetre = true -> revoir verification_perimetres.py
- [après] clés de molécule : 207 doublons possibles restants, voulus (autre substance) ou hors modèle
  (homéopathie, phyto, vaccins, excipients) -> à revoir si le projet s'étend à ces produits


