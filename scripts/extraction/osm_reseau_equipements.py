r"""Extrait d'OpenStreetMap le réseau routier, les postes de santé et les écoles autour de Diamniadio.

La zone d'extraction = la commune + une zone tampon (3 km par défaut) : le poste de santé
le plus proche d'un habitant peut se trouver dans une commune voisine.

Sorties (UTM 28N, EPSG:32628) :
  data/osm/reseau_routier.gpkg  couches « noeuds » et « troncons » (identifiants u / v
                                prêts pour pgRouting et Dijkstra, longueur en mètres)
  data/osm/equipements.gpkg     couches « sante » et « ecoles » (points), avec un champ
                                dans_commune (1 = dans la commune, 0 = zone tampon)

Licence : ODbL 1.0 - © contributeurs OpenStreetMap.

Exemples :
    python scripts/extraction/osm_reseau_equipements.py
    python scripts/extraction/osm_reseau_equipements.py --tampon 5000 --reseau all
    python scripts/extraction/osm_reseau_equipements.py --serveur kumi

Si un serveur répond « 502 » ou « at capacity », il est surchargé : réessayer plus tard
ou choisir un autre serveur avec --serveur.

Sans serveur (hors ligne) : lire l'export Geofabrik du Sénégal (dossier décompressé ou .zip)
téléchargé sur https://download.geofabrik.de/africa/senegal-and-gambia.html
    python scripts/extraction/osm_reseau_equipements.py --source geofabrik --geofabrik "C:\...\senegal-and-gambia-latest-free.shp"
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import geopandas as gpd
import osmnx as ox
import pandas as pd
import shapely

RACINE = Path(__file__).resolve().parents[2]
LIMITE = RACINE / "data" / "limite_communale.gpkg"
SORTIE = RACINE / "data" / "osm"
EPSG_TRAVAIL = "EPSG:32628"

SERVEURS = {
    "defaut": "https://overpass-api.de/api",
    "kumi": "https://overpass.kumi.systems/api",
    "coffee": "https://overpass.private.coffee/api",
}

TAGS_SANTE = {"amenity": ["hospital", "clinic", "doctors", "health_post"],
              "healthcare": ["hospital", "clinic", "centre", "doctor", "health_post"]}
TAGS_ECOLES = {"amenity": ["school", "kindergarten", "college", "university"]}


def aplatir(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Transforme les listes en texte (le format GeoPackage n'accepte pas les listes)."""
    for col in gdf.columns:
        if col != gdf.geometry.name and gdf[col].map(lambda v: isinstance(v, list)).any():
            gdf[col] = gdf[col].map(lambda v: "; ".join(map(str, v)) if isinstance(v, list) else v)
    return gdf


def points_equipements(zone_wgs84, tags: dict, commune_utm) -> gpd.GeoDataFrame:
    try:
        gdf = ox.features_from_polygon(zone_wgs84, tags=tags)
    except ox._errors.InsufficientResponseError:
        return gpd.GeoDataFrame(columns=["osm_type", "osm_id", "nom", "type", "dans_commune",
                                         "geometry"], geometry="geometry", crs=EPSG_TRAVAIL)
    gdf = gdf.reset_index().to_crs(EPSG_TRAVAIL)
    gdf["geometry"] = gdf.geometry.representative_point()   # bâtiment -> point
    colonnes = [c for c in ("amenity", "healthcare") if c in gdf.columns]
    gdf["type"] = gdf[colonnes].bfill(axis=1).iloc[:, 0] if colonnes else None
    gdf["nom"] = gdf["name"] if "name" in gdf.columns else None
    gdf["dans_commune"] = gdf.geometry.within(commune_utm).astype(int)
    gdf = gdf.rename(columns={"element": "osm_type", "id": "osm_id"})
    gdf = gdf[["osm_type", "osm_id", "nom", "type", "dans_commune", "geometry"]]
    return gdf.drop_duplicates(subset=["osm_type", "osm_id"])


# ---------------------------------------------------------------- source Geofabrik (hors ligne)
ROUTES_CARROSSABLES = {
    "motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
    "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
    "residential", "living_street", "service", "road", "track",
}
FCLASS_SANTE = {"hospital", "clinic", "doctors"}
FCLASS_ECOLES = {"school", "kindergarten", "college", "university"}


def chemin_couche(source: Path, nom: str) -> str:
    """Chemin d'une couche Geofabrik, dans un dossier décompressé ou dans le .zip."""
    if source.is_dir():
        fichier = source / f"{nom}.shp"
        if not fichier.exists():
            sys.exit(f"{fichier} introuvable : vérifier le dossier Geofabrik.")
        return str(fichier)
    if source.is_file():
        return f"zip://{source}!{nom}.shp"
    sys.exit(f"{source} introuvable.")


