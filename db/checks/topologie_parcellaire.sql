-- Contrôle topologique du parcellaire (lot 2). Chaque requête doit renvoyer 0 ligne.

-- 1. Géométries invalides
SELECT id, numero, ST_IsValidReason(geom) AS raison
FROM parcelle
WHERE NOT ST_IsValid(geom);

-- 2. Chevauchements entre parcelles (surface commune > 0,01 m²)
SELECT a.numero AS parcelle_a, b.numero AS parcelle_b,
       ST_Area(ST_Intersection(a.geom, b.geom)) AS surface_chevauchement_m2
FROM parcelle a
JOIN parcelle b ON a.id < b.id AND ST_Intersects(a.geom, b.geom)
WHERE ST_Area(ST_Intersection(a.geom, b.geom)) > 0.01;

-- 3. Trous à l'intérieur du quartier numérisé (vides entre parcelles > 0,5 m²)
WITH polygones AS (
    SELECT (ST_Dump(ST_Union(geom))).geom AS geom FROM parcelle
),
anneaux AS (
    SELECT (ST_DumpRings(geom)).* FROM polygones   -- path[1] = 0 : contour extérieur
)
SELECT ST_Area(geom) AS surface_trou_m2, ST_AsText(ST_Centroid(geom)) AS position
FROM anneaux
WHERE path[1] > 0 AND ST_Area(geom) > 0.5;
