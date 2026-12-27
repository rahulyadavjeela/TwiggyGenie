import contextvars
from typing import Optional
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from app import commerce
from app.auth import get_user_by_token

current_mcp_user: contextvars.ContextVar[dict | None] = contextvars.ContextVar(
    "current_mcp_user", default=None
)

mcp = MCPServer("Twiggy Genie MCP")


def _require_user() -> dict:
    user = current_mcp_user.get()
    if not user:
        raise PermissionError("Unauthorized: valid Bearer token required")
    return user


@mcp.tool()
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    query: Optional[str] = None,
    max_price_band: Optional[int] = None,
    min_rating: Optional[float] = None,
    only_open: bool = True,
    limit: int = 15,
) -> dict:
    """Search restaurants by city, cuisine, keyword, price band (1-4), and rating."""
    user = _require_user()
    results = commerce.search_restaurants(
        user=user,
        city=city,
        cuisine=cuisine,
        query=query,
        max_price_band=max_price_band,
        min_rating=min_rating,
        only_open=only_open,
        limit=limit,
    )
    return {"restaurants": results, "count": len(results)}


@mcp.tool()
def get_menu(
    restaurant_id: str,
    filter_safe: bool = False,
    max_price: Optional[float] = None,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
) -> dict:
    """Get the menu for a restaurant, optionally filtering to user-safe dishes, price, and spice level (1-5)."""
    user = _require_user()
    return commerce.get_menu(
        user=user,
        restaurant_id=restaurant_id,
        filter_safe=filter_safe,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
    )


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart. Enforces diet, allergen, and open-restaurant guardrails."""
    user = _require_user()
    return commerce.add_to_cart(user=user, dish_id=dish_id, quantity=quantity)


@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's current cart, subtotal, delivery fee, total, and ETA."""
    user = _require_user()
    return commerce.view_cart(user=user)


@mcp.tool()
def preview_order() -> dict:
    """Preview the current cart as an order and generate a short-lived confirmation_id required by place_order."""
    user = _require_user()
    return commerce.preview_order(user=user)


@mcp.tool()
def place_order(confirmation_id: str, high_value_confirmed: bool = False) -> dict:
    """Place an order using a valid, unexpired, unused confirmation_id from preview_order."""
    user = _require_user()
    return commerce.place_order(
        user=user,
        confirmation_id=confirmation_id,
        high_value_confirmed=high_value_confirmed,
    )


@mcp.tool()
def track_order(order_id: Optional[str] = None) -> dict:
    """Track a specific order by order_id or list recent orders for the authenticated user."""
    user = _require_user()
    res = commerce.track_order(user=user, order_id=order_id)
    if isinstance(res, list):
        return {"orders": res}
    return res


@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an active order belonging to the authenticated user."""
    user = _require_user()
    return commerce.cancel_order(user=user, order_id=order_id)


def create_authenticated_mcp_app():
    base_app = mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False,
        ),
    )

    async def auth_middleware(scope, receive, send):
        if scope["type"] != "http":
            await base_app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        auth_val = headers.get(b"authorization", b"").decode("utf-8", errors="ignore")
        if not auth_val.lower().startswith("bearer "):
            resp = JSONResponse({"error": "Missing or invalid Bearer token"}, status_code=401)
            await resp(scope, receive, send)
            return

        token = auth_val.split(" ", 1)[1].strip()
        user = get_user_by_token(token)
        if not user:
            resp = JSONResponse({"error": "Invalid or expired Bearer token"}, status_code=401)
            await resp(scope, receive, send)
            return

        ctx_token = current_mcp_user.set(user)
        try:
            await base_app(scope, receive, send)
        finally:
            current_mcp_user.reset(ctx_token)

    return auth_middleware
