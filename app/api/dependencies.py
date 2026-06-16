from typing import Annotated

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

security = HTTPBearer(auto_error=False)
CredentialsDep = Annotated[HTTPAuthorizationCredentials | None, Depends(security)]
ApiKeyHeaderDep = Annotated[str | None, Header()]


async def verify_api_key(
    credentials: CredentialsDep,
    x_api_key: ApiKeyHeaderDep = None,
) -> None:
    settings = get_settings()
    key = credentials.credentials if credentials else x_api_key

    if key != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
