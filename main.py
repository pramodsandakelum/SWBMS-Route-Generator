from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
import logging
import datetime

# For routing calculations
import itertools
import math

# -------------------
# Logging
# -------------------
logging.basicConfig(level=logging.INFO)

# -------------------
# FastAPI App
# -------------------
app = FastAPI(title="SWBMS Route API")

# Allow your React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # replace "*" with your frontend URL in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------
# Models
# -------------------
class BinData(BaseModel):
    id: str
    latitude: float
    longitude: float
    fullness: float

class RouteRequest(BaseModel):
    truck_start: List[float]  # [lat, lng]
    bins: List[BinData]

class RouteResponse(BaseModel):
    route: List[dict]  # List of bins in order
    total_distance_km: float

# -------------------
# Keep-alive endpoint
# -------------------
@app.get("/keep_alive")
async def keep_alive():
    logging.info(f"Keep-alive ping at {datetime.datetime.now()}")
    return {"status": "alive", "message": "SWBMS Route API is awake!"}

# -------------------
# Helper functions
# -------------------
def haversine_distance(lat1, lon1, lat2, lon2):
    # Earth radius in km
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(delta_lambda/2)**2
    c = 2*math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def nearest_neighbor_route(start, bins):
    """
    Simple nearest-neighbor heuristic route:
    Always go to the nearest unvisited bin next.
    """
    unvisited = bins.copy()
    route = []
    current = {"latitude": start[0], "longitude": start[1]}
    total_distance = 0

    while unvisited:
        # Find nearest bin
        nearest = min(
            unvisited,
            key=lambda b: haversine_distance(current["latitude"], current["longitude"], b.latitude, b.longitude)
        )
        distance = haversine_distance(current["latitude"], current["longitude"], nearest.latitude, nearest.longitude)
        total_distance += distance
        route.append({
            "id": nearest.id,
            "latitude": nearest.latitude,
            "longitude": nearest.longitude,
            "fullness": nearest.fullness,
            "distance_from_prev_km": round(distance, 2)
        })
        current = nearest
        unvisited.remove(nearest)

    return route, round(total_distance, 2)

# -------------------
# Route endpoint
# -------------------
@app.post("/generate_route", response_model=RouteResponse)
async def generate_route(request: RouteRequest):
    logging.info(f"Route generation request received at {datetime.datetime.now()} with {len(request.bins)} bins")
    
    # Only include bins with fullness >=50% (customizable)
    bins_to_visit = [b for b in request.bins if b.fullness >= 50]
    route, total_distance = nearest_neighbor_route(request.truck_start, bins_to_visit)

    return {"route": route, "total_distance_km": total_distance}
