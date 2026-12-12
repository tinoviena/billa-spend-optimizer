from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.security import EntraTokenValidator, Principal


async def current_principal(
    authorization: Annotated[str | None, Header()] = None,
    settings: Settings = Depends(get_settings),
) -> Principal:
    if settings.dev_auth_bypass and settings.app_env != "production":
        email = (settings.dev_auth_email or "dev@example.invalid").lower()
        if settings.allowed_user_emails and email not in settings.allowed_user_emails:
            raise HTTPException(status_code=403, detail="Email is not allowed")
        return Principal(owner_id=f"dev:{email}", email=email, display_name="Development user")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required")
    principal = await EntraTokenValidator(settings).validate(authorization[7:].strip())
    if settings.allowed_user_emails and principal.email not in settings.allowed_user_emails:
        raise HTTPException(status_code=403, detail="Email is not allowed")
    return principal
