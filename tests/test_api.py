"""Test API endpoints"""

import pytest
import json
from agent_bridge.models.agent import AgentStatus
from agent_bridge.models.message import MessageType


@pytest.mark.asyncio
class TestAPI:
    """Test API endpoints"""

    async def test_health_check(self, client):
        """Test health check endpoint"""
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data

    async def test_register_agent(self, client):
        """Test agent registration"""
        agent_data = {
            "name": "test-agent",
            "host": "localhost",
            "port": 8080,
            "capabilities": ["task1", "task2"],
        }

        response = await client.post("/agents/register", json=agent_data)
        assert response.status_code == 200

        agent = response.json()
        assert agent["name"] == "test-agent"
        assert agent["host"] == "localhost"
        assert agent["port"] == 8080
        assert agent["status"] == "online"
        assert "id" in agent

    async def test_list_agents(self, client):
        """Test listing agents"""
        # Register some agents first
        for i in range(3):
            await client.post(
                "/agents/register",
                json={
                    "name": f"agent-{i}",
                    "host": "localhost",
                    "port": 8080 + i,
                }
            )

        # List all agents
        response = await client.get("/agents")
        assert response.status_code == 200

        agents = response.json()
        assert len(agents) == 3
        assert all(a["name"].startswith("agent-") for a in agents)

    async def test_get_agent(self, client):
        """Test getting a specific agent"""
        # Register an agent
        reg_response = await client.post(
            "/agents/register",
            json={
                "name": "specific-agent",
                "host": "localhost",
                "port": 9999,
            }
        )
        agent_id = reg_response.json()["id"]

        # Get the agent
        response = await client.get(f"/agents/{agent_id}")
        assert response.status_code == 200

        agent = response.json()
        assert agent["id"] == agent_id
        assert agent["name"] == "specific-agent"

    async def test_get_nonexistent_agent(self, client):
        """Test getting a non-existent agent"""
        response = await client.get("/agents/nonexistent-id")
        assert response.status_code == 404

    async def test_agent_heartbeat(self, client):
        """Test agent heartbeat"""
        # Register an agent
        reg_response = await client.post(
            "/agents/register",
            json={
                "name": "heartbeat-agent",
                "host": "localhost",
                "port": 7777,
            }
        )
        agent_id = reg_response.json()["id"]

        # Send heartbeat
        heartbeat_data = {
            "agent_id": agent_id,
            "status": "busy",
        }
        response = await client.post(f"/agents/{agent_id}/heartbeat", json=heartbeat_data)
        assert response.status_code == 200

        # Verify status update
        agent_response = await client.get(f"/agents/{agent_id}")
        assert agent_response.json()["status"] == "busy"

    async def test_send_message(self, client):
        """Test sending a message"""
        # Register two agents
        sender_resp = await client.post(
            "/agents/register",
            json={"name": "sender", "host": "localhost", "port": 5001}
        )
        sender_id = sender_resp.json()["id"]

        recipient_resp = await client.post(
            "/agents/register",
            json={"name": "recipient", "host": "localhost", "port": 5002}
        )
        recipient_id = recipient_resp.json()["id"]

        # Send message
        message_data = {
            "type": "text",
            "sender_id": sender_id,
            "recipient_id": recipient_id,
            "content": {"text": "Hello from test"},
        }

        response = await client.post("/messages", json=message_data)
        assert response.status_code == 200

        message = response.json()
        assert message["type"] == "text"
        assert message["sender_id"] == sender_id
        assert message["recipient_id"] == recipient_id
        assert message["content"]["text"] == "Hello from test"

    async def test_get_messages(self, client):
        """Test getting messages with filtering"""
        # Register agents
        agent1_resp = await client.post(
            "/agents/register",
            json={"name": "agent1", "host": "localhost", "port": 6001}
        )
        agent1_id = agent1_resp.json()["id"]

        agent2_resp = await client.post(
            "/agents/register",
            json={"name": "agent2", "host": "localhost", "port": 6002}
        )
        agent2_id = agent2_resp.json()["id"]

        # Send multiple messages
        for i in range(5):
            await client.post("/messages", json={
                "type": "text",
                "sender_id": agent1_id,
                "recipient_id": agent2_id,
                "content": {"text": f"Message {i}"},
            })

        # Get messages for recipient
        response = await client.get(f"/messages?recipient_id={agent2_id}")
        assert response.status_code == 200

        messages = response.json()
        assert len(messages) == 5
        assert all(m["recipient_id"] == agent2_id for m in messages)

    async def test_create_task(self, client):
        """Test creating a task"""
        task_data = {
            "type": "process_data",
            "description": "Process test data",
            "parameters": {"input": "test.csv"},
            "priority": 5,
        }

        response = await client.post("/tasks", json=task_data)
        assert response.status_code == 200

        task = response.json()
        assert task["type"] == "process_data"
        assert task["description"] == "Process test data"
        assert task["priority"] == 5

    async def test_submit_task_result(self, client):
        """Test submitting task result"""
        # Create a task first
        task_resp = await client.post("/tasks", json={
            "type": "test_task",
            "description": "Test",
            "priority": 1,
        })
        task_id = task_resp.json()["id"]

        # Submit result
        result_data = {
            "task_id": task_id,
            "status": "success",
            "result": {"output": "completed"},
            "execution_time": 1.23,
        }

        response = await client.post(f"/tasks/{task_id}/result", json=result_data)
        assert response.status_code == 200