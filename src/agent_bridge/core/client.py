"""AgentBridge client for agent communication"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any, Callable
import httpx
import websockets
from websockets.client import WebSocketClientProtocol

from ..models.agent import Agent, AgentRegistration, AgentHeartbeat, AgentStatus
from ..models.message import Message, MessageType, Task, TaskResult, TextMessage


logger = logging.getLogger(__name__)


class AgentBridgeClient:
    """Client for AgentBridge communication"""

    def __init__(
        self,
        bridge_url: str = "http://localhost:8787",
        auth_token: Optional[str] = None,
        agent_name: Optional[str] = None,
        agent_port: int = 0,
        capabilities: List[str] = None,
        metadata: Dict[str, Any] = None,
    ):
        self.bridge_url = bridge_url.rstrip("/")
        self.ws_url = self.bridge_url.replace("http://", "ws://").replace("https://", "wss://")
        self.auth_token = auth_token
        self.agent_name = agent_name or "agent"
        self.agent_port = agent_port
        self.capabilities = capabilities or []
        self.metadata = metadata or {}

        self.agent_id: Optional[str] = None
        self.websocket: Optional[WebSocketClientProtocol] = None
        self._running = False
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._message_handlers: Dict[str, List[Callable]] = {}
        self._task_handler: Optional[Callable] = None

        # HTTP client
        headers = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        self.http_client = httpx.AsyncClient(base_url=self.bridge_url, headers=headers)

    async def __aenter__(self):
        """Async context manager entry"""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.disconnect()

    async def connect(self) -> Agent:
        """Register agent and establish WebSocket connection"""
        # Register agent
        agent = await self.register()
        self.agent_id = agent.id

        # Connect WebSocket
        self._running = True
        asyncio.create_task(self._connect_websocket())

        # Start heartbeat
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

        return agent

    async def disconnect(self):
        """Disconnect from AgentBridge"""
        self._running = False

        # Cancel heartbeat
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass

        # Close WebSocket
        if self.websocket:
            await self.websocket.close()

        # Unregister agent
        if self.agent_id:
            try:
                await self.unregister()
            except Exception as e:
                logger.error(f"Error unregistering agent: {e}")

        # Close HTTP client
        await self.http_client.aclose()

    async def register(self) -> Agent:
        """Register this agent with AgentBridge"""
        registration = AgentRegistration(
            name=self.agent_name,
            host="localhost",  # TODO: Detect actual host
            port=self.agent_port,
            capabilities=self.capabilities,
            metadata=self.metadata,
        )

        response = await self.http_client.post("/agents/register", json=registration.model_dump(mode="json"))
        response.raise_for_status()
        return Agent(**response.json())

    async def unregister(self):
        """Unregister this agent"""
        if not self.agent_id:
            return

        response = await self.http_client.delete(f"/agents/{self.agent_id}")
        response.raise_for_status()

    async def list_agents(self, status: Optional[AgentStatus] = None) -> List[Agent]:
        """List all registered agents"""
        params = {}
        if status:
            params["status"] = status.value

        response = await self.http_client.get("/agents", params=params)
        response.raise_for_status()
        return [Agent(**agent_data) for agent_data in response.json()]

    async def get_agent(self, agent_id: str) -> Agent:
        """Get a specific agent by ID"""
        response = await self.http_client.get(f"/agents/{agent_id}")
        response.raise_for_status()
        return Agent(**response.json())

    async def send_message(
        self,
        recipient_id: str,
        content: Dict[str, Any],
        message_type: MessageType = MessageType.TEXT,
        correlation_id: Optional[str] = None,
    ) -> Message:
        """Send a message to another agent"""
        message = Message(
            type=message_type,
            sender_id=self.agent_id,
            recipient_id=recipient_id,
            content=content,
            correlation_id=correlation_id,
        )

        response = await self.http_client.post("/messages", json=message.model_dump(mode="json"))
        response.raise_for_status()
        return Message(**response.json())

    async def send_text(self, recipient_id: str, text: str) -> Message:
        """Send a text message to another agent"""
        content = TextMessage(text=text).model_dump()
        return await self.send_message(recipient_id, content, MessageType.TEXT)

    async def broadcast_message(
        self,
        content: Dict[str, Any],
        message_type: MessageType = MessageType.TEXT,
    ) -> Message:
        """Broadcast a message to all agents"""
        message = Message(
            type=message_type,
            sender_id=self.agent_id,
            recipient_id=None,  # Broadcast
            content=content,
        )

        response = await self.http_client.post("/messages", json=message.model_dump(mode="json"))
        response.raise_for_status()
        return Message(**response.json())

    async def delegate_task(
        self,
        recipient_id: str,
        task: Task,
    ) -> Message:
        """Delegate a task to another agent"""
        return await self.send_message(
            recipient_id,
            task.model_dump(),
            MessageType.TASK,
            correlation_id=task.id,
        )

    async def submit_task_result(self, task_result: TaskResult) -> None:
        """Submit a task execution result"""
        response = await self.http_client.post(
            f"/tasks/{task_result.task_id}/result",
            json=task_result.model_dump(mode="json")
        )
        response.raise_for_status()

    async def get_messages(
        self,
        sender_id: Optional[str] = None,
        message_type: Optional[MessageType] = None,
        limit: int = 100,
    ) -> List[Message]:
        """Get messages with filtering"""
        params = {
            "recipient_id": self.agent_id,
            "limit": limit,
        }
        if sender_id:
            params["sender_id"] = sender_id
        if message_type:
            params["type"] = message_type.value

        response = await self.http_client.get("/messages", params=params)
        response.raise_for_status()
        return [Message(**msg_data) for msg_data in response.json()]

    def on_message(self, message_type: MessageType):
        """Decorator to register message handlers"""
        def decorator(func: Callable):
            if message_type.value not in self._message_handlers:
                self._message_handlers[message_type.value] = []
            self._message_handlers[message_type.value].append(func)
            return func
        return decorator

    def on_task(self, func: Callable):
        """Register task handler"""
        self._task_handler = func
        return func

    async def _connect_websocket(self):
        """Connect and maintain WebSocket connection"""
        while self._running:
            try:
                headers = {}
                if self.auth_token:
                    headers["Authorization"] = f"Bearer {self.auth_token}"

                async with websockets.connect(
                    f"{self.ws_url}/ws/{self.agent_id}",
                    additional_headers=headers,
                ) as websocket:
                    self.websocket = websocket
                    logger.info(f"Connected to AgentBridge WebSocket")

                    # Listen for messages
                    async for message in websocket:
                        try:
                            data = json.loads(message)
                            await self._handle_websocket_message(data)
                        except Exception as e:
                            logger.error(f"Error handling WebSocket message: {e}")

            except Exception as e:
                logger.error(f"WebSocket connection error: {e}")
                self.websocket = None
                if self._running:
                    await asyncio.sleep(5)  # Reconnect delay

    async def _handle_websocket_message(self, data: dict):
        """Handle incoming WebSocket messages"""
        msg_type = data.get("type")

        if msg_type == "message":
            message = Message(**data["data"])
            handlers = self._message_handlers.get(message.type.value, [])
            for handler in handlers:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(message)
                    else:
                        handler(message)
                except Exception as e:
                    logger.error(f"Error in message handler: {e}")

        elif msg_type == "task_assigned" and self._task_handler:
            task = Task(**data["data"])
            try:
                if asyncio.iscoroutinefunction(self._task_handler):
                    await self._task_handler(task)
                else:
                    self._task_handler(task)
            except Exception as e:
                logger.error(f"Error in task handler: {e}")

        elif msg_type == "heartbeat_ack":
            logger.debug("Received heartbeat acknowledgment")

    async def _heartbeat_loop(self):
        """Send periodic heartbeats"""
        while self._running:
            try:
                # Send HTTP heartbeat
                if self.agent_id:
                    heartbeat = AgentHeartbeat(
                        agent_id=self.agent_id,
                        status=AgentStatus.ONLINE,
                    )
                    response = await self.http_client.post(
                        f"/agents/{self.agent_id}/heartbeat",
                        json=heartbeat.model_dump(mode="json")
                    )
                    response.raise_for_status()

                # Send WebSocket heartbeat
                if self.websocket:
                    await self.websocket.send(json.dumps({"type": "heartbeat"}))

                await asyncio.sleep(30)  # 30 second interval

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error sending heartbeat: {e}")
                await asyncio.sleep(5)