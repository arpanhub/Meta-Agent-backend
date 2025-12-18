from fastapi import APIRouter
from core.database import db

router = APIRouter(tags=["Tools"])

@router.get("/tools")
async def list_tools():
    """
    List all available tools in the system.
    Returns tools suitable for agent consumption.
    """
    query = """
    SELECT 
        tool_name, 
        category
    FROM 
        v_user_available_tools 
    WHERE 
        user_id = 1 -- Hardcoded for test user for MVP
    """
    # Alternatively, just list all tools if no auth
    query_all = "SELECT name, description, category FROM tools"
    
    # For now, let's just list ALL tools since we don't have request context easily here
    # and the user wants a simple list.
    rows = await db.fetch_all(query_all)
    return {"tools": [dict(row) for row in rows]}
