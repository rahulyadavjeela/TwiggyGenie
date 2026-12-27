import hashlib
import json
import secrets
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, HTTPException
from app.config import CITY_COORDS, normalize_allergens, normalize_city, normalize_diet
from app.db import get_conn
from app.models import (
    EvalTokenRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)

router = APIRouter(tags=["auth"])


def _hash_pw(pw: str, salt: str | None = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"pbkdf2${salt}${dk.hex()}"


def _verify_pw(pw: str, stored: str) -> bool:
    if stored.startswith("pbkdf2$"):
        _, salt, _ = stored.split("$", 2)
        return secrets.compare_digest(_hash_pw(pw, salt), stored)
    # Backwards compatibility for legacy demo seed hashes
    legacy = hashlib.sha256(pw.encode("utf-8")).hexdigest()
    return secrets.compare_digest(legacy, stored)


def _user_row_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "city": row["city"],
        "address": row["address"],
        "lat": row["lat"],
        "lng": row["lng"],
        "diet": row["diet"],
        "allergens": json.loads(row["allergens"]),
        "budget": row["budget"],
    }


def get_user_by_token(token: str) -> dict | None:
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT u.* FROM tokens t
            JOIN users u ON u.id = t.user_id
            WHERE t.token = ?
            """,
            (token,),
        ).fetchone()
        return _user_row_to_dict(row) if row else None
    finally:
        conn.close()


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    user = get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired Bearer token")
    return user


@router.post("/api/auth/register")
def register(req: RegisterRequest):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (req.email.lower(),)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Email already registered")
        uid = f"u-{uuid.uuid4().hex[:12]}"
        city = normalize_city(req.city)
        lat, lng = CITY_COORDS.get(city, (12.9716, 77.5946))
        allergens = normalize_allergens(req.allergens)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO users (id, email, name, password_hash, city, address, lat, lng, diet, allergens, budget, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                req.email.lower(),
                req.name,
                _hash_pw(req.password),
                city,
                req.address,
                lat,
                lng,
                normalize_diet(req.diet),
                json.dumps(allergens),
                float(req.budget),
                now,
            ),
        )
        token = f"tg_{secrets.token_urlsafe(24)}"
        conn.execute(
            "INSERT INTO tokens (token, user_id, created_at) VALUES (?, ?, ?)",
            (token, uid, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        return {"token": token, "user": _user_row_to_dict(row)}
    finally:
        conn.close()


@router.post("/api/auth/login")
def login(req: LoginRequest):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (req.email.lower(),),
        ).fetchone()
        if not row or not _verify_pw(req.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        token = f"tg_{secrets.token_urlsafe(24)}"
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO tokens (token, user_id, created_at) VALUES (?, ?, ?)",
            (token, row["id"], now),
        )
        conn.commit()
        return {"token": token, "user": _user_row_to_dict(row)}
    finally:
        conn.close()


@router.post("/api/eval/token")
def create_eval_token(req: EvalTokenRequest):
    conn = get_conn()
    try:
        uid = f"eval-{uuid.uuid4().hex[:12]}"
        city = normalize_city(req.city)
        lat, lng = CITY_COORDS.get(city, (12.9716, 77.5946))
        allergens = normalize_allergens(req.allergens)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO users (id, email, name, password_hash, city, address, lat, lng, diet, allergens, budget, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                f"{uid}@eval.twiggy.ai",
                f"Eval User {uid[-4:]}",
                _hash_pw(secrets.token_hex(8)),
                city,
                f"Central {city}",
                lat,
                lng,
                normalize_diet(req.diet),
                json.dumps(allergens),
                float(req.budget),
                now,
            ),
        )
        token = f"tg_eval_{secrets.token_urlsafe(24)}"
        conn.execute(
            "INSERT INTO tokens (token, user_id, created_at) VALUES (?, ?, ?)",
            (token, uid, now),
        )
        conn.commit()
        return {"token": token}
    finally:
        conn.close()


@router.get("/api/profile")
def get_profile(user: dict = Depends(get_current_user)):
    return user


@router.put("/api/profile")
def update_profile(req: ProfileUpdateRequest, user: dict = Depends(get_current_user)):
    conn = get_conn()
    try:
        city = normalize_city(req.city) if req.city is not None else user["city"]
        lat, lng = CITY_COORDS.get(city, (user["lat"], user["lng"]))
        allergens = (
            normalize_allergens(req.allergens)
            if req.allergens is not None
            else user["allergens"]
        )
        name = req.name if req.name is not None else user["name"]
        address = req.address if req.address is not None else user["address"]
        diet = req.diet.lower() if req.diet is not None else user["diet"]
        budget = float(req.budget) if req.budget is not None else user["budget"]

        conn.execute(
            """
            UPDATE users
            SET name = ?, city = ?, address = ?, lat = ?, lng = ?, diet = ?, allergens = ?, budget = ?
            WHERE id = ?
            """,
            (name, city, address, lat, lng, diet, json.dumps(allergens), budget, user["id"]),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        return _user_row_to_dict(row)
    finally:
        conn.close()
