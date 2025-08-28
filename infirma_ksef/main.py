"""
Main FastAPI application entry point.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from infirma_ksef.api.auth import router as auth_router
from infirma_ksef.api.invoices import router as invoices_router
from infirma_ksef.api.tax_calculations import router as tax_router
from infirma_ksef.api.interactive_sessions import router as interactive_sessions_router
from infirma_ksef.api.sync import router as sync_router
from infirma_ksef.api.offline_invoices import router as offline_invoices_router
from infirma_ksef.config import get_settings
from infirma_ksef.core.database import close_db, init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager."""
    # Startup
    await init_db()
    yield
    # Shutdown
    await close_db()


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="KSeF-integrated accounting application for Polish entrepreneurs",
    lifespan=lifespan,
    debug=settings.debug,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Infirma KSeF API",
        "version": settings.app_version,
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


# Include API routers
app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(invoices_router, prefix="/api/invoices", tags=["Invoices"])
app.include_router(tax_router, prefix="/api/tax", tags=["Tax Calculations"])
app.include_router(interactive_sessions_router)
app.include_router(sync_router)
app.include_router(offline_invoices_router)


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "infirma_ksef.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )
