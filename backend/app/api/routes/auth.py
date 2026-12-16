import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.models.auth_token import (
    AuthToken,
    EMAIL_VERIFY,
    PASSWORD_RESET,
)
from app.models.user import User
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    RefreshRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
    GoogleAuthRequest,
    ForgotPasswordResponse,
    MessageResponse,
    TokenMessageResponse,
    TokenResponse,
    UserResponse,
)
from app.services.email import email_configured, send_email

router = APIRouter(prefix="/auth", tags=["Authentication"])

RESET_TOKEN_TTL = timedelta(minutes=60)
VERIFY_TOKEN_TTL = timedelta(hours=24)

GENERIC_FORGOT_MESSAGE = (
    "Bu e-posta adresi kayıtlıysa şifre sıfırlama bağlantısı gönderildi."
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def as_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def create_auth_token(
    db: Session,
    user: User,
    purpose: str,
    ttl: timedelta,
) -> str:
    raw_token = secrets.token_urlsafe(32)

    db.add(
        AuthToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(raw_token),
            expires_at=utcnow() + ttl,
        )
    )

    return raw_token


def consume_auth_token(
    db: Session,
    raw_token: str,
    purpose: str,
) -> AuthToken:
    auth_token = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw_token),
            AuthToken.purpose == purpose,
        )
    )

    if (
        auth_token is None
        or auth_token.used_at is not None
        or as_aware(auth_token.expires_at) <= utcnow()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Geçersiz veya süresi dolmuş token.",
        )

    return auth_token


def send_password_reset_email(email: str, raw_token: str) -> None:
    reset_link = f"{settings.frontend_base_url}/sifre-sifirla?token={raw_token}"

    send_email(
        to=email,
        subject="JobHunter AI - Şifre sıfırlama",
        body=(
            "Merhaba,\n\n"
            "Hesabın için şifre sıfırlama talebi aldık. Şifreni "
            "sıfırlamak için aşağıdaki kodu kullan:\n\n"
            f"{raw_token}\n\n"
            f"Bağlantı: {reset_link}\n\n"
            "Bu kod 60 dakika geçerlidir. Talebi sen yapmadıysan bu "
            "e-postayı yok sayabilirsin.\n\n"
            "JobHunter AI"
        ),
    )


def send_verification_email(email: str, raw_token: str) -> None:
    send_email(
        to=email,
        subject="JobHunter AI - E-posta doğrulama",
        body=(
            "Merhaba,\n\n"
            "JobHunter AI hesabını doğrulamak için aşağıdaki kodu "
            "kullan:\n\n"
            f"{raw_token}\n\n"
            "Bu kod 24 saat geçerlidir.\n\n"
            "JobHunter AI"
        ),
    )


def build_token_response(
    user_id: str,
    token_version: int = 0,
) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user_id, token_version),
        refresh_token=create_refresh_token(user_id, token_version),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    email = request.email.lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    user = User(
        email=email,
        hashed_password=hash_password(request.password),
    )

    db.add(user)
    db.flush()

    verification_token = create_auth_token(
        db,
        user,
        EMAIL_VERIFY,
        VERIFY_TOKEN_TTL,
    )

    db.commit()
    db.refresh(user)

    send_verification_email(email, verification_token)

    return user


@router.post("/login", response_model=TokenResponse)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    email = request.email.lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if (
        user is None
        or not user.is_active
        or not user.hashed_password
        or not verify_password(request.password, user.hashed_password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    return build_token_response(str(user.id), user.token_version)


@router.post("/google", response_model=TokenResponse)
def google_login(
    request: GoogleAuthRequest,
    db: Session = Depends(get_db),
):
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google ile giriş şu anda yapılandırılmamış.",
        )

    try:
        response = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": request.credential},
            timeout=10.0,
        )
        response.raise_for_status()
        info = response.json()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google oturumu doğrulanamadı.",
        )

    if info.get("aud") != settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google oturumu bu uygulama için geçerli değil.",
        )

    email = (info.get("email") or "").lower().strip()
    google_id = str(info.get("sub") or "").strip()
    email_verified = str(info.get("email_verified", "")).lower() == "true"

    if not email or not google_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google hesabından e-posta bilgisi alınamadı.",
        )

    user = db.scalar(select(User).where(User.google_id == google_id))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            user.google_id = google_id
            if email_verified:
                user.email_verified = True
        else:
            user = User(
                email=email,
                hashed_password=None,
                google_id=google_id,
                is_active=True,
                email_verified=email_verified,
            )
            db.add(user)
            db.flush()
            # Profil lazily oluşturuluyor; mevcut akışla uyumlu.

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hesap devre dışı.",
        )

    db.commit()
    db.refresh(user)
    return build_token_response(str(user.id), user.token_version)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: RefreshRequest,
    db: Session = Depends(get_db),
):
    try:
        payload = decode_token(request.refresh_token)

        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type")

        user_id = payload["sub"]
        token_version = int(payload.get("ver", 0))

        user = db.get(User, user_id)

        if user is None or not user.is_active:
            raise ValueError("User not found")

        if token_version != user.token_version:
            raise ValueError("Token version mismatch")

    except (
        jwt.InvalidTokenError,
        ValueError,
        KeyError,
        TypeError,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    return build_token_response(str(user.id), user.token_version)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    email = request.email.lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    dev_token: str | None = None
    if user is not None and user.is_active:
        raw_token = create_auth_token(
            db,
            user,
            PASSWORD_RESET,
            RESET_TOKEN_TTL,
        )
        db.commit()

        send_password_reset_email(user.email, raw_token)

        if not email_configured():
            dev_token = raw_token

    return ForgotPasswordResponse(
        message=GENERIC_FORGOT_MESSAGE,
        dev_token=dev_token,
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    auth_token = consume_auth_token(
        db,
        request.token,
        PASSWORD_RESET,
    )

    user = db.get(User, auth_token.user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Geçersiz veya süresi dolmuş token.",
        )

    now = utcnow()

    user.hashed_password = hash_password(request.new_password)
    user.token_version = user.token_version + 1

    auth_token.used_at = now

    other_tokens = db.scalars(
        select(AuthToken).where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == PASSWORD_RESET,
            AuthToken.used_at.is_(None),
        )
    )

    for pending_token in other_tokens:
        pending_token.used_at = now

    db.commit()

    return MessageResponse(
        message="Şifren güncellendi. Tüm oturumlar kapatıldı."
    )


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(
    request: VerifyEmailRequest,
    db: Session = Depends(get_db),
):
    auth_token = consume_auth_token(
        db,
        request.token,
        EMAIL_VERIFY,
    )

    user = db.get(User, auth_token.user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Geçersiz veya süresi dolmuş token.",
        )

    user.email_verified = True
    auth_token.used_at = utcnow()

    db.commit()

    return MessageResponse(message="E-posta adresin doğrulandı.")


@router.post(
    "/resend-verification",
    response_model=TokenMessageResponse,
)
def resend_verification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.email_verified:
        return TokenMessageResponse(
            message="E-posta adresin zaten doğrulanmış."
        )

    raw_token = create_auth_token(
        db,
        current_user,
        EMAIL_VERIFY,
        VERIFY_TOKEN_TTL,
    )
    db.commit()

    send_verification_email(current_user.email, raw_token)

    dev_token = None if email_configured() else raw_token

    return TokenMessageResponse(
        message="Doğrulama e-postası gönderildi.",
        dev_token=dev_token,
    )


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.token_version = current_user.token_version + 1
    db.commit()

    return MessageResponse(
        message="Tüm cihazlardaki oturumlar kapatıldı."
    )


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user
