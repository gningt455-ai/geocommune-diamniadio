"""Importe la limite communale (data/limite_communale.gpkg) dans la table ref.limite_communale.

La limite est une couche de référence (fond de carte), rangée dans le schéma « ref »,
à part des 5 tables métier du MLD.

La base doit être lancée : docker compose up -d db

Exemple :
    python scripts/import/import_limite.py
Variable d'environnement facultative :
    DATABASE_URL=postgresql://geocommune:MOT_DE_PASSE@localhost:5432/geocommune
"""

import os
import sys
from pathlib import Path

import geopandas as gpd
import psycopg

RACINE = Path(__file__).resolve().parents[2]
ENTREE = RACINE / "data" / "limite_communale.gpkg"
EPSG_TRAVAIL = 32628


def url_base() -> str:
    """Lit DATABASE_URL, sinon la construit à partir du fichier .env."""
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    env = {}
    fichier_env = RACINE / ".env"
    if fichier_env.exists():
        for ligne in fichier_env.read_text(encoding="utf-8").splitlines():
            if "=" in ligne and not ligne.lstrip().startswith("#"):
                cle, valeur = ligne.split("=", 1)
                env[cle.strip()] = valeur.strip()
    return (f"postgresql://{env.get('POSTGRES_USER', 'geocommune')}:"
            f"{env.get('POSTGRES_PASSWORD', '')}@localhost:5432/"
            f"{env.get('POSTGRES_DB', 'geocommune')}")


def main() -> None:
    if not ENTREE.exists():
        sys.exit(f"{ENTREE} introuvable : lancer d'abord scripts/extraction/limite_communale.py")

    commune = gpd.read_file(ENTREE, layer="commune").to_crs(EPSG_TRAVAIL)
    ligne = commune.iloc[0]

    with psycopg.connect(url_base()) as conn:
        existante = conn.execute("SELECT id FROM ref.limite_communale WHERE nom = %s",
                                 (ligne["nom"],)).fetchone()
        valeurs = (ligne["source"], ligne["licence"], ligne.geometry.wkb, EPSG_TRAVAIL)
        if existante:
            conn.execute(
                "UPDATE ref.limite_communale SET source = %s, licence = %s, "
                "geom = ST_Multi(ST_GeomFromWKB(%s, %s)) WHERE id = %s",
                (*valeurs, existante[0]),
            )
            print(f"Commune mise à jour (id {existante[0]})")
        else:
            nouvel_id = conn.execute(
                "INSERT INTO ref.limite_communale (nom, source, licence, geom) "
                "VALUES (%s, %s, %s, ST_Multi(ST_GeomFromWKB(%s, %s))) RETURNING id",
                (ligne["nom"], *valeurs),
            ).fetchone()[0]
            print(f"Commune insérée (id {nouvel_id})")

        surface = conn.execute(
            "SELECT round((ST_Area(geom) / 1e6)::numeric, 1) FROM ref.limite_communale WHERE nom = %s",
            (ligne["nom"],),
        ).fetchone()[0]
        print(f"Contrôle dans PostGIS : {surface} km²")


if __name__ == "__main__":
    main()
