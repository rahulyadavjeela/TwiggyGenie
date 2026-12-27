"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

type Tab = "chat" | "discover" | "orders" | "profile";

interface UserProfile {
  id: string;
  email: string;
  name: string;
  city: string;
  address: string;
  diet: string;
  allergens: string[];
  budget: number;
}

interface CartItem {
  dish_id: string;
  name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  veg_type: string;
  spice_level: number;
}

interface CartState {
  items: CartItem[];
  restaurant_id: string | null;
  restaurant_name: string | null;
  subtotal: number;
  delivery_fee: number;
  total_amount: number;
  eta_minutes: number;
  budget: number;
  budget_exceeded: boolean;
}

interface ToolCallLog {
  tool: string;
  args: Record<string, unknown>;
  result: string;
}

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  toolCalls?: ToolCallLog[];
  latencyMs?: number;
}

export default function TwiggyGenieDashboard() {
  const [token, setToken] = useState<string>("demo-token-veg");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [activeTab, setActiveTab] = useState<Tab>("chat");

  // Chat state
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Hi! I'm **Twiggy Genie**, your AI Food Ordering Assistant. Tell me what you're craving, your budget, spice preference, or delivery time — I'll respect your diet & allergen guardrails automatically.",
    },
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [toolLogs, setToolLogs] = useState<ToolCallLog[]>([]);

  // Commerce state
  const [cart, setCart] = useState<CartState | null>(null);
  const [preview, setPreview] = useState<any>(null);
  const [restaurants, setRestaurants] = useState<any[]>([]);
  const [selectedRest, setSelectedRest] = useState<any>(null);
  const [menuDishes, setMenuDishes] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [cuisineFilter, setCuisineFilter] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Auth modal state
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");

  const loadAll = async (tok: string) => {
    try {
      const [prof, c, rests, ords] = await Promise.all([
        apiFetch<UserProfile>("/api/profile", {}, tok),
        apiFetch<CartState>("/api/cart", {}, tok),
        apiFetch<{ restaurants: any[] }>("/api/restaurants?limit=18", {}, tok),
        apiFetch<{ orders: any[] }>("/api/orders", {}, tok),
      ]);
      setUser(prof);
      setCart(c);
      setRestaurants(rests.restaurants);
      setOrders(ords.orders);
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  useEffect(() => {
    loadAll(token);
  }, [token]);

  const sendChat = async (textOverride?: string) => {
    const msg = (textOverride ?? chatInput).trim();
    if (!msg || chatLoading) return;
    if (!textOverride) setChatInput("");
    setMessages((prev) => [...prev, { role: "user", text: msg }]);
    setChatLoading(true);
    try {
      const res = await apiFetch<any>(
        "/api/chat",
        { method: "POST", body: JSON.stringify({ message: msg }) },
        token
      );
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.reply,
          toolCalls: res.tool_calls,
          latencyMs: res.latency_ms,
        },
      ]);
      if (res.tool_calls?.length) {
        setToolLogs((prev) => [...res.tool_calls, ...prev].slice(0, 30));
      }
      if (res.cart) setCart(res.cart);
      if (res.preview) setPreview(res.preview);
      if (res.order) {
        setPreview(null);
        const ords = await apiFetch<{ orders: any[] }>("/api/orders", {}, token);
        setOrders(ords.orders);
      }
    } catch (e: any) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: `Error: ${e.message}` },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  const openMenu = async (rest: any) => {
    setSelectedRest(rest);
    try {
      const res = await apiFetch<any>(
        `/api/restaurants/${rest.id}/menu`,
        {},
        token
      );
      setMenuDishes(res.dishes);
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const addToCart = async (dishId: string) => {
    setStatusMsg(null);
    try {
      const c = await apiFetch<CartState>(
        "/api/cart/items",
        { method: "POST", body: JSON.stringify({ dish_id: dishId, quantity: 1 }) },
        token
      );
      setCart(c);
      setPreview(null);
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const updateQty = async (dishId: string, qty: number) => {
    try {
      const c = await apiFetch<CartState>(
        "/api/cart/items",
        { method: "PUT", body: JSON.stringify({ dish_id: dishId, quantity: qty }) },
        token
      );
      setCart(c);
      setPreview(null);
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const handlePreviewOrder = async () => {
    try {
      const p = await apiFetch<any>("/api/orders/preview", { method: "POST" }, token);
      setPreview(p);
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const handlePlaceOrder = async () => {
    if (!preview?.confirmation_id) return;
    try {
      const ord = await apiFetch<any>(
        "/api/orders",
        {
          method: "POST",
          body: JSON.stringify({
            confirmation_id: preview.confirmation_id,
            high_value_confirmed: true,
          }),
        },
        token
      );
      setPreview(null);
      setCart(await apiFetch<CartState>("/api/cart", {}, token));
      setOrders((prev) => [ord, ...prev]);
      setActiveTab("orders");
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const handleCancelOrder = async (orderId: string) => {
    try {
      await apiFetch(`/api/orders/${orderId}/cancel`, { method: "POST" }, token);
      const ords = await apiFetch<{ orders: any[] }>("/api/orders", {}, token);
      setOrders(ords.orders);
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const endpoint = authMode === "login" ? "/api/auth/login" : "/api/auth/register";
      const res = await apiFetch<any>(endpoint, {
        method: "POST",
        body: JSON.stringify({ email: authEmail, password: authPassword }),
      });
      setToken(res.token);
      setStatusMsg(`Signed in as ${res.user.email}`);
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const stages = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

  return (
    <div className="min-h-screen bg-[#080c17] text-white flex flex-col md:flex-row font-sans">
      {/* Sidebar */}
      <aside className="w-full md:w-64 bg-[#0d1324] border-r border-violet-900/40 p-5 flex flex-col justify-between">
        <div>
          <div className="mb-8">
            <div className="inline-block px-2.5 py-1 rounded-full bg-gradient-to-r from-violet-600 to-fuchsia-600 text-[10px] font-bold tracking-widest uppercase mb-2">
              AI Food Assistant
            </div>
            <h1 className="text-2xl font-extrabold tracking-tight bg-gradient-to-r from-white via-violet-200 to-purple-400 bg-clip-text text-transparent">
              TWIGGY GENIE
            </h1>
            <p className="text-xs text-slate-400 mt-1">Your AI Food Ordering Assistant</p>
          </div>

          <nav className="space-y-1.5">
            {(
              [
                ["chat", "Genie Chat"],
                ["discover", "Discover & Menus"],
                ["orders", `Orders (${orders.length})`],
                ["profile", "Profile & Guardrails"],
              ] as [Tab, string][]
            ).map(([id, label]) => (
              <button
                key={id}
                onClick={() => setActiveTab(id)}
                className={`w-full text-left px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                  activeTab === id
                    ? "bg-gradient-to-r from-violet-600 to-purple-600 text-white shadow-lg shadow-violet-900/40"
                    : "text-slate-300 hover:bg-slate-800/60"
                }`}
              >
                {label}
              </button>
            ))}
          </nav>

          {/* Demo User Switcher */}
          <div className="mt-8 pt-5 border-t border-slate-800">
            <p className="text-[11px] uppercase tracking-wider text-slate-400 mb-2">
              Demo Profiles
            </p>
            <div className="space-y-1.5">
              {[
                ["demo-token-veg", "Aarav (Veg • No Peanut)"],
                ["demo-token-jain", "Diya (Jain • Mumbai)"],
                ["demo-token-nonveg", "Rohan (Non-Veg • Hyd)"],
              ].map(([tok, label]) => (
                <button
                  key={tok}
                  onClick={() => setToken(tok)}
                  className={`w-full text-left px-3 py-1.5 rounded-lg text-xs transition ${
                    token === tok
                      ? "bg-violet-500/20 border border-violet-500/50 text-violet-200"
                      : "bg-slate-900/60 text-slate-400 hover:text-white"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {user && (
          <div className="mt-6 p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-xs">
            <div className="font-semibold text-violet-200">{user.name}</div>
            <div className="text-slate-400 mt-0.5">
              {user.city} • {user.diet.toUpperCase()} • ₹{user.budget}
            </div>
            <div className="text-slate-500 mt-0.5">
              Allergens: {user.allergens.length ? user.allergens.join(", ") : "None"}
            </div>
          </div>
        )}
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-4 md:p-6 grid grid-cols-1 lg:grid-cols-12 gap-5 overflow-y-auto">
        {statusMsg && (
          <div className="lg:col-span-12 bg-amber-500/15 border border-amber-500/40 text-amber-200 px-4 py-2.5 rounded-xl text-sm flex justify-between items-center">
            <span>{statusMsg}</span>
            <button onClick={() => setStatusMsg(null)} className="text-xs underline">
              Dismiss
            </button>
          </div>
        )}

        {/* Left / Center Primary Panel */}
        <section className="lg:col-span-8 flex flex-col gap-5">
          {activeTab === "chat" && (
            <div className="bg-[#0d1324] border border-violet-900/40 rounded-2xl p-5 flex flex-col h-[75vh]">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-lg font-bold">Genie AI Concierge</h2>
                  <p className="text-xs text-slate-400">
                    Natural language ordering with strict allergen, diet & confirmation guardrails
                  </p>
                </div>
                <span className="px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-300 text-xs border border-emerald-500/30">
                  MCP + Guardrails Active
                </span>
              </div>

              {/* Quick Prompts */}
              <div className="flex flex-wrap gap-2 mb-4">
                {[
                  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian",
                  "Make it two",
                  "Show my order status",
                ].map((q) => (
                  <button
                    key={q}
                    onClick={() => sendChat(q)}
                    className="text-xs px-3 py-1.5 rounded-full bg-violet-950/70 hover:bg-violet-800/60 border border-violet-700/40 text-violet-200 transition"
                  >
                    {q}
                  </button>
                ))}
              </div>

              {/* Messages */}
              <div className="flex-1 overflow-y-auto space-y-3 pr-1">
                {messages.map((m, idx) => (
                  <div
                    key={idx}
                    className={`p-3.5 rounded-2xl max-w-[88%] text-sm leading-relaxed ${
                      m.role === "user"
                        ? "ml-auto bg-gradient-to-r from-violet-600 to-purple-600 text-white"
                        : "bg-slate-900/90 border border-slate-800 text-slate-100"
                    }`}
                  >
                    <div className="whitespace-pre-wrap">{m.text}</div>
                    {m.latencyMs !== undefined && (
                      <div className="text-[10px] text-slate-400 mt-1.5">
                        {m.toolCalls?.length || 0} tool calls • {m.latencyMs} ms
                      </div>
                    )}
                  </div>
                ))}
                {chatLoading && (
                  <div className="p-3 rounded-2xl bg-slate-900/70 border border-slate-800 text-xs text-violet-300 animate-pulse w-48">
                    Genie is checking menus...
                  </div>
                )}
              </div>

              {/* Input */}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  sendChat();
                }}
                className="mt-4 flex gap-2"
              >
                <input
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  placeholder="Ask Genie: e.g. 'Spicy South Indian under ₹300' or 'yes'..."
                  className="flex-1 bg-slate-900 border border-slate-700 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-violet-500"
                />
                <button
                  type="submit"
                  disabled={chatLoading}
                  className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-fuchsia-600 font-semibold text-sm hover:opacity-90 disabled:opacity-50"
                >
                  Send
                </button>
              </form>
            </div>
          )}

          {activeTab === "discover" && (
            <div className="bg-[#0d1324] border border-violet-900/40 rounded-2xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-bold">
                  Restaurants in {user?.city || "Bengaluru"}
                </h2>
                <input
                  value={cuisineFilter}
                  onChange={(e) => setCuisineFilter(e.target.value)}
                  placeholder="Filter by cuisine or name..."
                  className="bg-slate-900 border border-slate-700 rounded-xl px-3 py-1.5 text-sm"
                />
              </div>

              {selectedRest ? (
                <div>
                  <button
                    onClick={() => setSelectedRest(null)}
                    className="text-xs text-violet-300 underline mb-3"
                  >
                    ← Back to all restaurants
                  </button>
                  <h3 className="text-base font-bold mb-3">
                    {selectedRest.name} — Menu ({selectedRest.cuisine})
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {menuDishes.map((d) => (
                      <div
                        key={d.id}
                        className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800 flex flex-col justify-between"
                      >
                        <div>
                          <div className="flex justify-between items-start">
                            <span className="font-semibold text-sm">{d.name}</span>
                            <span className="text-sm font-bold text-violet-300">
                              ₹{d.price}
                            </span>
                          </div>
                          <div className="text-xs text-slate-400 mt-1">
                            {d.veg_type.toUpperCase()} • Spice {d.spice_level}/5 • ETA{" "}
                            {d.eta_minutes}m • ★ {d.rating}
                          </div>
                          {d.allergens.length > 0 && (
                            <div className="text-[11px] text-amber-300 mt-1">
                              Allergens: {d.allergens.join(", ")}
                            </div>
                          )}
                        </div>
                        <button
                          onClick={() => addToCart(d.id)}
                          disabled={!d.is_safe_for_user}
                          className={`mt-3 w-full py-1.5 rounded-lg text-xs font-semibold ${
                            d.is_safe_for_user
                              ? "bg-violet-600 hover:bg-violet-500 text-white"
                              : "bg-slate-800 text-slate-500 cursor-not-allowed"
                          }`}
                        >
                          {d.is_safe_for_user ? "Add to Cart" : "Blocked by Guardrail"}
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {restaurants
                    .filter(
                      (r) =>
                        !cuisineFilter ||
                        r.name.toLowerCase().includes(cuisineFilter.toLowerCase()) ||
                        r.cuisine.toLowerCase().includes(cuisineFilter.toLowerCase())
                    )
                    .map((r) => (
                      <div
                        key={r.id}
                        onClick={() => openMenu(r)}
                        className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-violet-500/60 cursor-pointer transition"
                      >
                        <div className="flex justify-between items-center">
                          <span className="font-bold text-sm">{r.name}</span>
                          <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300">
                            ★ {r.rating}
                          </span>
                        </div>
                        <div className="text-xs text-violet-300 mt-1">{r.cuisine}</div>
                        <div className="text-xs text-slate-400 mt-1">
                          {r.distance_km} km • ~{r.estimated_travel_minutes}m travel •{" "}
                          {r.open_hours}
                        </div>
                      </div>
                    ))}
                </div>
              )}
            </div>
          )}

          {activeTab === "orders" && (
            <div className="bg-[#0d1324] border border-violet-900/40 rounded-2xl p-5 space-y-4">
              <div className="flex justify-between items-center">
                <h2 className="text-lg font-bold">Order Tracking</h2>
                <button
                  onClick={() => loadAll(token)}
                  className="text-xs px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700"
                >
                  Refresh Status
                </button>
              </div>
              {orders.length === 0 ? (
                <p className="text-sm text-slate-400">No orders placed yet.</p>
              ) : (
                <div className="space-y-4">
                  {orders.map((o) => {
                    const idx = stages.indexOf(o.status);
                    return (
                      <div
                        key={o.order_id}
                        className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-3"
                      >
                        <div className="flex justify-between items-center">
                          <div>
                            <span className="font-bold text-sm">{o.order_id}</span>
                            <span className="text-xs text-slate-400 ml-2">
                              {o.restaurant_name}
                            </span>
                          </div>
                          <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-violet-500/20 text-violet-200">
                            {o.status}
                          </span>
                        </div>
                        {o.status !== "CANCELLED" && (
                          <div className="grid grid-cols-5 gap-1.5">
                            {stages.map((s, i) => (
                              <div
                                key={s}
                                className={`h-1.5 rounded-full ${
                                  i <= idx ? "bg-violet-500" : "bg-slate-800"
                                }`}
                                title={s}
                              />
                            ))}
                          </div>
                        )}
                        <div className="flex justify-between items-center text-xs text-slate-400">
                          <span>
                            Total: ₹{o.total_amount} • ETA {o.eta_minutes} mins
                          </span>
                          {o.status !== "CANCELLED" && o.status !== "DELIVERED" && (
                            <button
                              onClick={() => handleCancelOrder(o.order_id)}
                              className="text-rose-400 hover:underline"
                            >
                              Cancel Order
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {activeTab === "profile" && (
            <div className="bg-[#0d1324] border border-violet-900/40 rounded-2xl p-5 space-y-6">
              <h2 className="text-lg font-bold">Account & Guardrails</h2>
              <form onSubmit={handleAuth} className="space-y-3 max-w-md">
                <div className="flex gap-2 text-xs">
                  <button
                    type="button"
                    onClick={() => setAuthMode("login")}
                    className={`px-3 py-1 rounded-lg ${
                      authMode === "login" ? "bg-violet-600" : "bg-slate-800"
                    }`}
                  >
                    Login
                  </button>
                  <button
                    type="button"
                    onClick={() => setAuthMode("register")}
                    className={`px-3 py-1 rounded-lg ${
                      authMode === "register" ? "bg-violet-600" : "bg-slate-800"
                    }`}
                  >
                    Register
                  </button>
                </div>
                <input
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder="Email"
                  className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm"
                />
                <input
                  type="password"
                  required
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                  placeholder="Password"
                  className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-violet-600 text-sm font-semibold"
                >
                  {authMode === "login" ? "Sign In" : "Create Account"}
                </button>
              </form>
            </div>
          )}
        </section>

        {/* Right Panel: Live Cart + Tool-Call Activity Log */}
        <aside className="lg:col-span-4 flex flex-col gap-5">
          {/* Live Cart */}
          <div className="bg-[#0d1324] border border-violet-900/40 rounded-2xl p-5">
            <h3 className="text-base font-bold mb-3">Live Cart</h3>
            {!cart || cart.items.length === 0 ? (
              <p className="text-xs text-slate-400">Your cart is empty.</p>
            ) : (
              <div className="space-y-3">
                <div className="text-xs text-violet-300 font-semibold">
                  {cart.restaurant_name} • ETA {cart.eta_minutes} mins
                </div>
                {cart.items.map((item) => (
                  <div
                    key={item.dish_id}
                    className="flex justify-between items-center text-sm bg-slate-900/70 p-2.5 rounded-xl"
                  >
                    <div>
                      <div className="font-medium">{item.name}</div>
                      <div className="text-xs text-slate-400">₹{item.unit_price}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => updateQty(item.dish_id, item.quantity - 1)}
                        className="w-6 h-6 rounded bg-slate-800 text-xs"
                      >
                        -
                      </button>
                      <span className="text-xs font-bold">{item.quantity}</span>
                      <button
                        onClick={() => updateQty(item.dish_id, item.quantity + 1)}
                        className="w-6 h-6 rounded bg-slate-800 text-xs"
                      >
                        +
                      </button>
                    </div>
                  </div>
                ))}
                <div className="border-t border-slate-800 pt-3 text-xs space-y-1">
                  <div className="flex justify-between text-slate-400">
                    <span>Subtotal</span>
                    <span>₹{cart.subtotal}</span>
                  </div>
                  <div className="flex justify-between text-slate-400">
                    <span>Delivery Fee</span>
                    <span>₹{cart.delivery_fee}</span>
                  </div>
                  <div className="flex justify-between text-sm font-bold text-white pt-1">
                    <span>Total</span>
                    <span>₹{cart.total_amount}</span>
                  </div>
                </div>
                {cart.budget_exceeded && (
                  <div className="text-xs text-amber-300 bg-amber-500/10 p-2 rounded-lg">
                    ⚠️ Exceeds your ₹{cart.budget} budget.
                  </div>
                )}
                {!preview ? (
                  <button
                    onClick={handlePreviewOrder}
                    className="w-full py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-sm font-semibold"
                  >
                    Preview Order
                  </button>
                ) : (
                  <button
                    onClick={handlePlaceOrder}
                    className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-500 text-slate-950 text-sm font-bold"
                  >
                    Confirm & Place Order (₹{cart.total_amount})
                  </button>
                )}
              </div>
            )}
          </div>

          {/* Visible Tool-Call Activity Log */}
          <div className="bg-[#0d1324] border border-violet-900/40 rounded-2xl p-5 flex-1">
            <h3 className="text-base font-bold mb-3">Tool-Call Activity Log</h3>
            {toolLogs.length === 0 ? (
              <p className="text-xs text-slate-400">
                Send a message to Genie to inspect live MCP/Commerce tool calls.
              </p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {toolLogs.map((t, i) => (
                  <div
                    key={i}
                    className="p-2.5 rounded-xl bg-slate-900/80 border border-slate-800 text-xs"
                  >
                    <div className="font-mono text-violet-300 font-semibold">
                      {t.tool}()
                    </div>
                    <div className="text-slate-400 mt-0.5">{t.result}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </aside>
      </main>
    </div>
  );
}
