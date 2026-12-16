-- =====================================================================
-- Modèle logique PostGIS — GéoCommune Diamniadio (version 2)
-- Traduction exacte de docs/uml/mld.puml et docs/uml/classes.puml.
-- Système de référence : UTM 28N (EPSG:32628), en mètres.
-- Chargé automatiquement au premier démarrage du conteneur « db ».
--
-- Deux parties :
--   1. Les 5 tables métier du MLD (schéma public) : parcelle, batiment,
--      equipement, zone_exposee, utilisateur.
--   2. Les couches de référence (schéma ref) : fond de carte qui sert aux
--      analyses mais ne fait pas partie du modèle métier (limite communale,
--      réseau routier importé au lot 2).
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgrouting;


-- ---------------------------------------------------------------------
-- Types énumérés (les menus de choix du diagramme de classes)
-- ---------------------------------------------------------------------
CREATE TYPE periode_bati AS ENUM ('AVANT_2018', 'APRES_2018');

CREATE TYPE type_equipement AS ENUM
    ('HOPITAL', 'CENTRE_SANTE', 'POSTE_SANTE', 'CASE_SANTE', 'ECOLE');


-- ---------------------------------------------------------------------
-- 1. Tables métier (MLD)
-- ---------------------------------------------------------------------

-- Parcelle : un terrain numérisé dans QGIS (environ 300), propriétaires fictifs
CREATE TABLE parcelle (
    id                   serial PRIMARY KEY,
    numero               text NOT NULL UNIQUE,
    section              text NOT NULL,
    proprietaire_fictif  text NOT NULL,
    titre_foncier        text,                       -- peut rester vide
    surface_m2           double precision GENERATED ALWAYS AS (ST_Area(geom)) STORED,
    geom                 geometry(Polygon, 32628) NOT NULL CHECK (ST_IsValid(geom))
);

-- Batiment : une construction issue de Google Open Buildings
-- parcelle_id reste vide pour les bâtiments hors des parcelles numérisées
CREATE TABLE batiment (
    id           serial PRIMARY KEY,
    parcelle_id  int REFERENCES parcelle(id) ON DELETE SET NULL,
    surface_m2   double precision GENERATED ALWAYS AS (ST_Area(geom)) STORED,
    periode      periode_bati NOT NULL,
    geom         geometry(Polygon, 32628) NOT NULL
);

-- Equipement : structure de santé ou école (OpenStreetMap)
-- est_propose = vrai pour le site retenu par le modèle p-médian (Q3)
CREATE TABLE equipement (
    id           serial PRIMARY KEY,
    nom          text NOT NULL,
    type         type_equipement NOT NULL,
    est_propose  boolean NOT NULL DEFAULT false,
    geom         geometry(Point, 32628) NOT NULL
);

-- ZoneExposee : zone basse exposée à l'inondation (Q2)
CREATE TABLE zone_exposee (
    id          serial PRIMARY KEY,
    source      text NOT NULL,                       -- ex. « NDWI Sentinel-2 + MNT »
    surface_m2  double precision GENERATED ALWAYS AS (ST_Area(geom)) STORED,
    geom        geometry(MultiPolygon, 32628) NOT NULL
);

-- Utilisateur : compte de l'agent communal (le citoyen n'a pas de compte)
CREATE TABLE utilisateur (
    id                 serial PRIMARY KEY,
    nom                text NOT NULL,
    email              text NOT NULL UNIQUE,
    mot_de_passe_hash  text NOT NULL                 -- jamais le mot de passe en clair
);

-- Index spatiaux GiST (accélèrent les recherches par position)
CREATE INDEX parcelle_geom_idx     ON parcelle     USING gist (geom);
CREATE INDEX batiment_geom_idx     ON batiment     USING gist (geom);
CREATE INDEX equipement_geom_idx   ON equipement   USING gist (geom);
CREATE INDEX zone_exposee_geom_idx ON zone_exposee USING gist (geom);

-- Les liens « expose » (zone_exposee - batiment) et « touche »
-- (zone_exposee - parcelle) ne sont pas stockés : ils sont calculés
-- par ST_Intersects au moment de la requête. Exemple :
--   SELECT b.id FROM batiment b JOIN zone_exposee z ON ST_Intersects(b.geom, z.geom);


-- ---------------------------------------------------------------------
-- 2. Couches de référence (hors modèle métier)
-- ---------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS ref;

-- Limite de la commune : emprise de toutes les analyses
CREATE TABLE ref.limite_communale (
    id       serial PRIMARY KEY,
    nom      text NOT NULL UNIQUE,
    source   text NOT NULL,                          -- producteur et date
    licence  text NOT NULL,
    geom     geometry(MultiPolygon, 32628) NOT NULL
);
CREATE INDEX limite_communale_geom_idx ON ref.limite_communale USING gist (geom);

-- Le réseau routier (nœuds et tronçons pour pgRouting) sera ajouté dans ce
-- schéma par le script d'import du lot 2.
