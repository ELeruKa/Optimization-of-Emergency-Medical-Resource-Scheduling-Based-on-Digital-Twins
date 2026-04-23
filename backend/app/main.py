from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_analysis import router as analysis_router
from app.api.routes_compare import router as compare_router
from app.api.routes_health import router as health_router
from app.api.routes_loop import router as loop_router
from app.api.routes_map import router as map_router
from app.api.routes_optimize_alias import router as optimize_alias_router
from app.api.routes_optimization import router as optimization_router
from app.api.routes_prediction import router as prediction_router
from app.api.routes_simulation import router as simulation_router
from app.config import settings
from app.database import init_db


def create_app() -> FastAPI:
    """Create FastAPI app for EMS digital twin backend."""
    app = FastAPI(
        title='Digital Twin EMS Optimization Backend',
        description='Prediction-Optimization-Simulation closed-loop prototype for graduation thesis.',
        version='0.3.0',
    )
    origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    app.include_router(health_router)
    app.include_router(prediction_router)
    app.include_router(optimization_router)
    app.include_router(optimize_alias_router)
    app.include_router(simulation_router)
    app.include_router(loop_router)
    app.include_router(map_router)
    app.include_router(analysis_router)
    app.include_router(compare_router)

    @app.on_event('startup')
    def on_startup() -> None:
        init_db()

    return app


app = create_app()
