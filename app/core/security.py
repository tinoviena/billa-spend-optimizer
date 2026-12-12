from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from fastapi import HTTPException, status

from app.core.config import Settings


@dataclass(frozen=True)
class Principal:
    owner_id: str
    email: str
    display_name: str | None = None


class EntraTokenValidator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def validate(self, token: str) -> Principal:
        if not self.settings.entra_tenant_id:
            raise HTTPException(status_code=503, detail="Entra ID is not configured")
        metadata_url = (
            f"https://login.microsoftonline.com/{self.settings.entra_tenant_id}"
            "/v2.0/.well-known/openid-configuration"
        )
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                metadata = (await client.get(metadata_url)).raise_for_status().json()
                jwks = (await client.get(metadata["jwks_uri"])).raise_for_status().json()
            header = jwt.get_unverified_header(token)
            key = next((item for item in jwks["keys"] if item.get("kid") == header.get("kid")), None)
            if key is None:
                raise ValueError("No matching signing key")
            claims: dict[str, Any] = jwt.decode(
                token,
                jwt.algorithms.RSAAlgorithm.from_jwk(key),
                algorithms=["RS256"],
                audience=self.settings.entra_audience or self.settings.entra_client_id,
                issuer=self.settings.entra_issuer or metadata["issuer"],
            )
        except (httpx.HTTPError, KeyError, ValueError, jwt.PyJWTError) as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token") from exc
        owner_id = str(claims.get("oid") or claims.get("sub") or "")
        email = str(
            claims.get("preferred_username") or claims.get("email") or claims.get("upn") or ""
        ).lower()
        if not owner_id or not email:
            raise HTTPException(status_code=401, detail="Token has no usable identity")
        return Principal(owner_id=owner_id, email=email, display_name=claims.get("name"))
