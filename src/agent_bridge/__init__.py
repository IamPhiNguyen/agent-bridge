"""AgentBridge - Cross-machine AI agent communication system"""

__version__ = "0.1.0"

from .models.agent import Agent, AgentStatus
from .models.message import Message, MessageType, Task, TaskResult
from .core.client import AgentBridgeClient

__all__ = [
    "Agent",
    "AgentStatus",
    "Message",
    "MessageType",
    "Task",
    "TaskResult",
    "AgentBridgeClient",
]