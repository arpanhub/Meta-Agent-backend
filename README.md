# Meta Agent Backend

Runtime agent orchestration server that creates and executes agents via Google ADK.

## Architecture

```
┌─────────────────┐      ┌──────────────────────────────────────┐      ┌──────────────────┐
│   Client/UI     │ ───► │       Meta Agent Backend             │ ───► │  Tool Warehouse  │
│                 │      │       (Port 8003)                    │      │   (Port 8001)    │
│  - SSE Stream   │      │                                      │      │                  │
│  - REST API     │      │  ┌─────────────┐  ┌──────────────┐   │      │  - Tool Registry │
│                 │      │  │ Meta Agent  │  │ Tool Runner  │   │      │  - Execution     │
│                 │      │  │ (Creation)  │  │ (Execution)  │   │      │                  │
│                 │      │  └─────────────┘  └──────────────┘   │      │                  │
│                 │      │         │                │           │      │                  │
│                 │      │         ▼                ▼           │      │                  │
│                 │      │  ┌─────────────────────────────────┐ │      │                  │
│                 │      │  │     PostgreSQL (shared DB)      │ │      │                  │
│                 │      │  │  - users, scopes, envs, agents  │ │      │                  │
│                 │      │  └─────────────────────────────────┘ │      │                  │
└─────────────────┘      └──────────────────────────────────────┘      └──────────────────┘
```

## Key Features

- **DB-backed agents**: Agent definitions stored in PostgreSQL, not filesystem
- **Conversational creation**: Chat with Meta Agent to create new agents
- **SSE streaming**: Real-time response streaming via Server-Sent Events
- **Local scope/env checks**: No external API calls for permission validation
- **Session memory**: In-memory sessions via ADK InMemoryRunner

## Endpoints

### Agent Chat

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/agents/meta/chat` | POST | Chat with Meta Agent to create agents |
| `/agents/chat/{agent_id}` | POST | Chat with a created agent |

### Agent Management

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/agents/create` | POST | Create agent directly (non-conversational) |
| `/agents/list` | GET | List user's agents |
| `/agents/{agent_id}` | GET | Get agent details |
| `/agents/{agent_id}` | DELETE | Delete an agent |

### Legacy Routes (from meta_layer)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/tools` | GET | List available tools |
| `/execute/{tool_name}` | POST | Execute a tool |
| `/scopes/check` | POST | Check user scopes |
| `/env/save` | POST | Save user credential |

## Quick Start

```bash
# 1. Start Tool Warehouse (port 8001)
cd tool_library/tools_library
python main.py

# 2. Start Meta Agent Backend (port 8003)
cd meta_agent_backend
python main.py

# 3. Chat with Meta Agent
curl -X POST http://localhost:8003/agents/meta/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt_token>" \
  -d '{"message": "I want to create an agent that sends Slack messages"}'
```

## Chat Flow Example

**Request:**
```json
POST /agents/meta/chat
{
  "message": "Create an agent that sends Slack messages",
  "session_id": "my-session"
}
```

**Response (SSE Stream):**
```
data: {"type": "event", "author": "meta_agent", "text": "I'll help you create a Slack messaging agent..."}

data: {"type": "tool_call", "name": "list_available_tools"}

data: {"type": "tool_result", "name": "list_available_tools", "output": "..."}

data: {"type": "event", "author": "meta_agent", "text": "I found send_slack_message. Let me check requirements..."}

data: {"type": "tool_call", "name": "check_tool_requirements"}

data: {"type": "event", "author": "meta_agent", "text": "Should I create this agent?"}

data: {"type": "done"}
```

## Key Files

| File | Purpose |
|------|---------|
| `api/agents.py` | SSE streaming endpoints |
| `adk/meta_agent.py` | Meta Agent for agent creation |
| `adk/agent_factory.py` | Creates ADK agents from DB |
| `services/tool_runner.py` | Executes tools with scope/env checks |
| `repositories/agent_repository.py` | Agent CRUD operations |

## Environment Variables

```bash
# Required
DATABASE_URL=postgresql://user:pass@localhost:5432/meta-envs
TOOL_WAREHOUSE_URL=http://localhost:8001

# Optional
META_AGENT_BACKEND_PORT=8003
JWT_SECRET_KEY=your-secret-key
AGENT_MODEL=openai/gpt-4o
```

## Database Schema

Requires the `agents` table. Run:
```sql
-- See agents_schema.sql at project root
```
