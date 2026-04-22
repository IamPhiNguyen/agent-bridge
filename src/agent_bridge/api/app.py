"""Main FastAPI application for AgentBridge"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional
import asyncio
import json
import logging

from ..core.config import settings
from ..core.database import db_manager
from ..core.repository import AgentRepository, MessageRepository, TaskRepository
from ..models.agent import Agent, AgentRegistration, AgentHeartbeat, AgentStatus
from ..models.message import Message, MessageType, MessageFilter, Task, TaskResult
from .auth import auth_handler

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections"""

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, agent_id: str, websocket: WebSocket):
        """Accept and register a WebSocket connection"""
        await websocket.accept()
        self.active_connections[agent_id] = websocket
        logger.info(f"Agent {agent_id} connected via WebSocket")

    def disconnect(self, agent_id: str):
        """Remove a WebSocket connection"""
        if agent_id in self.active_connections:
            del self.active_connections[agent_id]
            logger.info(f"Agent {agent_id} disconnected from WebSocket")

    async def send_to_agent(self, agent_id: str, message: dict):
        """Send a message to a specific agent"""
        if agent_id in self.active_connections:
            websocket = self.active_connections[agent_id]
            try:
                # Serialize to JSON to handle datetime objects
                import json
                message_json = json.loads(json.dumps(message, default=str))
                await websocket.send_json(message_json)
                return True
            except Exception as e:
                logger.error(f"Error sending to agent {agent_id}: {e}")
                self.disconnect(agent_id)
        return False

    async def broadcast(self, message: dict, exclude: Optional[str] = None):
        """Broadcast a message to all connected agents"""
        disconnected = []
        # Serialize to JSON to handle datetime objects
        import json
        message_json = json.loads(json.dumps(message, default=str))
        for agent_id, websocket in self.active_connections.items():
            if agent_id != exclude:
                try:
                    await websocket.send_json(message_json)
                except Exception as e:
                    logger.error(f"Error broadcasting to agent {agent_id}: {e}")
                    disconnected.append(agent_id)

        # Clean up disconnected agents
        for agent_id in disconnected:
            self.disconnect(agent_id)


# Global connection manager
manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("Starting AgentBridge server...")
    await db_manager.init_db()

    # Start background task for cleaning up stale agents
    cleanup_task = asyncio.create_task(cleanup_stale_agents())

    yield

    # Shutdown
    logger.info("Shutting down AgentBridge server...")
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass
    await db_manager.close()


async def cleanup_stale_agents():
    """Background task to mark stale agents as offline"""
    while True:
        try:
            await asyncio.sleep(60)  # Check every minute
            async with db_manager.get_session() as session:
                repo = AgentRepository(session)
                count = await repo.cleanup_stale_agents(settings.agent_timeout_minutes)
                if count > 0:
                    logger.info(f"Marked {count} stale agents as offline")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Error in cleanup task: {e}")


# Create FastAPI app
app = FastAPI(
    title="AgentBridge",
    description="Cross-machine AI agent communication system",
    version="0.1.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# API Routes

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "version": "0.1.0"}


@app.post("/agents/register", response_model=Agent)
async def register_agent(
    registration: AgentRegistration,
    auth: bool = Depends(auth_handler)
) -> Agent:
    """Register a new agent"""
    import uuid

    agent = Agent(
        id=str(uuid.uuid4()),
        name=registration.name,
        host=registration.host,
        port=registration.port,
        status=AgentStatus.ONLINE,
        capabilities=registration.capabilities,
        metadata=registration.metadata,
    )

    async with db_manager.get_session() as session:
        repo = AgentRepository(session)
        await repo.create(agent)

    # Broadcast agent registration
    await manager.broadcast({
        "type": "agent_registered",
        "agent": agent.model_dump()
    })

    return agent


@app.get("/agents", response_model=List[Agent])
async def list_agents(
    status: Optional[AgentStatus] = None,
    auth: bool = Depends(auth_handler)
) -> List[Agent]:
    """List all registered agents"""
    async with db_manager.get_session() as session:
        repo = AgentRepository(session)
        agents = await repo.get_all(status)
    return agents


@app.get("/agents/{agent_id}", response_model=Agent)
async def get_agent(
    agent_id: str,
    auth: bool = Depends(auth_handler)
) -> Agent:
    """Get a specific agent by ID"""
    async with db_manager.get_session() as session:
        repo = AgentRepository(session)
        agent = await repo.get(agent_id)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )
    return agent


@app.post("/agents/{agent_id}/heartbeat")
async def agent_heartbeat(
    agent_id: str,
    heartbeat: AgentHeartbeat,
    auth: bool = Depends(auth_handler)
):
    """Update agent heartbeat"""
    async with db_manager.get_session() as session:
        repo = AgentRepository(session)
        success = await repo.update_status(agent_id, heartbeat.status)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )
    return {"status": "ok"}


