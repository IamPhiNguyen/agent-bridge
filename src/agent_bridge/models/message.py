"""Message models for agent communication"""

from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
import uuid


class MessageType(str, Enum):
    """Message type enumeration"""
    TEXT = "text"
    TASK = "task"
    TASK_RESULT = "task_result"
    HEARTBEAT = "heartbeat"
    REGISTRATION = "registration"
    DISCOVERY = "discovery"


class Message(BaseModel):
    """Base message model for agent communication"""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique message ID")
    type: MessageType = Field(..., description="Message type")
    sender_id: str = Field(..., description="Sender agent ID")
    recipient_id: Optional[str] = Field(None, description="Recipient agent ID (None for broadcast)")
    content: Dict[str, Any] = Field(..., description="Message content")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Message timestamp")
    correlation_id: Optional[str] = Field(None, description="ID to correlate related messages")
    metadata: Dict[str, Any] = Field(default_factory=dict, alias="meta", description="Additional metadata")


class TextMessage(BaseModel):
    """Text message content schema"""
    text: str = Field(..., description="Message text")
    format: str = Field("plain", description="Text format (plain, markdown, etc.)")


class Task(BaseModel):
    """Task delegation model"""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique task ID")
    type: str = Field(..., description="Task type/name")
    description: str = Field(..., description="Task description")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Task parameters")
    priority: int = Field(1, ge=1, le=10, description="Task priority (1-10)")
    timeout: Optional[int] = Field(None, description="Task timeout in seconds")
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TaskResult(BaseModel):
    """Task execution result model"""

    task_id: str = Field(..., description="Original task ID")
    status: str = Field(..., description="Task status (success, failed, timeout)")
    result: Optional[Any] = Field(None, description="Task execution result")
    error: Optional[str] = Field(None, description="Error message if failed")
    execution_time: float = Field(..., description="Execution time in seconds")
    completed_at: datetime = Field(default_factory=datetime.utcnow)


class MessageFilter(BaseModel):
    """Filter for querying messages"""
    sender_id: Optional[str] = None
    recipient_id: Optional[str] = None
    type: Optional[MessageType] = None
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    correlation_id: Optional[str] = None
    limit: int = Field(100, ge=1, le=1000)