> requetes atlas : à copier-coller dans la barre filter (seulement la partie entre { })
> regles : une seule paire { }, pas de commentaires //, noms de champs entre guillemets

## medicaments
- doliprane (filter) :              {"cis": "66567738"}
- afficher que la clé (project) :   {"denomination": 1, "substances": 1, "cles_molecule": 1}
- chercher par nom (filter) :       {"denomination": {"$regex": "DOLIPRANE 1000"}}
- une molécule (filter) :           {"cles_molecule": "paracetamol"}
- les mitm (filter) :               {"mitm": true}

## signalements_ansm
- signalements 2019 (filter) :      {"annee_fichier": 2019}
- non rattachés (filter) :          {"rattache_molecule": false}
- non rattachés 2019 (filter) :     {"annee_fichier": 2019, "rattache_molecule": false}
- une molécule (filter) :           {"cles_molecule": "amoxicilline"}
- afficher l'essentiel (project) :  {"nom": 1, "dci_liste": 1, "annee_fichier": 1, "cles_molecule": 1, "rattache_molecule": 1}

## pipeline d'agrégation : les laboratoires les plus touchés (collection medicaments)
> dans compass : onglet Aggregations, mode TEXT, coller tout le tableau [ ]
> le même pipeline existe en python (pymongo, aggregate()) dans le script d'analyses
> en tête : VIATRIS SANTE 521 médicaments signalés sur 823 (63,3 %), ARROW 450 / 781, BIOGARAN 434 / 835

```
[
  {"$match": {"perimetre": true}},
  {"$group": {
    "_id": "$titulaire",
    "total": {"$sum": 1},
    "avec_signalement": {"$sum": {"$cond": [
      {"$gt": [{"$size": {"$objectToArray": {"$ifNull": ["$signalements_par_annee", {}]}}}, 0]}, 1, 0]}}
  }},
  {"$match": {"total": {"$gte": 20}}},
  {"$addFields": {"taux": {"$round": [{"$multiply": [{"$divide": ["$avec_signalement", "$total"]}, 100]}, 1]}}},
  {"$sort": {"avec_signalement": -1}},
  {"$limit": 15}
]
```
