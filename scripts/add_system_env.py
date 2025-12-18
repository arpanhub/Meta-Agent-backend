import asyncio
import os
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from repositories.env_repository import EnvRepository
from core.database import db

async def add_system_env():
    if len(sys.argv) < 3:
        print("Usage: python add_system_env.py <KEY> <VALUE> [PROVIDER]")
        print("Example: python add_system_env.py OPENAI_API_KEY sk-12345 openai")
        return

    key = sys.argv[1]
    value = sys.argv[2]
    provider = sys.argv[3] if len(sys.argv) > 3 else None

    print(f"Adding System Env: {key}")
    
    await db.connect()
    try:
        await EnvRepository.save_system_env(key, value, provider)
        print("Successfully saved and encrypted system environment variable.")
    except Exception as e:
        print(f"ERROR: {e}")
    finally:
        await db.disconnect()

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(add_system_env())