@app.delete("/agents/{agent_id}")
async def unregister_agent(
    agent_id: str,
    auth: bool = Depends(auth_handler)
):
    """Unregister an agent"""
    async with db_manager.get_session() as session:
        repo = AgentRepository(session)
        success = await repo.delete(agent_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )

    # Disconnect WebSocket if active
    manager.disconnect(agent_id)

    # Broadcast agent removal
    await manager.broadcast({
        "type": "agent_unregistered",
        "agent_id": agent_id
    })

    return {"status": "ok"}


@app.post("/messages", response_model=Message)
async def send_message(
    message: Message,
    auth: bool = Depends(auth_handler)
) -> Message:
    """Send a message between agents"""
    # Store message
    async with db_manager.get_session() as session:
        repo = MessageRepository(session)
        await repo.create(message)

    # Try to deliver via WebSocket
    if message.recipient_id:
        delivered = await manager.send_to_agent(
            message.recipient_id,
            {"type": "message", "data": message.model_dump()}
        )
        if delivered:
            logger.info(f"Message {message.id} delivered via WebSocket")
    else:
        # Broadcast message
        await manager.broadcast(
            {"type": "message", "data": message.model_dump()},
            exclude=message.sender_id
        )

    return message


@app.get("/messages", response_model=List[Message])
async def get_messages(
    sender_id: Optional[str] = None,
    recipient_id: Optional[str] = None,
    type: Optional[MessageType] = None,
    correlation_id: Optional[str] = None,
    limit: int = 100,
    auth: bool = Depends(auth_handler)
) -> List[Message]:
    """Get messages with filtering"""
    filter = MessageFilter(
        sender_id=sender_id,
        recipient_id=recipient_id,
        type=type,
        correlation_id=correlation_id,
        limit=limit
    )

    async with db_manager.get_session() as session:
        repo = MessageRepository(session)
        messages = await repo.get_filtered(filter)
    return messages


@app.post("/tasks", response_model=Task)
async def create_task(
    task: Task,
    assigned_to: Optional[str] = None,
    auth: bool = Depends(auth_handler)
) -> Task:
    """Create a new task"""
    async with db_manager.get_session() as session:
        repo = TaskRepository(session)
        await repo.create(task, assigned_to)

    # Notify assigned agent via WebSocket
    if assigned_to:
        await manager.send_to_agent(
            assigned_to,
            {"type": "task_assigned", "data": task.model_dump()}
        )
    else:
        # Broadcast to all agents
        await manager.broadcast({
            "type": "task_available",
            "data": task.model_dump()
        })

    return task


@app.post("/tasks/{task_id}/result")
async def submit_task_result(
    task_id: str,
    result: TaskResult,
    auth: bool = Depends(auth_handler)
):
    """Submit task execution result"""
    async with db_manager.get_session() as session:
        repo = TaskRepository(session)
        success = await repo.update_result(result)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task {task_id} not found"
            )

    # Notify about task completion
    await manager.broadcast({
        "type": "task_completed",
        "data": result.model_dump()
    })

    return {"status": "ok"}


@app.websocket("/ws/{agent_id}")
async def websocket_endpoint(websocket: WebSocket, agent_id: str):
    """WebSocket endpoint for real-time agent communication"""
    # Simple auth check for WebSocket
    auth_header = websocket.headers.get("authorization", "")
    if settings.requires_auth:
        token = auth_header.replace("Bearer ", "") if auth_header.startswith("Bearer ") else ""
        if not (token == settings.auth_token or token == settings.shared_secret):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    await manager.connect(agent_id, websocket)

    # Update agent status to online
    async with db_manager.get_session() as session:
        repo = AgentRepository(session)
        await repo.update_status(agent_id, AgentStatus.ONLINE)

    try:
        while True:
            # Wait for messages from the agent
            data = await websocket.receive_text()
            message = json.loads(data)

            # Handle different message types
            if message.get("type") == "heartbeat":
                await websocket.send_json({"type": "heartbeat_ack"})
                async with db_manager.get_session() as session:
                    repo = AgentRepository(session)
                    await repo.update_heartbeat(agent_id)
            else:
                # Forward other messages
                logger.info(f"Received message from agent {agent_id}: {message}")

    except WebSocketDisconnect:
        logger.info(f"Agent {agent_id} disconnected")
    except Exception as e:
        logger.error(f"WebSocket error for agent {agent_id}: {e}")
    finally:
        manager.disconnect(agent_id)
        # Update agent status to offline
        async with db_manager.get_session() as session:
            repo = AgentRepository(session)
            await repo.update_status(agent_id, AgentStatus.OFFLINE)