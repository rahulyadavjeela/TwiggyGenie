import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import Base, create_db_engine, normalize_database_url
from app.db_models import CartItem, Dish, Notification, Order, Restaurant, User


def test_normalize_database_url_formats():
    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgresql://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgresql+psycopg://u:p@host/db") == "postgresql+psycopg://u:p@host/db"


def test_orm_schema_constraints_and_rollback():
    eng = create_db_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        u1 = User(
            id="u1", email="u1@example.com", name="One", password_hash="h1",
            city="Bengaluru", address="A", lat=12.9, lng=77.6, diet="veg",
            allergens="[]", budget=500.0, created_at="2026-12-28T00:00:00Z",
        )
        r1 = Restaurant(
            id="R001", name="Test Rest", city="Bengaluru", cuisine="South Indian",
            description="Test", lat=12.9, lng=77.6, rating=4.5,
            open_hours="10:00-23:00", is_open=1, price_band=2,
        )
        d1 = Dish(
            id="D0001", restaurant_id="R001", name="Dosa", veg_type="veg",
            jain_friendly=0, spice_level=3, allergens="[]", price=120.0,
            prep_minutes=10, rating=4.5,
        )
        s.add_all([u1, r1, d1])
        s.commit()

        # Duplicate cart (user_id, dish_id) must fail unique constraint
        s.add(CartItem(user_id="u1", dish_id="D0001", restaurant_id="R001", quantity=1))
        s.commit()
        s.add(CartItem(user_id="u1", dish_id="D0001", restaurant_id="R001", quantity=2))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()

        # Unique (order_id, event) prevents duplicate notifications
        s.add(Notification(user_id="u1", order_id="ORD-1", event="PLACED", message="ok", email_status="not_configured", is_read=0, created_at="t"))
        s.commit()
        s.add(Notification(user_id="u1", order_id="ORD-1", event="PLACED", message="dup", email_status="not_configured", is_read=0, created_at="t"))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()

        # Unique confirmation_id prevents duplicate orders
        s.add(Order(id="ORD-1", user_id="u1", restaurant_id="R001", restaurant_name="Test Rest", items_json="[]", subtotal=120, delivery_fee=29, total_amount=149, eta_minutes=20, status="PLACED", confirmation_id="conf_1", created_at="t", updated_at="t"))
        s.commit()
        s.add(Order(id="ORD-2", user_id="u1", restaurant_id="R001", restaurant_name="Test Rest", items_json="[]", subtotal=120, delivery_fee=29, total_amount=149, eta_minutes=20, status="PLACED", confirmation_id="conf_1", created_at="t", updated_at="t"))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
