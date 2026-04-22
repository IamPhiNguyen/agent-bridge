from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="agent-bridge",
    version="0.1.0",
    author="AgentBridge Team",
    description="Cross-machine AI agent communication system",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/agent-bridge",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    python_requires=">=3.9",
    install_requires=[
        "fastapi>=0.110.0",
        "uvicorn[standard]>=0.27.1",
        "websockets>=12.0",
        "pydantic>=2.6.1",
        "pydantic-settings>=2.2.1",
        "sqlalchemy>=2.0.27",
        "aiosqlite>=0.20.0",
        "httpx>=0.26.0",
        "click>=8.1.7",
        "python-dotenv>=1.0.1",
        "rich>=13.7.0",
    ],
    entry_points={
        "console_scripts": [
            "agentbridge=agent_bridge.cli.main:cli",
        ],
    },
)