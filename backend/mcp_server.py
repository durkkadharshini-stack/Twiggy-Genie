from contextvars import ContextVar

from mcp.server.fastmcp import FastMCP

from backend.auth import verify_token
from backend.database import get_db
from backend.models import Restaurant, Dish
from backend import main as api


# Current authenticated user
current_user = ContextVar("current_user", default=None)


# MCP server
mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True
)


# -----------------------------
# TOOL 1: SEARCH RESTAURANTS
# -----------------------------
@mcp.tool()
def search_restaurants(
    city: str = "",
    cuisine: str = ""
) -> dict:
    """Search restaurants by city and cuisine."""

    db = next(get_db())

    try:
        return api.get_restaurants(
            city=city,
            cuisine=cuisine,
            db=db
        )
    finally:
        db.close()


# -----------------------------
# TOOL 2: GET MENU
# -----------------------------
@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get the menu of a restaurant."""

    db = next(get_db())

    try:
        return api.get_menu(
            restaurant_id=restaurant_id,
            db=db
        )
    finally:
        db.close()


# -----------------------------
# TOOL 3: ADD TO CART
# -----------------------------
@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1
) -> dict:
    """Add a dish to the authenticated user's cart."""

    db = next(get_db())

    try:
        item = api.CartRequest(
            user_id=current_user.get(),
            dish_id=dish_id,
            quantity=quantity
        )

        return api.add_to_cart(item=item, db=db)

    finally:
        db.close()


# -----------------------------
# TOOL 4: VIEW CART
# -----------------------------
@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's cart."""

    return api.view_cart(
        user_id=current_user.get()
    )


# -----------------------------
# TOOL 5: PREVIEW ORDER
# -----------------------------
@mcp.tool()
def preview_order() -> dict:
    """Preview cart and total before ordering."""

    return api.preview_order(
        user_id=current_user.get()
    )


# -----------------------------
# TOOL 6: PLACE ORDER
# -----------------------------
@mcp.tool()
def place_order(
    confirmed: bool = False
) -> dict:
    """Place order only after explicit user confirmation."""

    item = api.OrderRequest(
        user_id=current_user.get(),
        confirmed=confirmed
    )

    return api.place_order(item=item)


# -----------------------------
# TOOL 7: TRACK ORDER
# -----------------------------
@mcp.tool()
def track_order(order_id: int) -> dict:
    """Track an order owned by the current user."""

    order = api.orders.get(order_id)

    if not order:
        return {"error": "Order not found"}

    if order["user_id"] != current_user.get():
        return {"error": "Access denied"}

    return api.track_order(order_id=order_id)


# -----------------------------
# TOOL 8: CANCEL ORDER
# -----------------------------
@mcp.tool()
def cancel_order(order_id: int) -> dict:
    """Cancel an order owned by the current user."""

    order = api.orders.get(order_id)

    if not order:
        return {"error": "Order not found"}

    if order["user_id"] != current_user.get():
        return {"error": "Access denied"}

    return api.cancel_order(order_id=order_id)


# -----------------------------
# JWT AUTH MIDDLEWARE
# -----------------------------
class JWTMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))

        authorization = headers.get(
            b"authorization", b""
        ).decode()

        user_id = None

        if authorization.lower().startswith("bearer "):
            token = authorization.split(" ", 1)[1]
            user_id = verify_token(token)

        if user_id is None:

            body = b'{"error":"Invalid or missing token"}'

            await send({
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json")
                ]
            })

            await send({
                "type": "http.response.body",
                "body": body
            })

            return

        context_token = current_user.set(user_id)

        try:
            await self.app(scope, receive, send)

        finally:
            current_user.reset(context_token)


# Protected MCP application
app = JWTMiddleware(
    mcp.streamable_http_app()
)