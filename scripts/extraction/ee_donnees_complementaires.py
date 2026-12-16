"""Télécharge depuis Earth Engine les données complémentaires du lot 2, découpées sur Diamniadio.

  Donnée                     Usage                                   Sortie
  Copernicus DEM GLO-30      zones basses (Q2)                       data/dem/copernicus_dem_glo30.tif
  WorldPop 100 m R2025A      population exposée et éloignée (Q2, Q3) data/pop/worldpop_<annee>.tif
  ESA WorldCover v200 (2021) validation de la carte du bâti (Q1)     data/worldcover/worldcover_2021.tif
  Google Open Buildings v3   bâtiments, comptage des exposés (Q2)    data/batiments/open_buildings_v3.gpkg

Prérequis :
  - data/limite_communale.gpkg (script limite_communale.py)
  - authentification Earth Engine faite une fois : python -c "import ee; ee.Authenticate()"

Exemples :
    python scripts/extraction/ee_donnees_complementaires.py
    python scripts/extraction/ee_donnees_complementaires.py --seuil-confiance 0.70
    python scripts/extraction/ee_donnees_complementaires.py --seulement dem pop
    python scripts/extraction/ee_donnees_complementaires.py --annee-pop 2020
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import ee
import geopandas as gpd
import requests

RACINE = Path(__file__).resolve().parents[2]
LIMITE = RACINE / "data" / "limite_communale.gpkg"
PROJET_EE = "geocommune-diamniadio"
EPSG_TRAVAIL = "EPSG:32628"
DONNEES = ["dem", "pop", "worldcover", "batiments"]


def zone_etude():
    """Renvoie (géométrie Earth Engine en WGS 84, GeoDataFrame de la commune en UTM 28N)."""
    if not LIMITE.exists():
        sys.exit(f"{LIMITE} introuvable : lancer d'abord scripts/extraction/limite_communale.py")
    commune = gpd.read_file(LIMITE, layer="commune")
    geom = commune.to_crs(4326).geometry.iloc[0].simplify(0.00005)
    return ee.Geometry(geom.__geo_interface__), commune.to_crs(32628)


def telecharger(url: str, chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    reponse = requests.get(url, timeout=900)
    reponse.raise_for_status()
    chemin.write_bytes(reponse.content)
    print(f"        -> {chemin.relative_to(RACINE)} ({chemin.stat().st_size / 1e6:.1f} Mo)")


def raster(image: ee.Image, zone: ee.Geometry, chemin: Path, scale: int) -> None:
    url = image.getDownloadURL({"region": zone, "scale": scale, "crs": EPSG_TRAVAIL,
                                "format": "GEO_TIFF"})
    telecharger(url, chemin)


def mnt(zone: ee.Geometry) -> dict:
    print("MNT Copernicus GLO-30")
    dem = (ee.ImageCollection("COPERNICUS/DEM/GLO30_2024_1").filterBounds(zone)
           .select("DEM").mosaic().clip(zone).toFloat())
    stats = dem.reduceRegion(ee.Reducer.minMax(), zone, 30, maxPixels=1e9).getInfo()
    print(f"        altitude : {stats['DEM_min']:.1f} m à {stats['DEM_max']:.1f} m")
    raster(dem, zone, RACINE / "data/dem/copernicus_dem_glo30.tif", 30)
    return {"source": "COPERNICUS/DEM/GLO30_2024_1", "resolution_m": 30,
            "altitude_min_m": round(stats["DEM_min"], 1), "altitude_max_m": round(stats["DEM_max"], 1)}


def population(zone: ee.Geometry, annee: int) -> dict:
    print(f"WorldPop 100 m (R2025A), {annee}")
    pop = (ee.ImageCollection("WorldPop/GP/100m/R2025A/v1/pop")
           .filterBounds(zone).filter(ee.Filter.eq("year", annee))
           .first().select("population"))
    proj = pop.projection().getInfo()
    total = pop.reduceRegion(ee.Reducer.sum(), zone, crs=proj["crs"],
                             crsTransform=proj["transform"], maxPixels=1e9).getInfo()["population"]
    print(f"        population estimée dans la commune : {total:,.0f} habitants".replace(",", " "))
    # Grille d'origine conservée (pas de rééchantillonnage) pour ne pas fausser les effectifs
    url = pop.clip(zone).toFloat().getDownloadURL({
        "region": zone, "crs": proj["crs"], "crs_transform": proj["transform"],
        "format": "GEO_TIFF"})
    telecharger(url, RACINE / f"data/pop/worldpop_{annee}.tif")
    return {"source": "WorldPop/GP/100m/R2025A/v1/pop", "annee": annee, "resolution_m": 100,
            "population_totale": round(total)}


def worldcover(zone: ee.Geometry) -> dict:
    print("ESA WorldCover v200 (2021)")
    wc = ee.ImageCollection("ESA/WorldCover/v200").first().select("Map").clip(zone).toUint8()
    surf_bati = (wc.eq(50).multiply(ee.Image.pixelArea())
                 .reduceRegion(ee.Reducer.sum(), zone, 10, maxPixels=1e9).getInfo()["Map"])
    print(f"        surface bâtie selon WorldCover : {surf_bati / 1e6:.2f} km²")
    raster(wc, zone, RACINE / "data/worldcover/worldcover_2021.tif", 10)
    return {"source": "ESA/WorldCover/v200", "annee": 2021, "resolution_m": 10,
            "surface_batie_km2": round(surf_bati / 1e6, 2)}


def batiments(zone: ee.Geometry, commune: gpd.GeoDataFrame, seuil: float) -> dict:
    print(f"Google Open Buildings v3 (confiance >= {seuil})")
    fc = (ee.FeatureCollection("GOOGLE/Research/open-buildings/v3/polygons")
          .filterBounds(zone).filter(ee.Filter.gte("confidence", seuil)))
    nb = fc.size().getInfo()
    print(f"        {nb} bâtiments trouvés, téléchargement...")
    url = fc.getDownloadURL(filetype="geojson",
                            selectors=[".geo", "confidence", "area_in_meters", "full_plus_code"],
                            filename="open_buildings")
    brut = RACINE / "data/batiments/open_buildings_v3_brut.geojson"
    telecharger(url, brut)

    bat = gpd.read_file(brut)
    bat = bat[bat.geometry.notna() & ~bat.geometry.is_empty]
    if bat.empty:
        sys.exit(f"Aucune géométrie dans {brut.relative_to(RACINE)} : envoyer ce message à l'équipe.")
    bat = bat.set_crs(4326, allow_override=True).to_crs(32628)
    # On garde les bâtiments dont le centre est dans la commune
    centres = bat.geometry.representative_point()
    bat = bat[centres.within(commune.geometry.iloc[0])].copy()
    sortie = RACINE / "data/batiments/open_buildings_v3.gpkg"
    bat.to_file(sortie, layer="batiment", driver="GPKG")
    brut.unlink()
    print(f"        {len(bat)} bâtiments dans la commune -> {sortie.relative_to(RACINE)}")
    return {"source": "GOOGLE/Research/open-buildings/v3/polygons", "seuil_confiance": seuil,
            "nb_batiments": len(bat), "surface_totale_m2": round(float(bat.geometry.area.sum()))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seulement", nargs="+", choices=DONNEES, default=DONNEES,
                        help="Ne télécharger que certaines données")
    parser.add_argument("--seuil-confiance", type=float, default=0.75,
                        help="Confiance minimale Open Buildings (défaut 0.75)")
    parser.add_argument("--annee-pop", type=int, default=2025,
                        help="Année WorldPop, de 2015 à 2030 (défaut 2025)")
    parser.add_argument("--projet", default=PROJET_EE)
    args = parser.parse_args()

    ee.Initialize(project=args.projet)
    zone, commune = zone_etude()

    journal = {"date_extraction": f"{date.today():%Y-%m-%d}"}
    if "dem" in args.seulement:
        journal["dem"] = mnt(zone)
    if "pop" in args.seulement:
        journal["population"] = population(zone, args.annee_pop)
    if "worldcover" in args.seulement:
        journal["worldcover"] = worldcover(zone)
    if "batiments" in args.seulement:
        journal["batiments"] = batiments(zone, commune, args.seuil_confiance)

    chemin = RACINE / "data" / "journal_donnees_complementaires.json"
    chemin.write_text(json.dumps(journal, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Journal : {chemin.relative_to(RACINE)}")


if __name__ == "__main__":
    main()