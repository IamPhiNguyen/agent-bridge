#!/usr/bin/env python3
"""Quick demo script to show AgentBridge in action"""

import asyncio
import subprocess
import time
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from agent_bridge import AgentBridgeClient, MessageType, Task
from agent_bridge.models.message import TaskResult


async def demo_agent(name: str, color: str):
    """Run a demo agent"""
    client = AgentBridgeClient(
        bridge_url="http://localhost:8787",
        agent_name=name,
        capabilities=["demo", "echo"],
    )

    @client.on_message(MessageType.TEXT)
    async def handle_text(message):
        print(f"\033[{color}m[{name}] Received: {message.content['text']}\033[0m")

    @client.on_task
    async def handle_task(task):
        print(f"\033[{color}m[{name}] Processing task: {task.type}\033[0m")
        await asyncio.sleep(1)
        result = TaskResult(
            task_id=task.id,
            status="success",
            result={"processed_by": name},
            execution_time=1.0
        )
        await client.submit_task_result(result)
        print(f"\033[{color}m[{name}] Task completed\033[0m")

    await client.connect()
    print(f"\033[{color}m[{name}] Connected with ID: {client.agent_id[:8]}\033[0m")
    return client


async def run_demo():
    """Run the demo"""
    print("\033[1mAgentBridge Demo\033[0m")
    print("=" * 50)

    # Create three demo agents with different colors
    agents = await asyncio.gather(
        demo_agent("Alice", "31"),  # Red
        demo_agent("Bob", "32"),    # Green
        demo_agent("Charlie", "34")  # Blue
    )

    alice, bob, charlie = agents
    await asyncio.sleep(1)

    print("\n\033[1mPhase 1: Message Exchange\033[0m")
    print("-" * 30)

    # Alice sends message to Bob
    print("\033[31m[Alice] Sending message to Bob...\033[0m")
    await alice.send_text(bob.agent_id, "Hello Bob! How are you?")
    await asyncio.sleep(0.5)

    # Bob broadcasts to everyone
    print("\033[32m[Bob] Broadcasting message...\033[0m")
    await bob.broadcast_message({"text": "Hello everyone! Bob here."})
    await asyncio.sleep(0.5)

    print("\n\033[1mPhase 2: Task Delegation\033[0m")
    print("-" * 30)

    # Charlie delegates a task to Alice
    print("\033[34m[Charlie] Delegating task to Alice...\033[0m")
    task = Task(
        type="calculate",
        description="Calculate sum of numbers",
        parameters={"numbers": [10, 20, 30]},
        priority=5
    )
    await charlie.delegate_task(alice.agent_id, task)
    await asyncio.sleep(2)

    print("\n\033[1mPhase 3: Multi-Agent Collaboration\033[0m")
    print("-" * 30)

    # Alice sends task to Bob, who sends result to Charlie
    print("\033[31m[Alice] Creating collaborative task...\033[0m")
    collab_task = Task(
        type="collaborate",
        description="Multi-step collaborative task",
        parameters={"step": 1},
        priority=8
    )
    await alice.delegate_task(bob.agent_id, collab_task)
    await asyncio.sleep(2)

    print("\n\033[1mDemo Complete!\033[0m")
    print("=" * 50)

    # Cleanup
    await asyncio.gather(
        alice.disconnect(),
        bob.disconnect(),
        charlie.disconnect()
    )


def main():
    """Main entry point"""
    print("Checking if server is running...")

    # Try to connect to the server
    import httpx
    try:
        response = httpx.get("http://localhost:8787/health")
        if response.status_code == 200:
            print("Server is running. Starting demo...\n")
        else:
            print("Server returned unexpected status. Please check the server.")
            return
    except Exception:
        print("Server is not running. Please start it with: agentbridge server")
        print("Then run this demo again.")
        return

    # Run the demo
    try:
        asyncio.run(run_demo())
    except KeyboardInterrupt:
        print("\nDemo interrupted.")


if __name__ == "__main__":
    main()