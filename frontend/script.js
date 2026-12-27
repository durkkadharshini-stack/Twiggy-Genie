const API = "http://127.0.0.1:8004";
const AI_API = "http://127.0.0.1:8004";
const USER_ID = 1;

let pendingOrder = false;

// =============================
// CHAT MESSAGE
// =============================

function addMessage(message, sender = "bot") {
    const chat = document.getElementById("chat");

    const div = document.createElement("div");
    div.className = `message ${sender}`;

    div.innerText = String(message)
        .replace(/\*\*/g, "")
        .replace(/##/g, "");

    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
}

// =============================
// API REQUEST
// =============================

async function requestAPI(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : "Something went wrong"
        );
    }

    return data;
}

// =============================
// SEARCH RESTAURANTS
// =============================

async function getRestaurants() {
    try {
        const data = await requestAPI(
            `${API}/restaurants`
        );

        const restaurants = Array.isArray(data)
            ? data
            : data.restaurants || [];

        if (restaurants.length === 0) {
            addMessage("No restaurants found.");
            return;
        }

        let text = "🍴 Available Restaurants\n\n";

        restaurants.slice(0, 10).forEach((r, index) => {
            text += `${index + 1}. ${r.name}\n`;
            text += `ID: ${r.id}\n`;

            if (r.city) {
                text += `City: ${r.city}\n`;
            }

            if (r.cuisine) {
                text += `Cuisine: ${r.cuisine}\n`;
            }

            text += "\n";
        });

        text += "Type a restaurant ID like R001 to view its menu.";

        addMessage(text);

    } catch (error) {
        addMessage("Unable to load restaurants.");
    }
}

// =============================
// GET RESTAURANT MENU
// =============================

async function getMenu(restaurantId) {
    try {
        const data = await requestAPI(
            `${API}/menu/${restaurantId}`
        );

        const dishes = Array.isArray(data)
            ? data
            : data.dishes || data.menu || [];

        if (dishes.length === 0) {
            addMessage("No dishes found.");
            return;
        }

        let text = `📋 Menu - ${restaurantId}\n\n`;

        dishes.forEach((dish) => {
            text += `${dish.name} - ₹${dish.price}\n`;
            text += `Dish ID: ${dish.id}\n`;

            if (dish.veg_type) {
                text += `Type: ${dish.veg_type}\n`;
            }

            text += "\n";
        });

        text += "To add an item, type:\nadd D0001";

        addMessage(text);

    } catch (error) {
        addMessage("Unable to load menu.");
    }
}

// =============================
// UPDATE LIVE CART
// =============================

function updateCart(data) {
    const cartItems = document.getElementById("cartItems");
    const total = document.getElementById("total");

    if (!cartItems || !total) {
        return;
    }

    const items = Object.values(data.cart || {});

    cartItems.innerHTML = "";

    if (items.length === 0) {
        cartItems.innerText = "Your cart is empty";
    } else {
        items.forEach((item) => {
            const div = document.createElement("div");

            div.innerText =
                `${item.name} × ${item.quantity} - ₹${item.price * item.quantity}`;

            cartItems.appendChild(div);
        });
    }

    total.innerText = `₹${data.total || 0}`;
}

// =============================
// VIEW CART
// =============================

async function getCart(showMessage = true) {
    try {
        const data = await requestAPI(
            `${API}/cart/${USER_ID}`
        );

        updateCart(data);

        if (!showMessage) {
            return;
        }

        const items = Object.values(data.cart || {});

        if (items.length === 0) {
            addMessage("🛒 Your cart is empty.");
            return;
        }

        let text = "🛒 Your Cart\n\n";

        items.forEach((item) => {
            text += `${item.name}\n`;
            text += `Quantity: ${item.quantity}\n`;
            text += `Price: ₹${item.price * item.quantity}\n\n`;
        });

        text += `Total: ₹${data.total}`;
        text += "\n\nType order to continue.";

        addMessage(text);

    } catch (error) {
        if (showMessage) {
            addMessage("Unable to load cart.");
        }
    }
}

// =============================
// ADD TO CART
// =============================

async function addToCart(dishId, quantity = 1) {
    try {
        const data = await requestAPI(
            `${API}/cart/add`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    user_id: USER_ID,
                    dish_id: dishId,
                    quantity: quantity
                })
            }
        );

        pendingOrder = false;

        addMessage(
            `✅ Item added to cart!\nDish ID: ${dishId}\nQuantity: ${quantity}`
        );

        await getCart(false);

    } catch (error) {
        addMessage(
            `Unable to add item: ${error.message}`
        );
    }
}

// =============================
// ORDER PREVIEW
// =============================

async function previewOrder() {
    try {
        const data = await requestAPI(
            `${API}/order/preview/${USER_ID}`
        );

        const items = Object.values(data.cart || {});

        if (items.length === 0) {
            pendingOrder = false;
            addMessage("Your cart is empty. Add food first.");
            return;
        }

        let text = "📦 Order Preview\n\n";

        items.forEach((item) => {
            text += `${item.name}\n`;
            text += `Quantity: ${item.quantity}\n`;
            text += `Amount: ₹${item.price * item.quantity}\n\n`;
        });

        text += `Total Amount: ₹${data.total}\n\n`;
        text += "Please confirm before placing order.\n\n";
        text += "Type confirm to place order.\n";
        text += "Type cancel to cancel.";

        pendingOrder = true;

        addMessage(text);

    } catch (error) {
        addMessage(
            `Order preview failed: ${error.message}`
        );
    }
}

// =============================
// PLACE ORDER
// =============================

