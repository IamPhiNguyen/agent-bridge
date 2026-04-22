"""Test configuration and fixtures"""

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
import os
import tempfile
from pathlib import Path

from agent_bridge.api.app import app
from agent_bridge.core.database import DatabaseManager
from agent_bridge.models.database import Base


@pytest.fixture
def temp_db():
    """Create a temporary database file"""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    yield db_path
    # Cleanup
    if os.path.exists(db_path):
        os.unlink(db_path)


@pytest_asyncio.fixture
async def db_manager(temp_db):
    """Create a test database manager"""
    db_url = f"sqlite+aiosqlite:///{temp_db}"
    manager = DatabaseManager(db_url)
    await manager.init_db()
    yield manager
    await manager.close()


@pytest_asyncio.fixture
async def db_session(db_manager):
    """Get a database session"""
    async with db_manager.get_session() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_manager):
    """Create test client"""
    # Override the database manager in the app
    from agent_bridge.api import app as api_app
    api_app.db_manager = db_manager

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def auth_headers():
    """Get auth headers for testing"""
    return {"Authorization": "Bearer test-token"}