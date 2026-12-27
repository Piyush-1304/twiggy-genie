"""Shared tool definitions and MCP bridge invoking the exact same 8 MCP tool handlers."""

from typing import Any

from app.mcp_server.tools import dispatch_mcp_tool

# Canonical JSON Schema specifications for the 8 MCP tools (used by Gemini & other LLM providers)
TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "search_restaurants",
        "description": (
            "Search open and closed restaurants across the 6 Twiggy cities with backend-enforced "
            "dietary, allergen, budget, rating, ETA, and keyword filtering."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune)."},
                "cuisine": {"type": "string", "description": "Cuisine filter, e.g. South Indian, Chinese, Biryani, Desserts."},
                "diet": {"type": "string", "enum": ["veg", "jain", "eggetarian", "nonveg"]},
                "budget": {"type": "number", "description": "Maximum dish price in INR."},
                "allergens": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Additional allergens to exclude (dairy, gluten, soy, peanut, tree_nut, egg, shellfish).",
                },
                "minimum_rating": {"type": "number", "description": "Minimum restaurant rating (0 to 5)."},
                "maximum_eta": {"type": "integer", "description": "Maximum estimated delivery time in minutes."},
                "min_spice": {"type": "integer", "description": "Minimum spice level (0=mild to 5=extra spicy)."},
                "max_spice": {"type": "integer", "description": "Maximum spice level (0=mild to 5=extra spicy)."},
                "price_band": {"type": "integer", "description": "Maximum restaurant price band (1=budget to 4=fine dining)."},
                "query": {"type": "string", "description": "Optional dish or restaurant name keyword search."},
            },
        },
    },
    {
        "name": "get_menu",
        "description": "Retrieve full restaurant details and menu items annotated with diet/allergen compatibility.",
        "parameters": {
            "type": "object",
            "properties": {
                "restaurant_id": {"type": "string", "description": "Exact restaurant ID, e.g. R001."},
            },
            "required": ["restaurant_id"],
        },
    },
    {
        "name": "add_to_cart",
        "description": (
            "Add a dish to the authenticated user's cart or update its quantity. "
            "Validates restaurant open status, dietary rules, allergens, and single-restaurant cart rules."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "dish_id": {"type": "string", "description": "Exact dish ID, e.g. D0001."},
                "quantity": {"type": "integer", "description": "Positive quantity to add or set (1 to 50)."},
                "mode": {
                    "type": "string",
                    "enum": ["increment", "set"],
                    "description": "Use 'increment' to add quantity, 'set' to set exact quantity (e.g. 'make it two').",
                },
                "clear_previous_restaurant": {
                    "type": "boolean",
                    "description": "Set true ONLY when user wants to switch restaurants and replace the existing cart.",
                },
            },
            "required": ["dish_id", "quantity"],
        },
    },
    {
        "name": "view_cart",
        "description": "View the authenticated user's current cart items, prices, subtotal, total, and ETA.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "preview_order",
        "description": (
            "Validate cart safety and generate an order preview with a unique single-use confirmation_id "
            "and expiry. Does NOT place the order."
        ),
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "place_order",
        "description": (
            "Place the order atomically using a valid, unexpired confirmation_id from preview_order. "
            "ONLY call after explicit user confirmation."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "confirmation_id": {"type": "string", "description": "Confirmation ID returned by preview_order."},
                "confirm_high_value": {
                    "type": "boolean",
                    "description": "Must be true ONLY after explicit second confirmation for orders exceeding ₹2,000.",
                },
            },
            "required": ["confirmation_id"],
        },
    },
    {
        "name": "track_order",
        "description": "Retrieve the authenticated user's order details and current lifecycle status.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Exact order ID, e.g. ORD-XXXXXX."},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "cancel_order",
        "description": "Cancel an eligible order (PLACED or ACCEPTED) belonging to the authenticated user.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Exact order ID to cancel."},
            },
            "required": ["order_id"],
        },
    },
]


def execute_tool_for_user(tool_name: str, *, user_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return dispatch_mcp_tool(tool_name, user_id=user_id, arguments=arguments)
