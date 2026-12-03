# Règles de contribution

Ces règles reprennent la section 8.2 du sujet. L'historique du dépôt sert à noter chaque membre.

## 1. Chacun commite depuis son compte

Avant le premier commit, chaque membre configure Git sur sa machine :

```bash
git config --global user.name "Prénom Nom"
git config --global user.email "adresse-du-compte-github@exemple.com"
```

Personne ne commite le travail d'un autre.

## 2. Une branche par fonctionnalité

```bash
git checkout main
git pull
git checkout -b feat/fiche-parcellaire
# ... travail, commits ...
git push -u origin feat/fiche-parcellaire
```

Puis ouvrir une pull request sur GitHub. Un **autre membre** la relit avant la fusion.

Noms de branches : `feat/...`, `fix/...`, `data/...`, `docs/...`, `ci/...`.

## 3. Un commit par étape

Chaque script, requête, composant ou correction = un commit distinct. Pas de gros commit en fin de projet.

## 4. Format des messages

```
type(partie): description précise de ce qui a été fait
```

| Type | Usage |
| --- | --- |
| `feat` | Nouvelle fonction (API, interface, table) |
| `fix` | Correction |
| `data` | Extraction ou import de données |
| `analysis` | Analyse du lot 3 |
| `docs` | Documentation, UML, rapport |
| `ci` | Intégration continue |
| `deploy` | Serveur, Docker, Nginx, sauvegardes |

Parties : `uml`, `db`, `cadastre`, `s2`, `dem`, `osm`, `pop`, `api`, `front`, `geoserver`, `nginx`, `atlas`.

Exemples :

```
docs(uml): ajoute le diagramme de classes Parcelle, Batiment, Equipement
feat(db): crée les tables parcelle et batiment avec index spatiaux
data(s2): extrait le NDBI 2018 et 2025 via l'API Earth Engine
fix(cadastre): supprime les chevauchements de la section B
feat(api): ajoute la route GET /parcelles/{id}
feat(front): affiche la couche des zones exposées
```

Messages refusés : `update`, `modif`, `final`, `correction`, `test`.

## 5. Pas de données lourdes

Rasters, exports et dumps restent hors du dépôt (voir `.gitignore`). Ils sont régénérés par les scripts de `scripts/`.
