#!/bin/bash
# Test setup script for AgentBridge

set -e

echo "AgentBridge Test Setup Script"
echo "============================"

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    exit 1
fi

echo "1. Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate || . venv/Scripts/activate

echo "2. Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo "3. Installing AgentBridge in development mode..."
pip install -e .

echo "4. Setting up environment..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env file from template"
fi

# Generate a random shared secret
SECRET=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
sed -i.bak "s/your-shared-secret-here/$SECRET/g" .env || sed -i '' "s/your-shared-secret-here/$SECRET/g" .env
echo "Generated shared secret in .env"

echo "5. Running tests..."
pytest tests/ -v

echo ""
echo "Setup complete! To get started:"
echo ""
echo "1. Activate virtual environment:"
echo "   source venv/bin/activate"
echo ""
echo "2. Start the server:"
echo "   agentbridge server"
echo ""
echo "3. In another terminal, run an example agent:"
echo "   python examples/simple_agent.py"
echo ""
echo "4. Or test with CLI:"
echo "   agentbridge agents"
echo ""