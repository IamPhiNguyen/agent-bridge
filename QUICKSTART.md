# AgentBridge Quick Start Guide

Get AgentBridge running in 5 minutes!

## 1. Installation (30 seconds)

```bash
# Clone and install
git clone https://github.com/yourusername/agent-bridge.git
cd agent-bridge
./install.sh
```

## 2. Start the Server (10 seconds)

```bash
# In Terminal 1
agentbridge server
```

You should see:
```
Starting AgentBridge Server
Host: 0.0.0.0:8787
Auth: Enabled
```

## 3. Run Your First Agent (20 seconds)

```bash
# In Terminal 2
cd examples
python simple_agent.py
```

## 4. Send a Message Between Agents (30 seconds)

```bash
# In Terminal 3
# Register two agents
agentbridge register agent1
agentbridge register agent2

# Send a message
agentbridge send --sender agent1 --recipient agent2 "Hello from agent1!"
```

## 5. Run the Interactive Demo (1 minute)

```bash
# Make sure server is running, then:
python scripts/demo.py
```

This will show:
- Multiple agents connecting
- Messages being exchanged
- Tasks being delegated and completed

## What's Next?

### Try Cross-Machine Communication

On Machine A:
```bash
agentbridge server
```

On Machine B:
```bash
export AGENT_BRIDGE_TOKEN=your-secret
python examples/cross_machine_demo.py --name agent1 --server http://machineA:8787
```

On Machine C:
```bash
export AGENT_BRIDGE_TOKEN=your-secret
python examples/cross_machine_demo.py --name agent2 --server http://machineA:8787
```

### Build Your Own Agent

```python
from agent_bridge import AgentBridgeClient, MessageType

async def my_agent():
    client = AgentBridgeClient(
        bridge_url="http://localhost:8787",
        agent_name="my-custom-agent"
    )

    @client.on_message(MessageType.TEXT)
    async def handle_message(message):
        print(f"Got: {message.content['text']}")
        await client.send_text(message.sender_id, "Thanks!")

    await client.connect()
    # Your agent is now live!
```

### Useful Commands

```bash
# List all connected agents
agentbridge agents

# Monitor messages for an agent
agentbridge monitor --name my-agent

# Check server health
curl http://localhost:8787/health
```

## Troubleshooting

**Server won't start?**
- Check port 8787 is free: `lsof -i :8787`
- Try a different port: `agentbridge server --port 9000`

**Authentication errors?**
- Set auth token: `export AGENT_BRIDGE_TOKEN=your-secret`
- Or disable auth (dev only): Set `AUTH_ENABLED=false` in `.env`

**Can't connect across machines?**
- Check firewall allows port 8787
- Use server's actual IP, not localhost
- Verify network connectivity: `ping server-ip`

## Need Help?

- Read the full README.md
- Check examples/ directory for more code
- Run tests: `pytest tests/`