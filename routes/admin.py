"""Admin Routes - Administrative endpoints for registry sync and management.
"""

from fastapi import APIRouter, HTTPException, Depends

try:
    from repositories import ToolRepository
    from services import ToolWarehouseClient
    from core.auth import get_current_user
except ImportError:
    from ..repositories import ToolRepository
    from ..services import ToolWarehouseClient
    from ..core.auth import get_current_user

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.post("/sync-registry")
async def sync_tool_registry(current_user: dict = Depends(get_current_user)):
    """
    Sync tools from Tool Warehouse registry to local database.
    Requires authentication (admin access in future).
    
    Fetches the latest tool registry from Tool Warehouse and updates
    the local database with tool definitions and required scopes.
    
    Args:
        current_user: Authenticated user from JWT
    
    Returns:
        Sync status and count of tools synced
    """
    print(f"[ROUTE] POST /admin/sync-registry: user={current_user['email']} starting sync")
    try:
        # Get tools from warehouse
        warehouse = ToolWarehouseClient()
        tools = await warehouse.get_tools()
        
        if not tools:
            print("[ROUTE] POST /admin/sync-registry: no tools found in warehouse")
            return {"status": "warning", "message": "No tools found in warehouse", "count": 0}
        
        # Sync to database
        await ToolRepository.sync_from_registry(tools)
        
        print(f"[ROUTE] POST /admin/sync-registry: synced {len(tools)} tools")
        return {
            "status": "success", 
            "message": f"Synced {len(tools)} tools from registry",
            "count": len(tools),
            "tools": [t.get("name", "unknown") for t in tools]
        }
    except Exception as e:
        print(f"[ROUTE] POST /admin/sync-registry: ERROR - {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_admin_stats(current_user: dict = Depends(get_current_user)):
    """
    Get administrative statistics.
    Requires authentication (admin access in future).
    
    Args:
        current_user: Authenticated user from JWT
    
    Returns:
        Database and system statistics
    """
    print(f"[ROUTE] GET /admin/stats: user={current_user['email']}")
    try:
        from core import db
        
        # Get counts from database
        user_count = await db.fetch_one("SELECT COUNT(*) as count FROM users")
        tool_count = await db.fetch_one("SELECT COUNT(*) as count FROM tools")
        scope_count = await db.fetch_one("SELECT COUNT(*) as count FROM scopes")
        env_count = await db.fetch_one("SELECT COUNT(*) as count FROM env_definitions")
        
        stats = {
            "users": user_count["count"] if user_count else 0,
            "tools": tool_count["count"] if tool_count else 0,
            "scopes": scope_count["count"] if scope_count else 0,
            "env_definitions": env_count["count"] if env_count else 0
        }
        
        print(f"[ROUTE] GET /admin/stats: {stats}")
        return {"status": "success", "stats": stats}
    except Exception as e:
        print(f"[ROUTE] GET /admin/stats: ERROR - {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
