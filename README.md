# GéoCommune Diamniadio

Observatoire open source de l'urbanisation, du risque d'inondation et de l'accès aux services de santé de la commune de Diamniadio (Sénégal).

Projet intégrateur — Licence 2 Géomatique et Développement d'Application (GDA), ISI, 2026-2027. Enseignant : Ousmane Faye.

## Questions traitées

| Code | Question |
| --- | --- |
| Q1 | Comment la surface bâtie a-t-elle évolué entre 2018 et 2025 ? |
| Q2 | Quels bâtiments, parcelles et habitants se trouvent en zone exposée à l'inondation ? |
| Q3 | Quelle part de la population vit loin d'un poste de santé, et où en implanter un nouveau ? |

## Équipe

| Membre | Rôle | Compte GitHub |
| --- | --- | --- |
| Moustapha Gning | Chef de projet (tous les lots) | gningt455-ai |
| À compléter | Base de données et cadastre | À compléter |
| À compléter | Télédétection et cartographie | À compléter |

## Arborescence

```
.
├── .github/            # CI (GitHub Actions) et modèle de pull request
├── analyses/           # Notebooks et scripts du lot 3 (kappa, Dijkstra, p-médian, khi-deux)
├── atlas/              # Mises en page QGIS et PDF de l'atlas
├── backend/            # API Python (FastAPI)
├── data/               # Données locales régénérées par les scripts (ignorées par Git)
├── db/
│   ├── init/           # Schéma SQL chargé au premier démarrage de PostGIS
│   └── checks/         # Requêtes de contrôle topologique du parcellaire
├── deploy/             # Script de sauvegarde, notes serveur Ubuntu
├── docs/
│   └── uml/            # Diagrammes PlantUML (lot 1)
├── frontend/           # Interface React + Vite + MapLibre GL JS
├── nginx/              # Configuration du proxy inverse
├── qgis/               # Projet QGIS de numérisation du parcellaire
├── scripts/
│   ├── extraction/     # Extraction Earth Engine / Digital Earth Africa
│   └── import/         # Import des résultats dans PostGIS
└── docker-compose.yml  # Lance toute la pile
```

## Installation

Prérequis : Docker et Docker Compose.

```bash
git clone https://github.com/<organisation>/geocommune-diamniadio.git
cd geocommune-diamniadio
cp .env.example .env      # puis modifier les mots de passe
docker compose up -d
```

Services lancés :

| Service | Rôle | Adresse locale |
| --- | --- | --- |
| db | PostgreSQL + PostGIS + pgRouting | localhost:5432 |
| geoserver | Publication WMS / WFS | http://localhost/geoserver/ |
| backend | API Python | http://localhost/api/ |
| nginx | Proxy inverse (et interface React une fois construite) | http://localhost/ |

## Données et licences

Système de référence de travail : UTM 28N (EPSG:32628).

| Donnée | Producteur | Licence |
| --- | --- | --- |
| Limite communale de Diamniadio | OpenStreetMap, relation 12982164, extraite le 2026-12-03 (72,6 km²) | ODbL |
| Sentinel-2 L2A | Copernicus | Accès libre |
| Google Open Buildings v3 | Google Research | CC BY 4.0 ou ODbL |
| OpenStreetMap | Contributeurs OSM | ODbL |
| Copernicus DEM GLO-30 | Copernicus | Licence gratuite |
| ESA WorldCover | ESA | CC BY 4.0 |
| WorldPop 100 m | WorldPop | CC BY 4.0 |
| WOfS | Digital Earth Africa | Accès libre |

Le parcellaire est numérisé par l'équipe ; propriétaires et titres fonciers sont fictifs.

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md) : branches, pull requests et format des messages de commit.

---

## Summary (English)

GéoCommune Diamniadio is an open-source territorial observatory for the municipality of Diamniadio, Senegal. It answers three questions with figures and maps: how built-up area changed between 2018 and 2025, which buildings, parcels and inhabitants are exposed to flooding, and which share of the population lives far from a health post by road, with an optimal site for a new one. The stack uses only open data (Sentinel-2, OpenStreetMap, Google Open Buildings, Copernicus DEM, WorldPop) and free software: Google Earth Engine, PostgreSQL/PostGIS/pgRouting, GeoServer, a Python API, React with MapLibre GL JS, deployed with Docker Compose behind Nginx over HTTPS. Run `docker compose up -d` to start the whole stack.
