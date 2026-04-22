"""Database models using SQLAlchemy"""

from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, JSON, Text, Float, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func

Base = declarative_base()


class AgentDB(Base):
    """Database model for agents"""
    __tablename__ = "agents"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    host = Column(String, nullable=False)
    port = Column(Integer, nullable=False)
    status = Column(String, default="offline")
    capabilities = Column(JSON, default=list)
    meta = Column("metadata", JSON, default=dict)
    registered_at = Column(DateTime, default=func.now())
    last_seen = Column(DateTime, default=func.now())

    __table_args__ = (
        Index('idx_agent_status', 'status'),
        Index('idx_agent_host_port', 'host', 'port'),
    )


class MessageDB(Base):
    """Database model for messages"""
    __tablename__ = "messages"

    id = Column(String, primary_key=True)
    type = Column(String, nullable=False)
    sender_id = Column(String, nullable=False)
    recipient_id = Column(String, nullable=True)
    content = Column(JSON, nullable=False)
    timestamp = Column(DateTime, default=func.now())
    correlation_id = Column(String, nullable=True)
    meta = Column("metadata", JSON, default=dict)

    __table_args__ = (
        Index('idx_message_type', 'type'),
        Index('idx_message_sender', 'sender_id'),
        Index('idx_message_recipient', 'recipient_id'),
        Index('idx_message_correlation', 'correlation_id'),
        Index('idx_message_timestamp', 'timestamp'),
    )


class TaskDB(Base):
    """Database model for tasks"""
    __tablename__ = "tasks"

    id = Column(String, primary_key=True)
    type = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    parameters = Column(JSON, default=dict)
    priority = Column(Integer, default=1)
    timeout = Column(Integer, nullable=True)
    status = Column(String, default="pending")
    assigned_to = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now())
    completed_at = Column(DateTime, nullable=True)
    result = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)
    execution_time = Column(Float, nullable=True)

    __table_args__ = (
        Index('idx_task_status', 'status'),
        Index('idx_task_assigned_to', 'assigned_to'),
        Index('idx_task_created_at', 'created_at'),
    )