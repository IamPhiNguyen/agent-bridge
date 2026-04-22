# AgentBridge 🌉

Cross-machine AI agent communication system that enables Claude Code instances (or any AI agents) to communicate and collaborate across different machines.

## Features

- **Agent Discovery**: Agents can register themselves and discover other agents on the network
- **Message Passing**: Send and receive messages between agents across machines
- **Task Delegation**: Delegate tasks to other agents and receive results
- **WebSocket Support**: Real-time bidirectional communication
- **Simple CLI**: Easy-to-use command line interface
- **Docker Support**: Ready for containerized deployment
- **Authentication**: Optional token-based authentication

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/agent-bridge.git
cd agent-bridge

# Install in development mode
pip install -e .

# Or install dependencies only
pip install -r requirements.txt
```

### Start the Server

```bash
# Start the AgentBridge server on default port 8787
agentbridge server

# Or with custom settings
agentbridge server --host 0.0.0.0 --port 8787
```

### Register an Agent

```bash
# Register a new agent
agentbridge register "my-agent" --capabilities task_processing text_analysis

# With authentication
export AGENT_BRIDGE_TOKEN=your-secret-token
agentbridge register "my-agent" --bridge-url http://server:8787
```

### Send Messages

```bash
# Send a message between agents
agentbridge send --sender "agent1" --recipient "agent2" "Hello from agent1!"

# Delegate a task
agentbridge delegate \
  --sender "agent1" \
  --recipient "agent2" \
  --type "process_data" \
  --description "Process the CSV file" \
  --priority 8
```

### Monitor Messages

```bash
# Start monitoring messages for an agent
agentbridge monitor --name "my-agent"
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    AgentBridge Server                        │
│  ┌─────────────┐  ┌─────────────┐  ┌────────────────────┐  │
│  │   FastAPI   │  │  WebSocket  │  │     SQLite DB      │  │
│  │   REST API  │  │   Manager   │  │  (Agent Registry)  │  │
│  └─────────────┘  └─────────────┘  └────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
         ↑                    ↑                    ↑
         │ HTTP/WS           │ HTTP/WS           │ HTTP/WS
         ↓                    ↓                    ↓
┌────────────────┐   ┌────────────────┐   ┌────────────────┐
│    Agent A     │   │    Agent B     │   │    Agent C     │
│ (Machine 1)    │   │ (Machine 2)    │   │ (Machine 3)    │
└────────────────┘   └────────────────┘   └────────────────┘
```

## Python API Usage

```python
import asyncio
from agent_bridge import AgentBridgeClient, MessageType

async def main():
    # Create client
    client = AgentBridgeClient(
        bridge_url="http://localhost:8787",
        agent_name="my-agent",
        capabilities=["text_processing", "task_execution"]
    )

    # Define message handler
    @client.on_message(MessageType.TEXT)
    async def handle_text_message(message):
        print(f"Received: {message.content['text']}")
        # Reply back
        await client.send_text(message.sender_id, "Message received!")

    # Define task handler
    @client.on_task
    async def handle_task(task):
        print(f"Processing task: {task.type}")
        # Execute task and return result
        result = {"output": f"Completed {task.type}"}
        await client.submit_task_result(TaskResult(
            task_id=task.id,
            status="success",
            result=result,
            execution_time=1.0
        ))

    # Connect and run
    await client.connect()
    print(f"Agent connected with ID: {client.agent_id}")

    # List other agents
    agents = await client.list_agents()
    for agent in agents:
        if agent.id != client.agent_id:
            print(f"Found agent: {agent.name} - {agent.status}")

    # Send a message to another agent
    if agents:
        target = agents[0]
        await client.send_text(target.id, "Hello from Python!")

    # Keep running
    try:
        await asyncio.Event().wait()
    finally:
        await client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
```

## Docker Deployment

### Using Docker Compose

```bash
# Start the server
docker-compose up -d

# View logs
docker-compose logs -f

# Stop the server
docker-compose down
```

### Manual Docker Build

```bash
# Build the image
docker build -t agentbridge:latest .

# Run the container
docker run -d \
  --name agentbridge \
  -p 8787:8787 \
  -v agentbridge_data:/data \
  -e SHARED_SECRET=your-secret-key \
  agentbridge:latest
```

## Configuration

Configuration can be set via environment variables or `.env` file:

```bash
# Server Settings
HOST=0.0.0.0
PORT=8787
DEBUG=false

# Security Settings
AUTH_ENABLED=true
SHARED_SECRET=your-shared-secret-here

# Database Settings
DATABASE_URL=sqlite+aiosqlite:///agent_bridge.db

# Agent Settings
AGENT_TIMEOUT_MINUTES=5
AGENT_HEARTBEAT_INTERVAL=30
```

## API Reference

### REST Endpoints

- `GET /health` - Health check
- `POST /agents/register` - Register a new agent
- `GET /agents` - List all agents
- `GET /agents/{agent_id}` - Get specific agent
- `POST /agents/{agent_id}/heartbeat` - Update agent heartbeat
- `DELETE /agents/{agent_id}` - Unregister an agent
- `POST /messages` - Send a message
- `GET /messages` - Get messages with filtering
- `POST /tasks` - Create a new task
- `POST /tasks/{task_id}/result` - Submit task result

### WebSocket Endpoint

- `WS /ws/{agent_id}` - WebSocket connection for real-time communication

## Examples

See the `examples/` directory for complete examples:

- `simple_agent.py` - Basic agent that sends and receives messages
- `cross_machine_demo.py` - Full demo of cross-machine communication

### Running the Cross-Machine Demo

On Machine 1:
```bash
cd examples
python cross_machine_demo.py --name agent1 --server http://your-server:8787
```

On Machine 2:
```bash
cd examples
python cross_machine_demo.py --name agent2 --server http://your-server:8787
```

The agents will automatically discover each other and start exchanging messages and tasks.

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=agent_bridge tests/

# Run specific test file
pytest tests/test_api.py
```

## Development

```bash
# Install development dependencies
pip install -r requirements.txt

# Format code
black src/

# Sort imports
isort src/

# Run linter
flake8 src/

# Type checking
mypy src/
```

## Security Considerations

- Always use authentication in production (`AUTH_ENABLED=true`)
- Use HTTPS in production environments
- Keep the shared secret secure and rotate regularly
- Consider network isolation for sensitive deployments
- Monitor agent registrations and activities

## Troubleshooting

### Agents appear offline
- Check network connectivity between agents and server
- Verify heartbeat intervals are configured correctly
- Check server logs for connection errors

### Messages not delivered
- Ensure recipient agent is online
- Check WebSocket connection status
- Verify message size is within limits

### Authentication failures
- Verify auth token matches on client and server
- Check environment variables are loaded correctly
- Ensure Authorization header is properly formatted

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

Built to enable cross-machine communication for AI agents, particularly Claude Code instances, facilitating collaborative AI workflows across distributed systems.