def lire_couche(source: Path, nom: str, zone_wgs84) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(chemin_couche(source, nom), bbox=zone_wgs84.bounds)
    gdf = gdf.set_crs(4326, allow_override=True)
    return gdf[gdf.intersects(zone_wgs84)]


def reseau_geofabrik(source: Path, zone_wgs84, reseau: str):
    """Construit nœuds et tronçons (u, v) à partir de gis_osm_roads_free_1.

    Les voies OSM ne sont pas coupées aux carrefours : on les découpe à chaque
    intersection (« noding ») pour obtenir un graphe utilisable par Dijkstra.
    """
    routes = lire_couche(source, "gis_osm_roads_free_1", zone_wgs84)
    if reseau.startswith("drive"):
        routes = routes[routes["fclass"].isin(ROUTES_CARROSSABLES)]
    routes = routes.to_crs(EPSG_TRAVAIL).explode(index_parts=False)
    routes = routes[routes.geometry.geom_type == "LineString"].reset_index(drop=True)

    # Découpage aux intersections
    noede = shapely.union_all(routes.geometry.values)
    segments = [g for g in shapely.get_parts(noede) if g.geom_type == "LineString" and g.length > 0]
    troncons = gpd.GeoDataFrame(geometry=segments, crs=EPSG_TRAVAIL)

    # Attributs de la voie d'origine, retrouvés par le milieu de chaque tronçon
    milieux = gpd.GeoDataFrame(geometry=troncons.geometry.interpolate(0.5, normalized=True),
                               crs=EPSG_TRAVAIL)
    attributs = [c for c in ("osm_id", "fclass", "name", "oneway", "maxspeed") if c in routes.columns]
    jointure = gpd.sjoin_nearest(milieux, routes[attributs + ["geometry"]], how="left",
                                 max_distance=1.0)
    jointure = jointure[~jointure.index.duplicated(keep="first")]
    for col in attributs:
        troncons[col] = jointure[col].values

    # Nœuds = extrémités des tronçons (arrondies au centimètre)
    ids, points = {}, []

    def id_noeud(xy):
        cle = (round(xy[0], 2), round(xy[1], 2))
        if cle not in ids:
            ids[cle] = len(ids) + 1
            points.append(shapely.Point(cle))
        return ids[cle]

    troncons["u"] = [id_noeud(g.coords[0]) for g in troncons.geometry]
    troncons["v"] = [id_noeud(g.coords[-1]) for g in troncons.geometry]
    troncons["longueur_m"] = troncons.geometry.length.round(1)
    troncons = troncons.rename(columns={"fclass": "highway", "name": "nom", "osm_id": "osmid"})
    noeuds = gpd.GeoDataFrame({"id": range(1, len(points) + 1)}, geometry=points, crs=EPSG_TRAVAIL)
    colonnes = ["u", "v"] + [c for c in ("osmid", "nom", "highway", "oneway", "maxspeed")
                             if c in troncons.columns] + ["longueur_m", "geometry"]
    return noeuds, troncons[colonnes]


