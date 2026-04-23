from pathlib import Path

import pandas as pd
from fastapi import APIRouter

from app.schemas import MapResource, MapStateResponse

router = APIRouter(prefix='/map', tags=['map'])


@router.get('/state', response_model=MapStateResponse)
def get_map_state() -> MapStateResponse:
    """Provide current ambulance stations and hospitals for Mapmost layers."""
    root = Path(__file__).resolve().parents[3]
    hos = pd.read_csv(root / 'data' / 'static' / 'hospitals.csv')
    sta = pd.read_csv(root / 'data' / 'static' / 'ambulance_stations.csv')

    ambulances: list[MapResource] = []
    aid = 1
    for _, row in sta.iterrows():
        count = int(row['ambulances'])
        for _ in range(count):
            ambulances.append(
                MapResource(
                    id=f'A{aid}',
                    name=f"急救车-{aid}",
                    lng=float(row['lng']),
                    lat=float(row['lat']),
                    status='idle',
                )
            )
            aid += 1

    hospitals = [
        MapResource(
            id=str(r['id']),
            name=str(r['name']),
            lng=float(r['lng']),
            lat=float(r['lat']),
            beds_total=int(r['beds_total']),
            beds_available=int(r['beds_total']),
        )
        for _, r in hos.iterrows()
    ]

    return MapStateResponse(ambulances=ambulances, hospitals=hospitals)
