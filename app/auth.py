import os
from typing import Optional

import httpx
from fastapi import Header, HTTPException, status


GATEWAY_SECRET = os.getenv("GATEWAY_SECRET", "tom-service-chat-gateway-secret")
USER_SERVICE_BASE_URL = os.getenv(
    "USER_SERVICE_BASE_URL", "http://tom-service-user:8080/api/v1"
)


class AuthenticatedUser(dict):
    @property
    def user_id(self) -> str:
        return self["user_id"]

    @property
    def username(self) -> str:
        return self["username"]

    @property
    def email(self) -> str:
        return self["email"]


async def _load_user_from_token(authorization: str) -> AuthenticatedUser:
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=3.0)) as client:
        response = await client.get(
            f"{USER_SERVICE_BASE_URL}/members/profile",
            headers={"Authorization": authorization},
        )

    if response.status_code == status.HTTP_401_UNAUTHORIZED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token",
        )
    response.raise_for_status()

    profile = response.json()
    email = profile.get("email")
    username = profile.get("username")
    if not email or not username:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="User service profile response is incomplete",
        )

    return AuthenticatedUser(
        user_id=profile.get("id") or email,
        username=username,
        email=email,
    )


async def require_gateway_user(
    x_gateway_secret: Optional[str] = Header(default=None),
    x_user_id: Optional[str] = Header(default=None),
    x_username: Optional[str] = Header(default=None),
    x_user_email: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> AuthenticatedUser:
    if authorization and authorization.startswith("Bearer "):
        return await _load_user_from_token(authorization)

    if x_gateway_secret != GATEWAY_SECRET:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid gateway secret"
        )

    if not x_user_id or not x_username or not x_user_email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing user headers"
        )

    return AuthenticatedUser(user_id=x_user_id, username=x_username, email=x_user_email)
