-- Modèle logique PostGIS — GéoCommune Diamniadio (lot 1)
-- Cohérent avec docs/uml/classes.puml. Système de référence : UTM 28N (EPSG:32628).
-- Chargé automatiquement au premier démarrage du conteneur db.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgrouting;

CREATE TYPE periode_bati AS ENUM ('AVANT_2018', 'APRES_2018');
CREATE TYPE type_equipement AS ENUM ('POSTE_SANTE', 'ECOLE');
CREATE TYPE role_utilisateur AS ENUM ('AGENT', 'ADMIN');

CREATE TABLE commune (
    id       serial PRIMARY KEY,
    nom      text NOT NULL,
    source   text NOT NULL,          -- producteur et date de la limite communale
    licence  text NOT NULL,
    geom     geometry(MultiPolygon, 32628) NOT NULL
);

CREATE TABLE parcelle (
    id                   serial PRIMARY KEY,
    commune_id           int NOT NULL REFERENCES commune(id),
    numero               text NOT NULL UNIQUE,
    section              text NOT NULL,
    proprietaire_fictif  text NOT NULL,
    titre_foncier        text,
    surface_m2           double precision GENERATED ALWAYS AS (ST_Area(geom)) STORED,
    geom                 geometry(Polygon, 32628) NOT NULL CHECK (ST_IsValid(geom))
);

CREATE TABLE batiment (
    id                 serial PRIMARY KEY,
    commune_id         int NOT NULL REFERENCES commune(id),
    parcelle_id        int REFERENCES parcelle(id),   -- NULL si hors du quartier numérisé
    id_open_buildings  text,
    confiance          real,
    periode            periode_bati,
    surface_m2         double precision GENERATED ALWAYS AS (ST_Area(geom)) STORED,
    geom               geometry(Polygon, 32628) NOT NULL
);

CREATE TABLE equipement (
    id          serial PRIMARY KEY,
    commune_id  int NOT NULL REFERENCES commune(id),
    osm_id      bigint,
    nom         text,
    type        type_equipement NOT NULL,
    est_propose boolean NOT NULL DEFAULT false,      -- site retenu par le modèle p-médian
    geom        geometry(Point, 32628) NOT NULL
);

CREATE TABLE zone_exposee (
    id                serial PRIMARY KEY,
    commune_id        int NOT NULL REFERENCES commune(id),
    source            text NOT NULL,                 -- 'NDWI Sentinel-2' ou 'WOfS' croisé avec le MNT
    date_observation  date,
    surface_m2        double precision GENERATED ALWAYS AS (ST_Area(geom)) STORED,
    geom              geometry(MultiPolygon, 32628) NOT NULL
);

CREATE TABLE maille_population (
    id                 serial PRIMARY KEY,
    commune_id         int NOT NULL REFERENCES commune(id),
    population         double precision NOT NULL,
    poste_sante_id     int REFERENCES equipement(id), -- poste de santé le plus proche par la route
    distance_sante_m   double precision,
    geom               geometry(Polygon, 32628) NOT NULL
);

CREATE TABLE utilisateur (
    id                serial PRIMARY KEY,
    nom               text NOT NULL,
    email             text NOT NULL UNIQUE,
    mot_de_passe_hash text NOT NULL,
    role              role_utilisateur NOT NULL DEFAULT 'AGENT'
);

-- Index spatiaux
CREATE INDEX commune_geom_idx           ON commune           USING gist (geom);
CREATE INDEX parcelle_geom_idx          ON parcelle          USING gist (geom);
CREATE INDEX batiment_geom_idx          ON batiment          USING gist (geom);
CREATE INDEX equipement_geom_idx        ON equipement        USING gist (geom);
CREATE INDEX zone_exposee_geom_idx      ON zone_exposee      USING gist (geom);
CREATE INDEX maille_population_geom_idx ON maille_population USING gist (geom);

-- Le réseau routier (tables ways / ways_vertices_pgr) est créé par osm2pgrouting au lot 2.
