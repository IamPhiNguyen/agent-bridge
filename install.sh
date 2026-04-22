#!/bin/bash
# Quick install script for AgentBridge

set -e

echo "Installing AgentBridge..."
echo

# Check Python version
python_version=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
required_version="3.9"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "Error: Python $required_version or higher is required (found $python_version)"
    exit 1
fi

# Install in user mode
pip3 install --user -e .

echo
echo "AgentBridge installed successfully!"
echo
echo "To start the server:"
echo "  agentbridge server"
echo
echo "To see all commands:"
echo "  agentbridge --help"
echo
echo "For examples and documentation, see the README.md file."