import hashlib
import hmac
import os
import secrets
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import psycopg
from psycopg import Connection, errors
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parent
DOTENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=DOTENV_PATH, override=True)
DATABASE_URL = os.getenv("DATABASE_URL")
DATABASE_SCHEMA_PATH = BASE_DIR / "database.sql"

app = FastAPI(title="Account Demo API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class UserPublic(BaseModel):
    id: int
    username: str
    created_at: datetime


def initialize_database() -> None:
    if not DATABASE_URL:
        raise RuntimeError("Set the DATABASE_URL environment variable to connect to PostgreSQL.")
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute(DATABASE_SCHEMA_PATH.read_text(encoding="utf-8"))


@contextmanager
def database_connection() -> Iterator[Connection]:
    if not DATABASE_URL:
        raise RuntimeError("Set the DATABASE_URL environment variable to connect to PostgreSQL.")
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        yield connection


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)


def normalized_username(username: str) -> str:
    value = username.strip()
    if not value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Username cannot be blank.",
        )
    return value


initialize_database()


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/users", response_model=list[UserPublic])
def list_users() -> list[UserPublic]:
    with database_connection() as connection:
        rows = connection.execute(
            "SELECT id, username, created_at FROM users ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return [UserPublic(**dict(row)) for row in rows]


@app.post("/api/users", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_user(credentials: Credentials) -> UserPublic:
    username = normalized_username(credentials.username)
    salt = secrets.token_bytes(16)
    password_hash = hash_password(credentials.password, salt)

    try:
        with database_connection() as connection:
            row = connection.execute(
                """
                INSERT INTO users (username, password_hash, password_salt)
                VALUES (%s, %s, %s)
                RETURNING id, username, created_at
                """,
                (username, password_hash.hex(), salt.hex()),
            ).fetchone()
    except errors.UniqueViolation as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That username is already registered.",
        ) from error

    return UserPublic(**dict(row))


@app.post("/api/login")
def verify_password(credentials: Credentials) -> dict[str, str]:
    username = normalized_username(credentials.username)
    with database_connection() as connection:
        row = connection.execute(
            """
            SELECT username, password_hash, password_salt
            FROM users
            WHERE lower(username) = lower(%s)
            """,
            (username,),
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    candidate_hash = hash_password(credentials.password, bytes.fromhex(row["password_salt"]))
    if not hmac.compare_digest(candidate_hash.hex(), row["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    return {"message": "Password verified.", "username": row["username"]}
