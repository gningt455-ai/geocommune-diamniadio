"""Calcule les composites Sentinel-2 de saison sèche (2018 et 2025) sur Diamniadio.

Pour chaque année, le script :
  1. filtre les images Sentinel-2 de la saison sèche (janvier à mai) sur la commune ;
  2. masque les nuages et ombres ;
  3. calcule la médiane des images (composite sans nuages) ;
  4. calcule NDVI (végétation), NDWI (eau) et NDBI (bâti) ;
  5. télécharge deux GeoTIFF en UTM 28N, 10 m, découpés sur la limite communale :
       - s2_bandes_<annee>.tif  : B2, B3, B4, B8 (réflectance x 10 000, entier 16 bits)
       - s2_indices_<annee>.tif : NDVI, NDWI, NDBI (décimal 32 bits)
     (deux fichiers car Earth Engine limite chaque téléchargement direct à ~50 Mo)

Les GeoTIFF servent au lot 3 (carte du bâti 2018 -> 2025 et validation kappa).

Prérequis :
  - data/limite_communale.gpkg (script limite_communale.py)
  - authentification Earth Engine faite une fois : python -c "import ee; ee.Authenticate()"

Exemples :
    python scripts/extraction/sentinel2_indices.py
    python scripts/extraction/sentinel2_indices.py --annees 2018 2025 --nuages 20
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
SORTIE = RACINE / "data" / "s2"
PROJET_EE = "geocommune-diamniadio"
EPSG_TRAVAIL = "EPSG:32628"

# Classes SCL (Sentinel-2 L2A) à masquer : ombre, nuages moyens et forts, cirrus, neige
SCL_A_MASQUER = [3, 8, 9, 10, 11]


def zone_etude() -> ee.Geometry:
    """Lit la limite communale et la convertit en géométrie Earth Engine (WGS 84)."""
    if not LIMITE.exists():
        sys.exit(f"{LIMITE} introuvable : lancer d'abord scripts/extraction/limite_communale.py")
    commune = gpd.read_file(LIMITE, layer="commune").to_crs(4326)
    geom = commune.geometry.iloc[0].simplify(0.00005)
    return ee.Geometry(geom.__geo_interface__)


def masque_l2a(img: ee.Image) -> ee.Image:
    scl = img.select("SCL")
    garde = scl.neq(SCL_A_MASQUER[0])
    for classe in SCL_A_MASQUER[1:]:
        garde = garde.And(scl.neq(classe))
    return img.updateMask(garde)


def masque_l1c(img: ee.Image) -> ee.Image:
    qa = img.select("QA60")
    nuages, cirrus = 1 << 10, 1 << 11
    garde = qa.bitwiseAnd(nuages).eq(0).And(qa.bitwiseAnd(cirrus).eq(0))
    return img.updateMask(garde)


def collection(zone: ee.Geometry, annee: int, nuages: int):
    """Renvoie (collection masquée, niveau). Essaie d'abord L2A, sinon L1C.

    En Afrique de l'Ouest, les produits L2A (réflectance de surface) peuvent manquer
    pour début 2018 : on se rabat alors sur L1C (réflectance au sommet de l'atmosphère).
    """
    debut, fin = f"{annee}-01-01", f"{annee}-06-01"
    l2a = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
           .filterBounds(zone).filterDate(debut, fin)
           .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", nuages)))
    if l2a.size().getInfo() >= 3:
        return l2a.map(masque_l2a), "L2A (réflectance de surface)"
    l1c = (ee.ImageCollection("COPERNICUS/S2_HARMONIZED")
           .filterBounds(zone).filterDate(debut, fin)
           .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", nuages)))
    return l1c.map(masque_l1c), "L1C (réflectance au sommet de l'atmosphère)"


def composite(coll: ee.ImageCollection, zone: ee.Geometry) -> tuple[ee.Image, ee.Image]:
    """Renvoie (bandes B2 B3 B4 B8 en entier 16 bits, indices NDVI NDWI NDBI en décimal)."""
    med = coll.median().clip(zone)
    ndvi = med.normalizedDifference(["B8", "B4"]).rename("NDVI")
    ndwi = med.normalizedDifference(["B3", "B8"]).rename("NDWI")
    ndbi = med.normalizedDifference(["B11", "B8"]).rename("NDBI")
    bandes = med.select(["B2", "B3", "B4", "B8"]).toUint16()
    indices = ee.Image.cat([ndvi, ndwi, ndbi]).toFloat()
    return bandes, indices


def telecharger(image: ee.Image, zone: ee.Geometry, chemin: Path) -> None:
    url = image.getDownloadURL({
        "region": zone,
        "scale": 10,
        "crs": EPSG_TRAVAIL,
        "format": "GEO_TIFF",
    })
    reponse = requests.get(url, timeout=600)
    reponse.raise_for_status()
    chemin.write_bytes(reponse.content)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--annees", nargs="+", type=int, default=[2018, 2025])
    parser.add_argument("--nuages", type=int, default=20,
                        help="Couverture nuageuse maximale par image, en %% (défaut 20)")
    parser.add_argument("--projet", default=PROJET_EE, help="Projet Google Cloud Earth Engine")
    args = parser.parse_args()

    ee.Initialize(project=args.projet)
    zone = zone_etude()
    SORTIE.mkdir(parents=True, exist_ok=True)

    journal = {"date_extraction": f"{date.today():%Y-%m-%d}", "saison": "janvier à mai",
               "nuages_max_pct": args.nuages, "annees": {}}

    for annee in args.annees:
        coll, niveau = collection(zone, annee, args.nuages)
        nb = coll.size().getInfo()
        if nb == 0:
            print(f"{annee} : aucune image trouvée, essayer --nuages 40")
            continue
        print(f"{annee} : {nb} images Sentinel-2, niveau {niveau}")

        bandes, indices = composite(coll, zone)
        fichiers = []
        for nom, image in (("bandes", bandes), ("indices", indices)):
            chemin = SORTIE / f"s2_{nom}_{annee}.tif"
            telecharger(image, zone, chemin)
            print(f"        -> {chemin.relative_to(RACINE)} ({chemin.stat().st_size / 1e6:.1f} Mo)")
            fichiers.append(str(chemin.relative_to(RACINE)))
        journal["annees"][str(annee)] = {"nb_images": nb, "niveau": niveau, "fichiers": fichiers}

    (SORTIE / "journal_extraction.json").write_text(
        json.dumps(journal, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Journal : {(SORTIE / 'journal_extraction.json').relative_to(RACINE)}")


if __name__ == "__main__":
    main()