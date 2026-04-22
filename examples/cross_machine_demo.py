"""Cross-machine communication demo

This example shows how two agents on different machines can communicate.
Run this script with different agent names on different machines.

Usage:
    python cross_machine_demo.py --name agent1 --server http://your-server:8787
    python cross_machine_demo.py --name agent2 --server http://your-server:8787
"""

import asyncio
import logging
import click
import random
from datetime import datetime

from agent_bridge import AgentBridgeClient, MessageType, Task


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DemoAgent:
    """Demo agent that can process various tasks"""

    def __init__(self, client: AgentBridgeClient):
        self.client = client
        self.task_count = 0

    async def setup_handlers(self):
        """Setup message and task handlers"""
        @self.client.on_message(MessageType.TEXT)
        async def handle_text(message):
            logger.info(f"📩 Received: {message.content['text']}")

            # Random chance to delegate a task
            if random.random() < 0.3:
                await self.delegate_random_task(message.sender_id)

        @self.client.on_task
        async def handle_task(task):
            logger.info(f"📋 Task received: {task.type}")
            self.task_count += 1

            # Simulate task processing
            await asyncio.sleep(random.uniform(1, 3))

            # Generate result based on task type
            result = await self.process_task(task)

            # Submit result
            from agent_bridge.models.message import TaskResult
            task_result = TaskResult(
                task_id=task.id,
                status="success",
                result=result,
                execution_time=random.uniform(0.5, 2.0),
            )
            await self.client.submit_task_result(task_result)
            logger.info(f"✅ Task {task.type} completed")

    async def process_task(self, task: Task) -> dict:
        """Process different task types"""
        if task.type == "calculate":
            # Simulate calculation
            numbers = task.parameters.get("numbers", [])
            operation = task.parameters.get("operation", "sum")
            if operation == "sum":
                result = sum(numbers)
            elif operation == "product":
                result = 1
                for n in numbers:
                    result *= n
            else:
                result = 0
            return {"result": result, "operation": operation}

        elif task.type == "analyze":
            # Simulate text analysis
            text = task.parameters.get("text", "")
            return {
                "word_count": len(text.split()),
                "char_count": len(text),
                "timestamp": datetime.utcnow().isoformat()
            }

        elif task.type == "generate":
            # Simulate content generation
            prompt = task.parameters.get("prompt", "")
            return {
                "generated": f"Generated content for: {prompt}",
                "tokens": random.randint(50, 200)
            }

        else:
            return {"status": "unknown task type"}

    async def delegate_random_task(self, recipient_id: str):
        """Delegate a random task to another agent"""
        task_types = [
            ("calculate", {
                "numbers": [random.randint(1, 100) for _ in range(3)],
                "operation": random.choice(["sum", "product"])
            }),
            ("analyze", {
                "text": f"This is a sample text with {random.randint(10, 50)} words to analyze."
            }),
            ("generate", {
                "prompt": f"Generate a story about {random.choice(['robots', 'aliens', 'time travel'])}"
            })
        ]

        task_type, params = random.choice(task_types)
        task = Task(
            type=task_type,
            description=f"Auto-delegated {task_type} task",
            parameters=params,
            priority=random.randint(1, 5)
        )

        await self.client.delegate_task(recipient_id, task)
        logger.info(f"🚀 Delegated {task_type} task to {recipient_id[:8]}")

    async def run_demo_loop(self):
        """Run periodic demo activities"""
        while True:
            # List other online agents
            agents = await self.client.list_agents()
            online_agents = [a for a in agents if a.id != self.client.agent_id and a.is_available()]

            if online_agents:
                # Send a message to a random agent
                target = random.choice(online_agents)
                messages = [
                    f"Hello from {self.client.agent_name}! I've processed {self.task_count} tasks.",
                    f"Current time: {datetime.now().strftime('%H:%M:%S')}",
                    f"Random number: {random.randint(1, 1000)}",
                    f"Status check from {self.client.agent_name}"
                ]
                message = random.choice(messages)
                await self.client.send_text(target.id, message)
                logger.info(f"📤 Sent message to {target.name}")

            # Wait before next activity
            await asyncio.sleep(random.uniform(10, 20))


@click.command()
@click.option("--name", required=True, help="Agent name")
@click.option("--server", default="http://localhost:8787", help="AgentBridge server URL")
@click.option("--token", help="Authentication token")
@click.option("--capabilities", "-c", multiple=True, default=["demo", "task_processing"])
async def main(name: str, server: str, token: str, capabilities: tuple):
    """Run cross-machine demo agent"""
    logger.info(f"Starting demo agent: {name}")

    # Create client
    client = AgentBridgeClient(
        bridge_url=server,
        auth_token=token,
        agent_name=name,
        capabilities=list(capabilities),
        metadata={
            "version": "1.0",
            "type": "demo_agent",
            "started_at": datetime.utcnow().isoformat()
        }
    )

    # Create demo agent
    demo = DemoAgent(client)
    await demo.setup_handlers()

    # Connect
    await client.connect()
    logger.info(f"✅ Connected to AgentBridge at {server}")
    logger.info(f"🆔 Agent ID: {client.agent_id}")

    # Start demo loop
    demo_task = asyncio.create_task(demo.run_demo_loop())

    try:
        logger.info("🚀 Agent running. Press Ctrl+C to stop...")
        await asyncio.Event().wait()  # Wait forever
    except KeyboardInterrupt:
        logger.info("⏹️  Shutting down...")
        demo_task.cancel()
        try:
            await demo_task
        except asyncio.CancelledError:
            pass
    finally:
        await client.disconnect()
        logger.info("👋 Disconnected")


if __name__ == "__main__":
    asyncio.run(main())