from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List
import logging
import datetime
import math

# -------------------
# Logging
# -------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# -------------------
# FastAPI App
# -------------------
app = FastAPI(title="SWBMS Route API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",   # dev
        "https://your-frontend-domain.com"  # prod
    ],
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
    route: List[dict]
    total_distance_km: float

# -------------------
# Helpers
# -------------------
def haversine_distance(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(delta_lambda/2)**2
    c = 2*math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def nearest_neighbor_route(start, bins):
    unvisited = bins.copy()
    route = []
    current = {"latitude": start[0], "longitude": start[1]}
    total_distance = 0

    while unvisited:
        nearest = min(
            unvisited,
            key=lambda b: haversine_distance(
                current["latitude"], current["longitude"], b.latitude, b.longitude
            )
        )
        distance = haversine_distance(current["latitude"], current["longitude"], nearest.latitude, nearest.longitude)
        total_distance += distance
        route.append({
            "id": nearest.id,
            "latitude": nearest.latitude,
            "longitude": nearest.longitude,
            "fullness": nearest.fullness,
            "distance_from_prev_km": round(distance, 2),
        })
        current = nearest
        unvisited.remove(nearest)

    return route, round(total_distance, 2)

# -------------------
# Route endpoint with debug logging
# -------------------
@app.post("/generate_route", response_model=RouteResponse)
async def generate_route(request: RouteRequest):
    try:
        logging.info(f"=== New Route Request at {datetime.datetime.now()} ===")
        logging.info(f"Truck start: {request.truck_start}")
        logging.info(f"Bins received: {len(request.bins)}")
        for b in request.bins:
            logging.info(f"Bin {b.id}: lat={b.latitude}, lon={b.longitude}, fullness={b.fullness}")

        bins_to_visit = [b for b in request.bins if b.fullness >= 50]
        logging.info(f"Bins to visit (>=50%): {len(bins_to_visit)}")

        if not bins_to_visit:
            logging.warning("No bins above threshold, returning empty route")
            return {"route": [], "total_distance_km": 0}

        route, total_distance = nearest_neighbor_route(request.truck_start, bins_to_visit)
        logging.info(f"Route generated with {len(route)} stops, total distance={total_distance} km")

        return {"route": route, "total_distance_km": total_distance}

    except Exception as e:
        logging.error("Route generation failed", exc_info=True)
        return JSONResponse(status_code=500, content={"error": str(e)})
