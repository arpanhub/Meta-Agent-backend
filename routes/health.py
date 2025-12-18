"""
Health Routes - Root and health check endpoints.
"""

from fastapi import APIRouter

try:
    from core.config import settings
    from core.database import db
    from services.tool_warehouse import warehouse_client
except ImportError:
    from ..core.config import settings
    from ..core.database import db
    from ..services.tool_warehouse import warehouse_client

router = APIRouter(tags=["Health"])


@router.get("/")
async def root():
    """
    Root endpoint with service information.
    
    Returns:
        Service status, metadata, and available endpoints
    """
    print("[ROUTE] GET /: Root endpoint accessed")
    return {
        "service": settings.SERVICE_NAME,
        "version": settings.VERSION,
        "status": "active",
        "endpoints": settings.get_endpoints(),
        "connected_to": settings.TOOL_WAREHOUSE_URL
    }


@router.get("/health")
async def health_check():
    """
    Health check endpoint.
    Verifies connection to Tool Warehouse and database.
    
    Returns:
        Health status of all components
    """
    print("[ROUTE] GET /health: Health check")
    
    # Check Tool Warehouse
    warehouse_healthy = await warehouse_client.health_check()
    
    # Check database
    db_healthy = db.is_connected()
    
    status = "healthy" if (warehouse_healthy and db_healthy) else "degraded"
    
    return {
        "status": status,
        "service": settings.SERVICE_NAME,
        "version": settings.VERSION,
        "tool_warehouse": {
            "url": settings.TOOL_WAREHOUSE_URL,
            "status": "connected" if warehouse_healthy else "unreachable"
        },
        "database": {
            "status": "connected" if db_healthy else "disconnected"
        }
    }
