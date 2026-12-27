import json
import os
import re

from fastapi import APIRouter
from pydantic import BaseModel
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from backend.ai import ask_ai
from backend.auth import create_token

router = APIRouter()

PORT = os.getenv("PORT", "8004")

MCP_URL = os.getenv(
    "MCP_URL",
    f"http://127.0.0.1:{PORT}/mcp"
)
USER_ID = 1


class ChatRequest(BaseModel):
    message: str


async def call_mcp_tool(tool_name, arguments):
    token = create_token(USER_ID)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                tool_name,
                arguments=arguments
            )

            if result.isError:
                raise RuntimeError(
                    f"MCP tool failed: {tool_name}"
                )

            if result.structuredContent:
                return result.structuredContent

            output = []

            for item in result.content:
                if hasattr(item, "text"):
                    try:
                        output.append(json.loads(item.text))
                    except Exception:
                        output.append(item.text)

            if len(output) == 1:
                return output[0]

            return output


def extract_quantity(message):
    match = re.search(r"\b(\d+)\b", message)

    if match:
        return min(int(match.group(1)), 20)

    numbers = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5
    }

    for word, value in numbers.items():
        if re.search(rf"\b{word}\b", message.lower()):
            return value

    return 1


@router.post("/ai/chat")
async def ai_chat(request: ChatRequest):

    message = request.message
    lower = message.lower()

    try:

        # 1. View cart
        if "cart" in lower and not any(
            word in lower for word in ["add", "want", "put"]
        ):
            result = await call_mcp_tool(
                "view_cart", {}
            )

            return {
                "reply": json.dumps(result, indent=2),
                "mcp_used": True,
                "tool": "view_cart"
            }

        # 2. Preview order
        if any(word in lower for word in [
            "place my order",
            "place order",
            "checkout",
            "preview order"
        ]):
            result = await call_mcp_tool(
                "preview_order", {}
            )

            return {
                "reply": (
                    f"{json.dumps(result, indent=2)}"
                    "\n\nPlease confirm your order."
                ),
                "mcp_used": True,
                "tool": "preview_order"
            }

        # 3. Explicit order confirmation
        if lower.strip() in [
            "yes, confirm",
            "yes confirm",
            "confirm",
            "confirm order"
        ]:
            result = await call_mcp_tool(
                "place_order",
                {"confirmed": True}
            )

            return {
                "reply": json.dumps(result, indent=2),
                "mcp_used": True,
                "tool": "place_order"
            }

        # 4. Track order
        track_match = re.search(
            r"(?:track|where is|status).*?(\d+)",
            lower
        )

        if track_match:
            order_id = int(track_match.group(1))

            result = await call_mcp_tool(
                "track_order",
                {"order_id": order_id}
            )

            return {
                "reply": json.dumps(result, indent=2),
                "mcp_used": True,
                "tool": "track_order"
            }

        # 5. Cancel order
        cancel_match = re.search(
            r"cancel.*?(?:order\s*)?(\d+)",
            lower
        )

        if cancel_match:
            order_id = int(cancel_match.group(1))

            result = await call_mcp_tool(
                "cancel_order",
                {"order_id": order_id}
            )

            return {
                "reply": json.dumps(result, indent=2),
                "mcp_used": True,
                "tool": "cancel_order"
            }

        # 6. Natural language food ordering
        order_words = [
            "i want",
            "i would like",
            "i'd like",
            "add",
            "order",
            "put",
            "give me",
            "buy"
        ]

        is_order_request = any(
            word in lower for word in order_words
        )

        excluded = [
            "show order",
            "my order",
            "order status",
            "preview",
            "place order"
        ]

        if is_order_request and not any(
            word in lower for word in excluded
        ):

            dish_match = re.search(
                r"\bD\d{4,}\b",
                message.upper()
            )

            quantity = extract_quantity(message)

            # If dish ID directly provided
            if dish_match:
                dish_id = dish_match.group()

                result = await call_mcp_tool(
                    "add_to_cart",
                    {
                        "dish_id": dish_id,
                        "quantity": quantity
                    }
                )

                return {
                    "reply": json.dumps(result, indent=2),
                    "mcp_used": True,
                    "tool": "add_to_cart"
                }

            # Find dish by name from R001 menu
            menu = await call_mcp_tool(
                "get_menu",
                {"restaurant_id": "R001"}
            )

            prompt = f"""
You are a food ordering assistant.

Match the customer's requested food to
one dish in the supplied menu.

CUSTOMER REQUEST:
{message}

MENU:
{json.dumps(menu, default=str)[:18000]}

Return ONLY the matching dish ID.

Example:
D0001

Rules:
- Do not invent dish IDs.
- If there is no matching dish, return NONE.
- Return no explanation.
"""

            dish_id = ask_ai(prompt).strip().upper()

            match = re.fullmatch(
                r"D\d{4,}",
                dish_id
            )

            if not match:
                return {
                    "reply": (
                        "Sorry, I couldn't find that dish. "
                        "Please mention the dish ID from "
                        "the restaurant menu."
                    ),
                    "mcp_used": True,
                    "tool": "get_menu"
                }

            result = await call_mcp_tool(
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": quantity
                }
            )

            return {
                "reply": (
                    f"Added {quantity} item(s) to your cart.\n\n"
                    f"Dish ID: {dish_id}\n\n"
                    f"{json.dumps(result, indent=2)}"
                ),
                "mcp_used": True,
                "tool": "add_to_cart"
            }

        # 7. Restaurant search and menu
        restaurants = await call_mcp_tool(
            "search_restaurants", {}
        )

        mcp_context = (
            "MCP restaurant data:\n"
            + json.dumps(
                restaurants,
                default=str
            )[:6000]
        )

        restaurant_id = re.search(
            r"\bR\d{3,}\b",
            message.upper()
        )

        if restaurant_id:

            menu = await call_mcp_tool(
                "get_menu",
                {
                    "restaurant_id": restaurant_id.group()
                }
            )

            mcp_context += (
                "\nMCP menu data:\n"
                + json.dumps(
                    menu,
                    default=str
                )[:16000]
            )

        reply = ask_ai(
            message,
            mcp_context
        )

        return {
            "reply": reply,
            "mcp_used": True,
            "tool": (
                "get_menu"
                if restaurant_id
                else "search_restaurants"
            )
        }

    except Exception as e:

        print("MCP / AI ERROR:", e)

        return {
            "reply": (
                "Sorry, I couldn't complete that request. "
                "Please try again."
            ),
            "mcp_used": False,
            "error": str(e)
        }