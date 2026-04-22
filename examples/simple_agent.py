"""Simple agent example that can send and receive messages"""

import asyncio
import logging
from datetime import datetime

from agent_bridge import AgentBridgeClient, MessageType


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    """Run a simple agent"""
    # Create client
    client = AgentBridgeClient(
        bridge_url="http://localhost:8787",
        agent_name="simple-agent-1",
        capabilities=["text_processing", "echo"],
    )

    # Register message handlers
    @client.on_message(MessageType.TEXT)
    async def handle_text_message(message):
        logger.info(f"Received text message from {message.sender_id[:8]}: {message.content['text']}")

        # Echo the message back
        response = f"Echo: {message.content['text']}"
        await client.send_text(message.sender_id, response)

    @client.on_task
    async def handle_task(task):
        logger.info(f"Received task: {task.type} - {task.description}")

        # Simulate task execution
        start_time = datetime.utcnow()
        result = f"Completed task {task.type} at {start_time}"

        # Submit result
        from agent_bridge.models.message import TaskResult
        task_result = TaskResult(
            task_id=task.id,
            status="success",
            result={"output": result},
            execution_time=1.0,
        )
        await client.submit_task_result(task_result)

    # Connect to AgentBridge
    await client.connect()
    logger.info(f"Agent {client.agent_name} connected with ID: {client.agent_id}")

    # List other agents
    agents = await client.list_agents()
    logger.info(f"Found {len(agents)} agents:")
    for agent in agents:
        if agent.id != client.agent_id:
            logger.info(f"  - {agent.name} ({agent.id[:8]}) - {agent.status.value}")

    try:
        # Keep running
        logger.info("Agent running. Press Ctrl+C to stop...")
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())