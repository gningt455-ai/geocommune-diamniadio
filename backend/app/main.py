"""API GéoCommune Diamniadio.

Point de départ du lot 4. Routes prévues (voir docs/uml/) :
  GET /parcelles?q=...           recherche de parcelle
  GET /parcelles/{id}            fiche parcellaire
  GET /itineraire?lon=..&lat=..  itinéraire vers le poste de santé le plus proche
  GET /indicateurs               indicateurs clés de la commune
"""

from fastapi import FastAPI

app = FastAPI(title="GéoCommune Diamniadio", version="0.1.0")


@app.get("/health")
def health() -> dict:
    """Vérifie que l'API répond (utilisé par la CI et Docker)."""
    return {"status": "ok"}
