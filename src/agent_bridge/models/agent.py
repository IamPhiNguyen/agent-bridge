"""Agent model and related schemas"""

from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class AgentStatus(str, Enum):
    """Agent status enumeration"""
    ONLINE = "online"
    OFFLINE = "offline"
    BUSY = "busy"
    IDLE = "idle"


class Agent(BaseModel):
    """Agent model representing a registered AI agent"""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str = Field(..., description="Unique agent identifier")
    name: str = Field(..., description="Human-readable agent name")
    host: str = Field(..., description="Host address where agent is running")
    port: int = Field(..., description="Port number for agent communication")
    status: AgentStatus = Field(default=AgentStatus.OFFLINE, description="Current agent status")
    capabilities: list[str] = Field(default_factory=list, description="List of agent capabilities")
    metadata: Dict[str, Any] = Field(default_factory=dict, alias="meta", description="Additional agent metadata")
    registered_at: datetime = Field(default_factory=datetime.utcnow, description="Registration timestamp")
    last_seen: datetime = Field(default_factory=datetime.utcnow, description="Last activity timestamp")

    @property
    def address(self) -> str:
        """Get the full network address of the agent"""
        return f"{self.host}:{self.port}"

    def is_available(self) -> bool:
        """Check if agent is available for tasks"""
        return self.status in [AgentStatus.ONLINE, AgentStatus.IDLE]


class AgentRegistration(BaseModel):
    """Schema for agent registration request"""
    name: str = Field(..., description="Agent name")
    host: str = Field(..., description="Host address")
    port: int = Field(..., description="Port number")
    capabilities: list[str] = Field(default_factory=list, description="Agent capabilities")
    metadata: Dict[str, Any] = Field(default_factory=dict, alias="meta", description="Additional metadata")


class AgentHeartbeat(BaseModel):
    """Schema for agent heartbeat/health check"""
    agent_id: str = Field(..., description="Agent ID")
    status: AgentStatus = Field(..., description="Current status")
    timestamp: datetime = Field(default_factory=datetime.utcnow)