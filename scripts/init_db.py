import asyncio
import os
import sys

# Add parent directory to path to import core modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import db
from core.config import settings

async def init_db():
    print(f"Connecting to {settings.DATABASE_URL}...")
    await db.connect()
    
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # Note: SQL files are in the parent 'Deployment Arc' folder, which is two levels up from 'scripts'
    # Actually, looking at user context, they are in 'd:\Propel\ADK\Deployment Arc'
    # and this script is in 'd:\Propel\ADK\Deployment Arc\meta_agent_backend\scripts'
    
    # Path to SQL files (relative to meta_agent_backend root)
    sql_dir = os.path.dirname(base_dir) 
    
    files_to_run = [
        #"meta-agent_tool_env.sql", # USER CONFIRMED ALREADY RUN
        "agents_schema.sql",       # Agents table
        #"seed_data.sql"            # Optional: Seeds (uncomment if needed)
    ]
    
    try:
        async with db.pool.acquire() as conn:
            for filename in files_to_run:
                file_path = os.path.join(sql_dir, filename)
                if not os.path.exists(file_path):
                    print(f"WARNING: File not found: {file_path}")
                    continue
                    
                print(f"Executing {filename}...")
                with open(file_path, "r") as f:
                    sql = f.read()
                    await conn.execute(sql)
                print(f"Successfully executed {filename}")
                
    except Exception as e:
        print(f"ERROR: {e}")
    finally:
        await db.disconnect()

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(init_db())
