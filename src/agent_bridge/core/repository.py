"""Repository classes for database operations"""

from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy import select, update, delete, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.agent import Agent, AgentStatus
from ..models.message import Message, MessageFilter, Task, TaskResult
from ..models.database import AgentDB, MessageDB, TaskDB


class AgentRepository:
    """Repository for agent-related database operations"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, agent: Agent) -> Agent:
        """Create a new agent"""
        db_agent = AgentDB(
            id=agent.id,
            name=agent.name,
            host=agent.host,
            port=agent.port,
            status=agent.status.value,
            capabilities=agent.capabilities,
            meta=agent.metadata,
        )
        self.session.add(db_agent)
        await self.session.flush()
        return agent

    async def get(self, agent_id: str) -> Optional[Agent]:
        """Get an agent by ID"""
        result = await self.session.execute(
            select(AgentDB).where(AgentDB.id == agent_id)
        )
        db_agent = result.scalar_one_or_none()
        if db_agent:
            return Agent.model_validate(db_agent)
        return None

    async def get_all(self, status: Optional[AgentStatus] = None) -> List[Agent]:
        """Get all agents, optionally filtered by status"""
        query = select(AgentDB)
        if status:
            query = query.where(AgentDB.status == status.value)

        result = await self.session.execute(query)
        return [Agent.model_validate(db_agent) for db_agent in result.scalars()]

    async def update_status(self, agent_id: str, status: AgentStatus) -> bool:
        """Update agent status"""
        result = await self.session.execute(
            update(AgentDB)
            .where(AgentDB.id == agent_id)
            .values(status=status.value, last_seen=datetime.utcnow())
        )
        return result.rowcount > 0

    async def update_heartbeat(self, agent_id: str) -> bool:
        """Update agent heartbeat timestamp"""
        result = await self.session.execute(
            update(AgentDB)
            .where(AgentDB.id == agent_id)
            .values(last_seen=datetime.utcnow())
        )
        return result.rowcount > 0

    async def delete(self, agent_id: str) -> bool:
        """Delete an agent"""
        result = await self.session.execute(
            delete(AgentDB).where(AgentDB.id == agent_id)
        )
        return result.rowcount > 0

    async def cleanup_stale_agents(self, timeout_minutes: int = 5) -> int:
        """Mark agents as offline if they haven't been seen recently"""
        cutoff = datetime.utcnow() - timedelta(minutes=timeout_minutes)
        result = await self.session.execute(
            update(AgentDB)
            .where(
                and_(
                    AgentDB.last_seen < cutoff,
                    AgentDB.status != AgentStatus.OFFLINE.value
                )
            )
            .values(status=AgentStatus.OFFLINE.value)
        )
        return result.rowcount


class MessageRepository:
    """Repository for message-related database operations"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, message: Message) -> Message:
        """Create a new message"""
        db_message = MessageDB(
            id=message.id,
            type=message.type.value,
            sender_id=message.sender_id,
            recipient_id=message.recipient_id,
            content=message.content,
            correlation_id=message.correlation_id,
            meta=message.metadata,
        )
        self.session.add(db_message)
        await self.session.flush()
        return message

    async def get(self, message_id: str) -> Optional[Message]:
        """Get a message by ID"""
        result = await self.session.execute(
            select(MessageDB).where(MessageDB.id == message_id)
        )
        db_message = result.scalar_one_or_none()
        if db_message:
            return Message.model_validate(db_message)
        return None

    async def get_filtered(self, filter: MessageFilter) -> List[Message]:
        """Get messages with filtering"""
        query = select(MessageDB)

        conditions = []
        if filter.sender_id:
            conditions.append(MessageDB.sender_id == filter.sender_id)
        if filter.recipient_id:
            conditions.append(MessageDB.recipient_id == filter.recipient_id)
        if filter.type:
            conditions.append(MessageDB.type == filter.type.value)
        if filter.correlation_id:
            conditions.append(MessageDB.correlation_id == filter.correlation_id)
        if filter.since:
            conditions.append(MessageDB.timestamp >= filter.since)
        if filter.until:
            conditions.append(MessageDB.timestamp <= filter.until)

        if conditions:
            query = query.where(and_(*conditions))

        query = query.order_by(MessageDB.timestamp.desc()).limit(filter.limit)

        result = await self.session.execute(query)
        return [Message.model_validate(db_message) for db_message in result.scalars()]

    async def get_undelivered_messages(self, recipient_id: str) -> List[Message]:
        """Get undelivered messages for a specific recipient"""
        # For MVP, we'll just get recent messages
        # In production, you'd track delivery status
        filter = MessageFilter(
            recipient_id=recipient_id,
            limit=50
        )
        return await self.get_filtered(filter)


class TaskRepository:
    """Repository for task-related database operations"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, task: Task, assigned_to: Optional[str] = None) -> Task:
        """Create a new task"""
        db_task = TaskDB(
            id=task.id,
            type=task.type,
            description=task.description,
            parameters=task.parameters,
            priority=task.priority,
            timeout=task.timeout,
            assigned_to=assigned_to,
        )
        self.session.add(db_task)
        await self.session.flush()
        return task

    async def get(self, task_id: str) -> Optional[Task]:
        """Get a task by ID"""
        result = await self.session.execute(
            select(TaskDB).where(TaskDB.id == task_id)
        )
        db_task = result.scalar_one_or_none()
        if db_task:
            return Task.model_validate(db_task)
        return None

    async def update_result(self, task_result: TaskResult) -> bool:
        """Update task with execution result"""
        result = await self.session.execute(
            update(TaskDB)
            .where(TaskDB.id == task_result.task_id)
            .values(
                status=task_result.status,
                result=task_result.result,
                error=task_result.error,
                execution_time=task_result.execution_time,
                completed_at=task_result.completed_at,
            )
        )
        return result.rowcount > 0

    async def get_pending_tasks(self, agent_id: Optional[str] = None) -> List[Task]:
        """Get pending tasks, optionally for a specific agent"""
        query = select(TaskDB).where(TaskDB.status == "pending")
        if agent_id:
            query = query.where(TaskDB.assigned_to == agent_id)
        query = query.order_by(TaskDB.priority.desc(), TaskDB.created_at)

        result = await self.session.execute(query)
        return [Task.model_validate(db_task) for db_task in result.scalars()]