def equipements_geofabrik(source: Path, zone_wgs84, classes: set, commune_utm) -> gpd.GeoDataFrame:
    morceaux = []
    for nom in ("gis_osm_pois_free_1", "gis_osm_pois_a_free_1"):
        gdf = lire_couche(source, nom, zone_wgs84)
        gdf = gdf[gdf["fclass"].isin(classes)].to_crs(EPSG_TRAVAIL)
        gdf["geometry"] = gdf.geometry.representative_point()
        gdf["osm_type"] = "point" if nom.endswith("pois_free_1") else "surface"
        morceaux.append(gdf)
    gdf = gpd.GeoDataFrame(pd.concat(morceaux, ignore_index=True), crs=EPSG_TRAVAIL)
    gdf = gdf.rename(columns={"osm_id": "osm_id", "name": "nom", "fclass": "type"})
    gdf["dans_commune"] = gdf.geometry.within(commune_utm).astype(int)
    return gdf[["osm_type", "osm_id", "nom", "type", "dans_commune", "geometry"]].drop_duplicates("osm_id")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tampon", type=float, default=3000, help="Zone tampon en mètres")
    parser.add_argument("--reseau", default="drive", choices=["drive", "drive_service", "all", "walk"],
                        help="Type de réseau osmnx (défaut : drive, routes carrossables)")
    parser.add_argument("--source", default="overpass", choices=["overpass", "geofabrik"],
                        help="overpass (en ligne, défaut) ou geofabrik (fichier local, hors ligne)")
    parser.add_argument("--geofabrik", type=Path,
                        help="Dossier décompressé ou .zip de l'export Geofabrik (avec --source geofabrik)")
    parser.add_argument("--serveur", default="defaut", choices=list(SERVEURS),
                        help="Serveur Overpass à utiliser (défaut : overpass-api.de)")
    args = parser.parse_args()
    if args.source == "geofabrik" and not args.geofabrik:
        sys.exit("Avec --source geofabrik, indiquer le dossier avec --geofabrik")
    if args.source == "overpass":
        ox.settings.overpass_url = SERVEURS[args.serveur]
        print(f"Serveur Overpass : {SERVEURS[args.serveur]}")
    else:
        print(f"Export Geofabrik : {args.geofabrik}")

    if not LIMITE.exists():
        sys.exit(f"{LIMITE} introuvable : lancer d'abord scripts/extraction/limite_communale.py")
    commune = gpd.read_file(LIMITE, layer="commune").to_crs(EPSG_TRAVAIL)
    commune_utm = commune.geometry.iloc[0]
    zone_wgs84 = gpd.GeoSeries([commune_utm.buffer(args.tampon)], crs=EPSG_TRAVAIL).to_crs(4326).iloc[0]
    SORTIE.mkdir(parents=True, exist_ok=True)

    # 1. Réseau routier
    print(f"Réseau routier OSM ({args.reseau}, commune + {args.tampon:.0f} m)...")
    if args.source == "geofabrik":
        noeuds, troncons = reseau_geofabrik(args.geofabrik, zone_wgs84, args.reseau)
    else:
        graphe = ox.graph_from_polygon(zone_wgs84, network_type=args.reseau, simplify=True)
        graphe = ox.project_graph(graphe, to_crs=EPSG_TRAVAIL)
        noeuds, troncons = ox.graph_to_gdfs(graphe)
        noeuds = aplatir(noeuds.reset_index().rename(columns={"osmid": "id"}))
        troncons = troncons.reset_index()
        garder = [c for c in ("u", "v", "key", "osmid", "name", "highway", "oneway", "maxspeed",
                              "length", "geometry") if c in troncons.columns]
        troncons = aplatir(troncons[garder].rename(columns={"name": "nom", "length": "longueur_m"}))
    reseau = SORTIE / "reseau_routier.gpkg"
    noeuds.to_file(reseau, layer="noeuds", driver="GPKG")
    troncons.to_file(reseau, layer="troncons", driver="GPKG")
    km = troncons["longueur_m"].sum() / 1000
    print(f"        {len(noeuds)} noeuds, {len(troncons)} tronçons, {km:.0f} km -> {reseau.relative_to(RACINE)}")

    # 2. Équipements
    print("Postes de santé et écoles...")
    if args.source == "geofabrik":
        sante = equipements_geofabrik(args.geofabrik, zone_wgs84, FCLASS_SANTE, commune_utm)
        ecoles = equipements_geofabrik(args.geofabrik, zone_wgs84, FCLASS_ECOLES, commune_utm)
    else:
        sante = points_equipements(zone_wgs84, TAGS_SANTE, commune_utm)
        ecoles = points_equipements(zone_wgs84, TAGS_ECOLES, commune_utm)
    equip = SORTIE / "equipements.gpkg"
    sante.to_file(equip, layer="sante", driver="GPKG")
    ecoles.to_file(equip, layer="ecoles", driver="GPKG")
    print(f"        santé : {len(sante)} dont {int(sante['dans_commune'].sum())} dans la commune")
    print(f"        écoles : {len(ecoles)} dont {int(ecoles['dans_commune'].sum())} dans la commune")
    print(f"        -> {equip.relative_to(RACINE)}")
    if len(sante):
        print("        Liste des structures de santé :")
        for _, s in sante.sort_values("dans_commune", ascending=False).iterrows():
            lieu = "commune" if s["dans_commune"] else "tampon"
            nom = s["nom"] if pd.notna(s["nom"]) else "(sans nom)"
            print(f"          - {nom} [{s['type']}, {lieu}]")

    journal = {
        "date_extraction": f"{date.today():%Y-%m-%d}",
        "source": ("OpenStreetMap, export Geofabrik " + args.geofabrik.name) if args.source == "geofabrik"
                  else f"OpenStreetMap, Overpass ({SERVEURS[args.serveur]})",
        "licence": "ODbL 1.0", "tampon_m": args.tampon, "type_reseau": args.reseau,
        "reseau": {"noeuds": len(noeuds), "troncons": len(troncons), "longueur_km": round(km, 1)},
        "sante": {"total": len(sante), "dans_commune": int(sante["dans_commune"].sum()) if len(sante) else 0},
        "ecoles": {"total": len(ecoles), "dans_commune": int(ecoles["dans_commune"].sum()) if len(ecoles) else 0},
    }
    (SORTIE / "journal_osm.json").write_text(json.dumps(journal, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    print(f"Journal : {(SORTIE / 'journal_osm.json').relative_to(RACINE)}")


if __name__ == "__main__":
    main()