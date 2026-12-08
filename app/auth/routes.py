from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from app.core.db import get_db
from app.core.security import create_access_token, decode_access_token
from app.core.config import settings
from app.security.ratelimit import check_rate_limit
from app.security.clientip import get_client_ip
from app.security.token_revocation import revoke_token
from app.auth.schemas import RegisterIn, LoginIn
from app.auth.service import create_user, authenticate
from app.auth.dependencies import get_current_user
from app.auth.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

def set_auth_cookie(response: Response, token: str):
    response.set_cookie(
        key="access_token", value=f"Bearer {token}",
        httponly=True, max_age=settings.JWT_EXPIRE_MINUTES * 60,
        samesite="lax", secure=settings.ENVIRONMENT == "production"
    )

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    # Rate limit by IP address
    client_ip = get_client_ip(request)
    await check_rate_limit(f"auth:register:{client_ip}", limit=5, window=300)
    
    try:
        user = await create_user(db, payload.email, payload.password)
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Email already registered")
    token = create_access_token(subject=str(user.id))
    set_auth_cookie(response, token)
    return {"message": "Registered successfully"}

@router.post("/login")
async def login(payload: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    client_ip = get_client_ip(request)
    await check_rate_limit(f"auth:login:{client_ip}", limit=10, window=300)
    
    user = await authenticate(db, payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    token = create_access_token(subject=str(user.id))
    set_auth_cookie(response, token)
    return {"message": "Logged in successfully"}

@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
):
    cookie_token = request.cookies.get("access_token", "")
    token = cookie_token.removeprefix("Bearer ").strip()

    try:
        payload = decode_access_token(token)
        jti = payload.get("jti")
        expires_at = payload.get("exp")

        if (
            not isinstance(jti, str)
            or not jti
            or not isinstance(expires_at, (int, float))
            or isinstance(expires_at, bool)
        ):
            raise ValueError("Invalid token claims")

    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    await revoke_token(jti, int(expires_at))

    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.ENVIRONMENT == "production",
    )

    return {"message": "Logged out"}

@router.get("/me")
async def read_me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "email": current_user.email}


@router.post("/refresh")
async def refresh(response: Response, current_user: User = Depends(get_current_user)):
    # The old token is not revoked: two open tabs refreshing at once would otherwise
    # log each other out. It simply expires on its own within JWT_EXPIRE_MINUTES.
    await check_rate_limit(f"auth:refresh:{current_user.id}", limit=20, window=300)
    set_auth_cookie(response, create_access_token(subject=str(current_user.id)))
    return {"message": "Session refreshed"}


@router.get("/_debug/ip")
async def _debug_ip(request: Request):
    return {
        "xff": request.headers.get("x-forwarded-for"),
        "client_host": request.client.host if request.client else None,
        "resolved": get_client_ip(request),
    }
