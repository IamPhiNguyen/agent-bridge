"""AgentBridge CLI main entry point"""

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table
from rich.panel import Panel
from rich.json import JSON
import uvicorn

from ..api.app import app
from ..core.client import AgentBridgeClient
from ..core.config import settings
from ..models.agent import AgentStatus
from ..models.message import MessageType, Task

console = Console()


def setup_logging(verbose: bool):
    """Configure logging"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, rich_tracebacks=True)],
    )


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
def cli(verbose: bool):
    """AgentBridge - Cross-machine AI agent communication"""
    setup_logging(verbose)


@cli.command()
@click.option("--host", default="0.0.0.0", help="Host to bind to")
@click.option("--port", default=8787, help="Port to bind to")
@click.option("--reload", is_flag=True, help="Enable auto-reload for development")
def server(host: str, port: int, reload: bool):
    """Start the AgentBridge server"""
    console.print(Panel.fit(
        f"[bold blue]Starting AgentBridge Server[/bold blue]\n"
        f"Host: {host}:{port}\n"
        f"Auth: {'Enabled' if settings.requires_auth else 'Disabled'}"
    ))

    uvicorn.run(
        "agent_bridge.api.app:app" if reload else app,
        host=host,
        port=port,
        reload=reload,
        log_level="info",
    )


@cli.command()
@click.option("--bridge-url", default="http://localhost:8787", help="AgentBridge server URL")
@click.option("--auth-token", envvar="AGENT_BRIDGE_TOKEN", help="Authentication token")
@click.argument("name")
@click.option("--port", default=0, help="Agent port")
@click.option("--capabilities", "-c", multiple=True, help="Agent capabilities")
def register(bridge_url: str, auth_token: Optional[str], name: str, port: int, capabilities: tuple):
    """Register an agent"""
    async def _register():
        async with AgentBridgeClient(
            bridge_url=bridge_url,
            auth_token=auth_token,
            agent_name=name,
            agent_port=port,
            capabilities=list(capabilities),
        ) as client:
            agent = await client.register()
            console.print(Panel.fit(
                f"[bold green]Agent Registered Successfully[/bold green]\n"
                f"ID: {agent.id}\n"
                f"Name: {agent.name}\n"
                f"Status: {agent.status}"
            ))

    asyncio.run(_register())


@cli.command()
@click.option("--bridge-url", default="http://localhost:8787", help="AgentBridge server URL")
@click.option("--auth-token", envvar="AGENT_BRIDGE_TOKEN", help="Authentication token")
@click.option("--status", type=click.Choice(["online", "offline", "busy", "idle"]), help="Filter by status")
def agents(bridge_url: str, auth_token: Optional[str], status: Optional[str]):
    """List all registered agents"""
    async def _list_agents():
        client = AgentBridgeClient(bridge_url=bridge_url, auth_token=auth_token)
        agent_status = AgentStatus(status) if status else None
        agents_list = await client.list_agents(agent_status)
        await client.http_client.aclose()

        table = Table(title="Registered Agents")
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Name", style="magenta")
        table.add_column("Address", style="green")
        table.add_column("Status", style="yellow")
        table.add_column("Capabilities", style="blue")

        for agent in agents_list:
            table.add_row(
                agent.id[:8],
                agent.name,
                agent.address,
                agent.status.value,
                ", ".join(agent.capabilities) or "-"
            )

        console.print(table)

    asyncio.run(_list_agents())


@cli.command()
@click.option("--bridge-url", default="http://localhost:8787", help="AgentBridge server URL")
@click.option("--auth-token", envvar="AGENT_BRIDGE_TOKEN", help="Authentication token")
@click.option("--sender", required=True, help="Sender agent name")
@click.option("--recipient", required=True, help="Recipient agent name")
@click.argument("message")
def send(bridge_url: str, auth_token: Optional[str], sender: str, recipient: str, message: str):
    """Send a message between agents"""
    async def _send_message():
        client = AgentBridgeClient(
            bridge_url=bridge_url,
            auth_token=auth_token,
            agent_name=sender,
        )

        # Register sender if needed
        await client.connect()

        # Find recipient
        agents = await client.list_agents()
        recipient_agent = next((a for a in agents if a.name == recipient), None)
        if not recipient_agent:
            console.print(f"[red]Recipient agent '{recipient}' not found[/red]")
            await client.disconnect()
            return

        # Send message
        msg = await client.send_text(recipient_agent.id, message)
        console.print(Panel.fit(
            f"[bold green]Message Sent[/bold green]\n"
            f"ID: {msg.id}\n"
            f"To: {recipient} ({recipient_agent.id[:8]})\n"
            f"Content: {message}"
        ))

        await client.disconnect()

    asyncio.run(_send_message())


@cli.command()
@click.option("--bridge-url", default="http://localhost:8787", help="AgentBridge server URL")
@click.option("--auth-token", envvar="AGENT_BRIDGE_TOKEN", help="Authentication token")
@click.option("--sender", required=True, help="Sender agent name")
@click.option("--recipient", required=True, help="Recipient agent name")
@click.option("--type", required=True, help="Task type")
@click.option("--description", required=True, help="Task description")
@click.option("--params", type=click.Path(exists=True), help="JSON file with task parameters")
@click.option("--priority", default=5, help="Task priority (1-10)")
def delegate(
    bridge_url: str,
    auth_token: Optional[str],
    sender: str,
    recipient: str,
    type: str,
    description: str,
    params: Optional[str],
    priority: int,
):
    """Delegate a task to another agent"""
    async def _delegate_task():
        client = AgentBridgeClient(
            bridge_url=bridge_url,
            auth_token=auth_token,
            agent_name=sender,
        )

        # Register sender if needed
        await client.connect()

        # Find recipient
        agents = await client.list_agents()
        recipient_agent = next((a for a in agents if a.name == recipient), None)
        if not recipient_agent:
            console.print(f"[red]Recipient agent '{recipient}' not found[/red]")
            await client.disconnect()
            return

        # Load parameters
        parameters = {}
        if params:
            with open(params) as f:
                parameters = json.load(f)

        # Create task
        task = Task(
            type=type,
            description=description,
            parameters=parameters,
            priority=priority,
        )

        # Send task
        msg = await client.delegate_task(recipient_agent.id, task)
        console.print(Panel.fit(
            f"[bold green]Task Delegated[/bold green]\n"
            f"Task ID: {task.id}\n"
            f"To: {recipient} ({recipient_agent.id[:8]})\n"
            f"Type: {type}\n"
            f"Priority: {priority}"
        ))

        await client.disconnect()

    asyncio.run(_delegate_task())


@cli.command()
@click.option("--bridge-url", default="http://localhost:8787", help="AgentBridge server URL")
@click.option("--auth-token", envvar="AGENT_BRIDGE_TOKEN", help="Authentication token")
@click.option("--name", required=True, help="Agent name")
@click.option("--port", default=0, help="Agent port")
def monitor(bridge_url: str, auth_token: Optional[str], name: str, port: int):
    """Monitor messages for an agent (interactive mode)"""
    async def _monitor():
        client = AgentBridgeClient(
            bridge_url=bridge_url,
            auth_token=auth_token,
            agent_name=name,
            agent_port=port,
        )

        console.print(f"[bold blue]Starting monitor for agent: {name}[/bold blue]")

        @client.on_message(MessageType.TEXT)
        async def handle_text_message(message):
            console.print(Panel(
                f"From: {message.sender_id[:8]}\n"
                f"Text: {message.content.get('text', '')}",
                title=f"[yellow]Text Message[/yellow]",
                border_style="yellow"
            ))

        @client.on_task
        async def handle_task(task):
            console.print(Panel(
                f"Type: {task.type}\n"
                f"Description: {task.description}\n"
                f"Priority: {task.priority}\n"
                f"Parameters: {json.dumps(task.parameters, indent=2)}",
                title=f"[cyan]Task Assigned[/cyan]",
                border_style="cyan"
            ))

        # Connect and start monitoring
        await client.connect()
        console.print(f"[green]Agent {name} connected. Monitoring messages...[/green]")
        console.print("[dim]Press Ctrl+C to stop[/dim]")

        try:
            # Keep running
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            console.print("\n[yellow]Stopping monitor...[/yellow]")
        finally:
            await client.disconnect()

    try:
        asyncio.run(_monitor())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    cli()