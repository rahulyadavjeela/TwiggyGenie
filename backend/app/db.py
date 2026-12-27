import json
import sqlite3
from pathlib import Path
from app.config import DB_PATH, DATA_DIR, CITY_COORDS


_INITIALIZED_PATH: str | None = None


def get_conn() -> sqlite3.Connection:
    global _INITIALIZED_PATH
    db_file = Path(DB_PATH)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if _INITIALIZED_PATH != DB_PATH:
        has_rest = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='restaurants'"
        ).fetchone()
        if not has_rest:
            conn.close()
            init_db()
            _INITIALIZED_PATH = DB_PATH
            conn = sqlite3.connect(DB_PATH, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
        else:
            _INITIALIZED_PATH = DB_PATH
    return conn


def init_db() -> None:
    conn = get_conn()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                city TEXT NOT NULL DEFAULT 'Bengaluru',
                address TEXT NOT NULL DEFAULT 'MG Road, Central',
                lat REAL NOT NULL DEFAULT 12.9716,
                lng REAL NOT NULL DEFAULT 77.5946,
                diet TEXT NOT NULL DEFAULT 'veg',
                allergens TEXT NOT NULL DEFAULT '[]',
                budget REAL NOT NULL DEFAULT 500.0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tokens (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS restaurants (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                cuisine TEXT NOT NULL,
                description TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                rating REAL NOT NULL,
                open_hours TEXT NOT NULL,
                is_open INTEGER NOT NULL,
                price_band INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS dishes (
                id TEXT PRIMARY KEY,
                restaurant_id TEXT NOT NULL,
                name TEXT NOT NULL,
                veg_type TEXT NOT NULL,
                jain_friendly INTEGER NOT NULL,
                spice_level INTEGER NOT NULL,
                allergens TEXT NOT NULL,
                price REAL NOT NULL,
                prep_minutes INTEGER NOT NULL,
                rating REAL NOT NULL,
                FOREIGN KEY (restaurant_id) REFERENCES restaurants(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS cart_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                dish_id TEXT NOT NULL,
                restaurant_id TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                UNIQUE(user_id, dish_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (dish_id) REFERENCES dishes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS order_confirmations (
                confirmation_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                total_amount REAL NOT NULL,
                eta_minutes INTEGER NOT NULL,
                items_snapshot TEXT NOT NULL,
                requires_high_value_ack INTEGER NOT NULL DEFAULT 0,
                expires_at REAL NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                restaurant_id TEXT NOT NULL,
                restaurant_name TEXT NOT NULL,
                items_json TEXT NOT NULL,
                subtotal REAL NOT NULL,
                delivery_fee REAL NOT NULL,
                total_amount REAL NOT NULL,
                eta_minutes INTEGER NOT NULL,
                status TEXT NOT NULL,
                confirmation_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )
        conn.commit()
        seed_dataset(conn)
        seed_demo_users(conn)
    finally:
        conn.close()


def seed_dataset(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0]
    if count > 0:
        return

    rest_file = DATA_DIR / "restaurants.json"
    dish_file = DATA_DIR / "dishes.json"
    if not rest_file.exists() or not dish_file.exists():
        raise FileNotFoundError(f"Dataset files not found in {DATA_DIR}")

    restaurants = json.loads(rest_file.read_text(encoding="utf-8"))
    dishes = json.loads(dish_file.read_text(encoding="utf-8"))

    conn.executemany(
        """
        INSERT INTO restaurants (id, name, city, cuisine, description, lat, lng, rating, open_hours, is_open, price_band)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                r["id"],
                r["name"],
                r["city"],
                r["cuisine"],
                r["description"],
                float(r["lat"]),
                float(r["lng"]),
                float(r["rating"]),
                r["open_hours"],
                1 if r["is_open"] else 0,
                int(r["price_band"]),
            )
            for r in restaurants
        ],
    )

    conn.executemany(
        """
        INSERT INTO dishes (id, restaurant_id, name, veg_type, jain_friendly, spice_level, allergens, price, prep_minutes, rating)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                d["id"],
                d["restaurant_id"],
                d["name"],
                d["veg_type"],
                1 if d["jain_friendly"] else 0,
                int(d["spice_level"]),
                json.dumps(d.get("allergens", [])),
                float(d["price"]),
                int(d["prep_minutes"]),
                float(d["rating"]),
            )
            for d in dishes
        ],
    )
    conn.commit()


def seed_demo_users(conn: sqlite3.Connection) -> None:
    import hashlib
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).isoformat()
    demos = [
        ("demo-veg-user", "veg@twiggy.ai", "Aarav (Veg)", "demo123", "Bengaluru", "Indiranagar, Bengaluru", "veg", ["peanut"], 500.0, "demo-token-veg"),
        ("demo-jain-user", "jain@twiggy.ai", "Diya (Jain)", "demo123", "Mumbai", "Bandra West, Mumbai", "jain", [], 600.0, "demo-token-jain"),
        ("demo-nonveg-user", "nonveg@twiggy.ai", "Rohan (Non-Veg)", "demo123", "Hyderabad", "Banjara Hills, Hyderabad", "nonveg", ["shellfish"], 800.0, "demo-token-nonveg"),
    ]
    for uid, email, name, pw, city, addr, diet, allergens, budget, tok in demos:
        exists = conn.execute("SELECT id FROM users WHERE id = ?", (uid,)).fetchone()
        if not exists:
            pw_hash = hashlib.sha256(pw.encode()).hexdigest()
            lat, lng = CITY_COORDS.get(city, (12.9716, 77.5946))
            conn.execute(
                """
                INSERT INTO users (id, email, name, password_hash, city, address, lat, lng, diet, allergens, budget, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, email, name, pw_hash, city, addr, lat, lng, diet, json.dumps(allergens), budget, now),
            )
            conn.execute(
                "INSERT OR IGNORE INTO tokens (token, user_id, created_at) VALUES (?, ?, ?)",
                (tok, uid, now),
            )
    conn.commit()
