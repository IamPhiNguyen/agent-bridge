"""Authentication middleware for AgentBridge API"""

from typing import Optional
from fastapi import HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from ..core.config import settings


class AuthHandler:
    """Simple authentication handler"""

    def __init__(self):
        self.security = HTTPBearer(auto_error=False)

    async def verify_token(self, credentials: Optional[HTTPAuthorizationCredentials]) -> bool:
        """Verify authentication token"""
        if not settings.requires_auth:
            return True

        if not credentials:
            return False

        token = credentials.credentials

        # Check against auth token or shared secret
        if settings.auth_token and token == settings.auth_token:
            return True

        if settings.shared_secret and token == settings.shared_secret:
            return True

        return False

    async def __call__(self, request: Request) -> bool:
        """Dependency for route authentication"""
        if not settings.requires_auth:
            return True

        credentials = await self.security(request)
        if not await self.verify_token(credentials):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return True


# Global auth handler instance
auth_handler = AuthHandler()