async function placeOrder() {
    if (!pendingOrder) {
        addMessage("Please preview your order first. Type order.");
        return;
    }

    try {
        const data = await requestAPI(
            `${API}/order/place`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    user_id: USER_ID,
                    confirmed: true
                })
            }
        );

        pendingOrder = false;

        const orderId =
            data.order_id ??
            data.id ??
            data.order?.order_id ??
            data.order?.id ??
            "Unknown";

        const status =
            data.status ??
            data.order?.status ??
            "placed";

        let text = "🎉 Order placed successfully!\n\n";
        text += `Order ID: ${orderId}\n`;
        text += `Status: ${status}\n\n`;
        text += `Type track ${orderId} to track your order.`;

        addMessage(text);

        await getCart(false);

    } catch (error) {
        addMessage(
            `Order failed: ${error.message}`
        );
    }
}

// =============================
// TRACK ORDER
// =============================

async function trackOrder(orderId) {
    try {
        const data = await requestAPI(
            `${API}/order/track/${orderId}`
        );

        const order = data.order || data;

        let text = "📍 Order Tracking\n\n";

        text += `Order ID: ${order.order_id ?? order.id ?? orderId}\n`;
        text += `Status: ${order.status ?? "Unknown"}\n`;

        if (order.total !== undefined) {
            text += `Total: ₹${order.total}\n`;
        }

        addMessage(text);

    } catch (error) {
        addMessage(
            `Unable to track order: ${error.message}`
        );
    }
}

// =============================
// CANCEL ORDER
// =============================

async function cancelOrder(orderId) {
    try {
        const data = await requestAPI(
            `${API}/order/cancel/${orderId}`,
            {
                method: "POST"
            }
        );

        let text = "❌ Order cancelled successfully!\n\n";

        text += `Order ID: ${data.order_id ?? orderId}\n`;
        text += `Status: ${data.status ?? "cancelled"}`;

        addMessage(text);

        await getCart(false);

    } catch (error) {
        addMessage(
            `Unable to cancel order: ${error.message}`
        );
    }
}

// =============================
// GEMINI AI + MCP
// =============================

async function askAI(message) {
    const chat = document.getElementById("chat");

    const thinking = document.createElement("div");

    thinking.className = "message bot";
    thinking.innerText = "🤖 Twiggy Genie is thinking...";

    chat.appendChild(thinking);
    chat.scrollTop = chat.scrollHeight;

    try {
        const data = await requestAPI(
            `${AI_API}/ai/chat`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    message: message
                })
            }
        );

        thinking.remove();

        addMessage(
            data.reply || "Sorry, I couldn't generate a response."
        );

        console.log("MCP Used:", data.mcp_used);

    } catch (error) {
        thinking.remove();

        addMessage(
            "AI connection failed. Please check whether the AI backend is running on port 8004."
        );

        console.error(error);
    }
}

// =============================
// SEND MESSAGE
// =============================

async function sendMessage() {
    const input = document.getElementById("userInput");

    const message = input.value.trim();

    if (!message) {
        return;
    }

    input.value = "";

    addMessage(message, "user");

    const lower = message.toLowerCase();

    // Restaurant list
    if (
        lower === "restaurants" ||
        lower === "show restaurants" ||
        lower === "restaurant list"
    ) {
        await getRestaurants();
        return;
    }

    // Direct menu
    if (/^r\d+$/i.test(message)) {
        await getMenu(message.toUpperCase());
        return;
    }

    // Add dish
    const addMatch = message.match(
        /^add\s+(d\d+)(?:\s+(\d+))?$/i
    );

    if (addMatch) {
        const dishId = addMatch[1].toUpperCase();
        const quantity = Number(addMatch[2] || 1);

        if (quantity < 1) {
            addMessage("Quantity must be at least 1.");
            return;
        }

        await addToCart(dishId, quantity);
        return;
    }

    // View cart
    if (
        lower === "cart" ||
        lower === "show cart" ||
        lower === "show my cart" ||
        lower === "my cart"
    ) {
        await getCart();
        return;
    }

    // Order preview
    if (
        lower === "order" ||
        lower === "place order" ||
        lower === "checkout" ||
        lower === "preview order"
    ) {
        await previewOrder();
        return;
    }

    // Confirm order
    if (
        lower === "confirm" ||
        lower === "confirm order" ||
        lower === "yes"
    ) {
        await placeOrder();
        return;
    }

    // Track order
    const trackMatch = lower.match(
        /^track(?:\s+order)?\s+(\d+)$/
    );

    if (trackMatch) {
        await trackOrder(trackMatch[1]);
        return;
    }

    // Cancel placed order
    const cancelMatch = lower.match(
        /^cancel(?:\s+order)?\s+(\d+)$/
    );

    if (cancelMatch) {
        await cancelOrder(cancelMatch[1]);
        return;
    }

    // Cancel pending order
    if (
        lower === "cancel" ||
        lower === "cancel order" ||
        lower === "no"
    ) {
        if (pendingOrder) {
            pendingOrder = false;

            addMessage(
                "Order confirmation cancelled. Your cart is still available."
            );
        } else {
            addMessage(
                "No pending order. To cancel a placed order, type cancel 1."
            );
        }

        return;
    }

    // Everything else goes to Gemini AI + MCP
    await askAI(message);
}

// =============================
// QUICK BUTTONS
// =============================

function quickMessage(message) {
    const input = document.getElementById("userInput");

    input.value = message;

    sendMessage();
}

// =============================
// NEW CHAT
// =============================

function newChat() {
    const chat = document.getElementById("chat");

    chat.innerHTML = "";

    pendingOrder = false;

    addMessage(
        "👋 Welcome to Twiggy Genie!\n\nI can help you discover restaurants, find delicious food, manage your cart and place orders."
    );

    getCart(false);
}

// =============================
// INITIAL LOAD
// =============================

getCart(false);