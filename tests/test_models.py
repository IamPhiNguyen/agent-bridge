"""Test models"""

import pytest
from datetime import datetime
from pydantic import ValidationError

from agent_bridge.models.agent import Agent, AgentStatus, AgentRegistration
from agent_bridge.models.message import Message, MessageType, Task, TaskResult


class TestAgentModels:
    """Test agent models"""

    def test_agent_creation(self):
        """Test creating an agent"""
        agent = Agent(
            id="test-123",
            name="test-agent",
            host="localhost",
            port=8080,
            status=AgentStatus.ONLINE,
            capabilities=["task1", "task2"],
        )

        assert agent.id == "test-123"
        assert agent.name == "test-agent"
        assert agent.address == "localhost:8080"
        assert agent.is_available()

    def test_agent_availability(self):
        """Test agent availability check"""
        online_agent = Agent(
            id="1", name="online", host="localhost", port=8080, status=AgentStatus.ONLINE
        )
        assert online_agent.is_available()

        offline_agent = Agent(
            id="2", name="offline", host="localhost", port=8080, status=AgentStatus.OFFLINE
        )
        assert not offline_agent.is_available()

        busy_agent = Agent(
            id="3", name="busy", host="localhost", port=8080, status=AgentStatus.BUSY
        )
        assert not busy_agent.is_available()

        idle_agent = Agent(
            id="4", name="idle", host="localhost", port=8080, status=AgentStatus.IDLE
        )
        assert idle_agent.is_available()

    def test_agent_registration(self):
        """Test agent registration schema"""
        reg = AgentRegistration(
            name="new-agent",
            host="192.168.1.100",
            port=9000,
            capabilities=["cap1"],
        )

        assert reg.name == "new-agent"
        assert reg.host == "192.168.1.100"
        assert reg.port == 9000


class TestMessageModels:
    """Test message models"""

    def test_message_creation(self):
        """Test creating a message"""
        msg = Message(
            type=MessageType.TEXT,
            sender_id="agent1",
            recipient_id="agent2",
            content={"text": "Hello"},
        )

        assert msg.id is not None
        assert msg.type == MessageType.TEXT
        assert msg.sender_id == "agent1"
        assert msg.recipient_id == "agent2"
        assert msg.content["text"] == "Hello"

    def test_broadcast_message(self):
        """Test broadcast message (no recipient)"""
        msg = Message(
            type=MessageType.TEXT,
            sender_id="agent1",
            content={"text": "Broadcast"},
        )

        assert msg.recipient_id is None

    def test_task_creation(self):
        """Test creating a task"""
        task = Task(
            type="process_data",
            description="Process the uploaded data",
            parameters={"file": "data.csv"},
            priority=8,
        )

        assert task.id is not None
        assert task.type == "process_data"
        assert task.priority == 8
        assert task.parameters["file"] == "data.csv"

    def test_task_priority_validation(self):
        """Test task priority validation"""
        # Valid priorities
        for priority in range(1, 11):
            task = Task(type="test", description="test", priority=priority)
            assert task.priority == priority

        # Invalid priorities
        with pytest.raises(ValidationError):
            Task(type="test", description="test", priority=0)

        with pytest.raises(ValidationError):
            Task(type="test", description="test", priority=11)

    def test_task_result(self):
        """Test task result"""
        result = TaskResult(
            task_id="task-123",
            status="success",
            result={"output": "processed"},
            execution_time=1.5,
        )

        assert result.task_id == "task-123"
        assert result.status == "success"
        assert result.result["output"] == "processed"
        assert result.execution_time == 1.5
        assert isinstance(result.completed_at, datetime)