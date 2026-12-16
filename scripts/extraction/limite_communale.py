"""Extrait la limite communale de Diamniadio et l'enregistre en UTM 28N.

Source par défaut : OpenStreetMap (relation boundary=administrative, admin_level=8),
licence ODbL, via le service de géocodage Nominatim.

Source de secours : un fichier local (par exemple GADM 4.1 niveau 4, champ NAME_4).
Attention : la licence GADM interdit la redistribution, le fichier ne doit donc
jamais être commité (data/ est exclu par .gitignore).

Exemples :
    python scripts/extraction/limite_communale.py
    python scripts/extraction/limite_communale.py --source fichier \
        --fichier data/gadm41_SEN_4.json --champ NAME_4 --valeur Diamniadio
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import geopandas as gpd

EPSG_TRAVAIL = 32628  # UTM 28N
RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "data" / "limite_communale.gpkg"
REQUETE_OSM = "Commune de Diamniadio, Rufisque, Dakar, Sénégal"


def depuis_osm(requete: str) -> gpd.GeoDataFrame:
    """Récupère le polygone de la commune dans OpenStreetMap."""
    import osmnx as ox

    gdf = ox.geocode_to_gdf(requete)
    gdf = gdf[gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    if gdf.empty:
        sys.exit(f"Aucun polygone trouvé dans OSM pour « {requete} ».")
    return gpd.GeoDataFrame(
        {
            "nom": ["Diamniadio"],
            "source": [f"OpenStreetMap, {gdf.iloc[0].get('osm_type', 'relation')} "
                       f"{gdf.iloc[0].get('osm_id', '?')}, extrait le {date.today():%Y-%m-%d}"],
            "licence": ["ODbL 1.0 - © contributeurs OpenStreetMap"],
        },
        geometry=[gdf.geometry.iloc[0]],
        crs=gdf.crs,
    )


def depuis_fichier(chemin: Path, champ: str, valeur: str) -> gpd.GeoDataFrame:
    """Lit la commune dans un fichier local (GADM, COD-AB...)."""
    gdf = gpd.read_file(chemin)
    if champ not in gdf.columns:
        sys.exit(f"Champ « {champ} » absent. Champs disponibles : {list(gdf.columns)}")
    gdf = gdf[gdf[champ].str.lower() == valeur.lower()]
    if gdf.empty:
        sys.exit(f"Aucune entité avec {champ} = {valeur} dans {chemin}.")
    return gpd.GeoDataFrame(
        {
            "nom": [valeur],
            "source": [f"{chemin.name}, extrait le {date.today():%Y-%m-%d}"],
            "licence": ["À compléter selon la source du fichier"],
        },
        geometry=[gdf.geometry.union_all()],
        crs=gdf.crs,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=["osm", "fichier"], default="osm")
    parser.add_argument("--requete", default=REQUETE_OSM, help="Requête Nominatim (source osm)")
    parser.add_argument("--fichier", type=Path, help="Fichier vectoriel (source fichier)")
    parser.add_argument("--champ", default="NAME_4", help="Champ du nom de commune")
    parser.add_argument("--valeur", default="Diamniadio", help="Nom de la commune recherchée")
    parser.add_argument("--sortie", type=Path, default=SORTIE)
    args = parser.parse_args()

    if args.source == "osm":
        commune = depuis_osm(args.requete)
    else:
        if not args.fichier:
            sys.exit("--fichier est obligatoire avec --source fichier")
        commune = depuis_fichier(args.fichier, args.champ, args.valeur)

    commune = commune.to_crs(EPSG_TRAVAIL)
    commune["geometry"] = commune.geometry.make_valid()

    surface_km2 = commune.geometry.area.iloc[0] / 1e6
    print(f"Commune : {commune['nom'].iloc[0]}")
    print(f"Source  : {commune['source'].iloc[0]}")
    print(f"Surface : {surface_km2:.1f} km² (à comparer avec la surface officielle)")

    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    commune.to_file(args.sortie, layer="commune", driver="GPKG")
    print(f"Enregistré : {args.sortie}")


if __name__ == "__main__":
    main()
