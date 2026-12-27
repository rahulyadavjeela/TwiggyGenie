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
  status?: "ok" | "error";
}

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  toolCalls?: ToolCallLog[];
  latencyMs?: number;
}

const ALLERGEN_OPTIONS = [
  "peanut",
  "tree_nut",
  "shellfish",
  "dairy",
  "gluten",
  "soy",
  "egg",
];

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function TwiggyGenieDashboard() {
  const [token, setToken] = useState<string>("demo-token-veg");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [activeTab, setActiveTab] = useState<Tab>("chat");

  // Chat state
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Hi! I'm Twiggy Genie, your AI Food Ordering Assistant. Tell me what you're craving, your budget, spice preference, or delivery time — I'll respect your diet & allergen guardrails automatically.",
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
  const [onlySafeMenu, setOnlySafeMenu] = useState(false);
  const [orders, setOrders] = useState<any[]>([]);
  const [orderFilter, setOrderFilter] = useState<"all" | "active" | "delivered" | "cancelled">("all");
  const [lastPlacedOrder, setLastPlacedOrder] = useState<any>(null);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [cuisineFilter, setCuisineFilter] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [highValueAck, setHighValueAck] = useState(false);

  // Auth form state
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authBusy, setAuthBusy] = useState(false);

  // Profile edit state
  const [editName, setEditName] = useState("");
  const [editCity, setEditCity] = useState("Bengaluru");
  const [editAddress, setEditAddress] = useState("");
  const [editDiet, setEditDiet] = useState("veg");
  const [editBudget, setEditBudget] = useState(500);
  const [editAllergens, setEditAllergens] = useState<string[]>([]);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("twiggy_token") : null;
    if (saved) setToken(saved);
  }, []);

  const switchSession = (newTok: string, clearLog = true) => {
    setToken(newTok);
    if (typeof window !== "undefined") {
      localStorage.setItem("twiggy_token", newTok);
    }
    setPreview(null);
    setHighValueAck(false);
    setStatusMsg(null);
    if (clearLog) {
      setToolLogs([]);
      setSelectedRest(null);
    }
  };

  const loadAll = async (tok: string) => {
    try {
      const [prof, c, rests, ords, notifs] = await Promise.all([
        apiFetch<UserProfile>("/api/profile", {}, tok),
        apiFetch<CartState>("/api/cart", {}, tok),
        apiFetch<{ restaurants: any[] }>("/api/restaurants?limit=24", {}, tok),
        apiFetch<{ orders: any[] }>("/api/orders", {}, tok),
        apiFetch<{ notifications: any[]; unread_count: number }>("/api/notifications", {}, tok).catch(() => ({ notifications: [], unread_count: 0 })),
      ]);
      setUser(prof);
      setEditName(prof.name);
      setEditCity(prof.city);
      setEditAddress(prof.address);
      setEditDiet(prof.diet);
      setEditBudget(prof.budget);
      setEditAllergens(prof.allergens);
      setCart(c);
      setRestaurants(rests.restaurants);
      setOrders(ords.orders);
      setNotifications(notifs.notifications);
      setUnreadCount(notifs.unread_count);
    } catch (e: any) {
      if (e.message?.toLowerCase().includes("token") && tok !== "demo-token-veg") {
        setStatusMsg("Your previous session expired after a server restart. Switched back to demo profile.");
        switchSession("demo-token-veg", true);
        return;
      }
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
        const tagged = res.tool_calls.map((t: ToolCallLog) => ({ ...t, status: "ok" as const }));
        setToolLogs((prev) => [...tagged, ...prev].slice(0, 30));
      }
      if (res.cart) {
        setCart(res.cart);
      } else {
        setCart(await apiFetch<CartState>("/api/cart", {}, token));
      }
      if (res.preview) {
        setPreview(res.preview);
        setHighValueAck(false);
      }
      if (res.order) {
        setPreview(null);
        setHighValueAck(false);
        setLastPlacedOrder(res.order);
        const ords = await apiFetch<{ orders: any[] }>("/api/orders", {}, token);
        setOrders(ords.orders);
      }
    } catch (e: any) {
      setToolLogs((prev) => [
        { tool: "agent_call", args: {}, result: e.message, status: "error" as const },
        ...prev,
      ].slice(0, 30));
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
        `/api/restaurants/${rest.id}/menu?filter_safe=${onlySafeMenu}`,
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
      setToolLogs((prev) => [
        { tool: "add_to_cart", args: { dish_id: dishId, quantity: 1 }, result: `total=₹${c.total_amount}`, status: "ok" as const },
        ...prev,
      ].slice(0, 30));
    } catch (e: any) {
      setStatusMsg(e.message);
      setToolLogs((prev) => [
        { tool: "add_to_cart", args: { dish_id: dishId }, result: e.message, status: "error" as const },
        ...prev,
      ].slice(0, 30));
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
    setStatusMsg(null);
    try {
      const p = await apiFetch<any>("/api/orders/preview", { method: "POST" }, token);
      setPreview(p);
      setHighValueAck(false);
    } catch (e: any) {
      setStatusMsg(e.message);
    }
  };

  const handlePlaceOrder = async () => {
    if (!preview?.confirmation_id) return;
    if (preview.requires_high_value_ack && !highValueAck) {
      setStatusMsg("Please check the high-value confirmation box for orders over ₹2,000.");
      return;
    }
    setStatusMsg(null);
    try {
      const ord = await apiFetch<any>(
        "/api/orders",
        {
          method: "POST",
          body: JSON.stringify({
            confirmation_id: preview.confirmation_id,
            high_value_confirmed: preview.requires_high_value_ack ? highValueAck : false,
          }),
        },
        token
      );
      setPreview(null);
      setHighValueAck(false);
      setLastPlacedOrder(ord);
      setCart(await apiFetch<CartState>("/api/cart", {}, token));
      setOrders((prev) => [ord, ...prev]);
      const notifs = await apiFetch<{ notifications: any[]; unread_count: number }>("/api/notifications", {}, token).catch(() => ({ notifications: [], unread_count: 0 }));
      setNotifications(notifs.notifications);
      setUnreadCount(notifs.unread_count);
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
    setAuthBusy(true);
    setStatusMsg(null);
    try {
      const endpoint = authMode === "login" ? "/api/auth/login" : "/api/auth/register";
      const payload =
        authMode === "login"
          ? { email: authEmail, password: authPassword }
          : {
              name: authName || "Twiggy User",
              email: authEmail,
              password: authPassword,
              city: editCity,
              diet: editDiet,
              allergens: editAllergens,
              budget: Number(editBudget) || 500,
            };
      const res = await apiFetch<any>(endpoint, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      switchSession(res.token, true);
      setStatusMsg(`Signed in as ${res.user.email}`);
      setAuthPassword("");
    } catch (err: any) {
      setStatusMsg(err.message);
    } finally {
      setAuthBusy(false);
    }
  };

  const handleUpdateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    try {
      const updated = await apiFetch<UserProfile>(
        "/api/profile",
        {
          method: "PUT",
          body: JSON.stringify({
            name: editName,
            city: editCity,
            address: editAddress,
            diet: editDiet,
            budget: Number(editBudget) || 500,
            allergens: editAllergens,
          }),
        },
        token
      );
      setUser(updated);
      setStatusMsg("Profile & dietary guardrails updated.");
      loadAll(token);
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const toggleAllergen = (a: string) => {
    setEditAllergens((prev) =>
      prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]
    );
  };

  const stages = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
  const totalCartItems = cart?.items?.reduce((s, i) => s + i.quantity, 0) || 0;

  return (
    <div className="min-h-screen bg-[#f8f5f2] text-[#1c1c1c] font-sans">
      {/* Top Swiggy-inspired Navigation Header */}
      <header className="sticky top-0 z-30 bg-white border-b border-orange-100 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 md:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#fc8019] to-[#ff5200] flex items-center justify-center text-white font-black text-lg shadow-sm">
              T
            </div>
            <div>
              <div className="text-lg font-extrabold tracking-tight leading-none text-[#1c1c1c]">
                Twiggy <span className="text-[#fc8019]">Genie</span>
              </div>
              <div className="text-[11px] text-neutral-500">
                {user ? `${user.city} • ${user.diet.toUpperCase()}` : "AI Food Ordering"}
              </div>
            </div>
          </div>

          <nav className="hidden md:flex items-center gap-1.5">
            {(
              [
                ["chat", "Genie AI"],
                ["discover", "Discover & Menus"],
                ["orders", `Orders${unreadCount > 0 ? ` (${unreadCount})` : orders.length ? ` (${orders.length})` : ""}`],
                ["profile", "Profile"],
              ] as [Tab, string][]
            ).map(([id, label]) => (
              <button
                key={id}
                onClick={() => setActiveTab(id)}
                className={`px-4 py-2 rounded-full text-sm font-semibold transition ${
                  activeTab === id
                    ? "bg-[#fc8019] text-white shadow-sm"
                    : "text-neutral-700 hover:bg-orange-50 hover:text-[#fc8019]"
                }`}
              >
                {label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-orange-50 border border-orange-200 text-xs font-semibold text-[#d95d00]">
              Cart: {totalCartItems} {totalCartItems === 1 ? "item" : "items"}
            </span>
          </div>
        </div>

        {/* Mobile Nav */}
        <div className="md:hidden flex border-t border-orange-100 bg-white overflow-x-auto">
          {(
            [
              ["chat", "Genie AI"],
              ["discover", "Discover"],
              ["orders", `Orders (${orders.length})`],
              ["profile", "Profile"],
            ] as [Tab, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`flex-1 py-2.5 text-xs font-semibold whitespace-nowrap px-3 ${
                activeTab === id
                  ? "text-[#fc8019] border-b-2 border-[#fc8019]"
                  : "text-neutral-500"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      {/* Main Content Grid */}
      <main className="max-w-7xl mx-auto p-4 md:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        {statusMsg && (
          <div className="lg:col-span-12 bg-amber-50 border border-amber-300 text-amber-900 px-4 py-3 rounded-2xl text-sm flex justify-between items-center shadow-sm">
            <span>{statusMsg}</span>
            <button onClick={() => setStatusMsg(null)} className="text-xs font-semibold underline ml-4">
              Dismiss
            </button>
          </div>
        )}

        {/* Left 8 columns */}
        <section className="lg:col-span-8 flex flex-col gap-5">
          {/* Welcome Strip + Demo Profile Switcher */}
          <div className="bg-white rounded-2xl p-4 border border-neutral-200/80 shadow-sm flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs font-semibold text-[#fc8019] uppercase tracking-wider">
                Active Safety Profile
              </div>
              <div className="text-base font-bold text-[#1c1c1c]">
                {user ? `${user.name} — ${user.city}` : "Loading profile..."}
              </div>
              <div className="text-xs text-neutral-500">
                {user
                  ? `${user.diet.toUpperCase()} • Budget ₹${user.budget} • Allergens: ${
                      user.allergens.length ? user.allergens.join(", ") : "None"
                    }`
                  : ""}
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                ["demo-token-veg", "Aarav (Veg)"],
                ["demo-token-jain", "Diya (Jain)"],
                ["demo-token-nonveg", "Rohan (Non-Veg)"],
              ].map(([tok, label]) => (
                <button
                  key={tok}
                  onClick={() => switchSession(tok, true)}
                  className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition ${
                    token === tok
                      ? "bg-[#fc8019] text-white border-[#fc8019]"
                      : "bg-white text-neutral-700 border-neutral-200 hover:border-orange-300"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {activeTab === "chat" && (
            <div className="bg-white border border-neutral-200/80 rounded-2xl p-5 shadow-sm flex flex-col h-[70vh]">
              <div className="flex items-center justify-between mb-3 pb-3 border-b border-neutral-100">
                <div>
                  <h2 className="text-lg font-extrabold text-[#1c1c1c]">Genie AI Assistant</h2>
                  <p className="text-xs text-neutral-500">
                    Natural-language ordering backed by 8 MCP tools & strict backend guardrails
                  </p>
                </div>
                <span className="px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-[11px] font-semibold border border-emerald-200">
                  MCP Ready
                </span>
              </div>

              <div className="flex flex-wrap gap-2 mb-4">
                {[
                  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian",
                  "Make it two",
                  "Make it cheaper",
                  "Show my order status",
                ].map((q) => (
                  <button
                    key={q}
                    onClick={() => sendChat(q)}
                    className="text-xs px-3 py-1.5 rounded-full bg-orange-50 hover:bg-orange-100 border border-orange-200 text-[#c95300] font-medium transition"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <div className="flex-1 overflow-y-auto space-y-3 pr-1">
                {messages.map((m, idx) => (
                  <div
                    key={idx}
                    className={`p-3.5 rounded-2xl max-w-[88%] text-sm leading-relaxed ${
                      m.role === "user"
                        ? "ml-auto bg-[#fc8019] text-white shadow-sm"
                        : "bg-[#f8f5f2] border border-neutral-200 text-[#1c1c1c]"
                    }`}
                  >
                    <div className="whitespace-pre-wrap">{m.text}</div>
                    {m.latencyMs !== undefined && (
                      <div className="text-[10px] text-neutral-500 mt-1.5">
                        {m.toolCalls?.length || 0} tool calls • {m.latencyMs} ms
                      </div>
                    )}
                  </div>
                ))}
                {chatLoading && (
                  <div className="p-3 rounded-2xl bg-orange-50 border border-orange-200 text-xs text-[#c95300] animate-pulse w-52">
                    Genie is searching menus...
                  </div>
                )}
              </div>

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
                  className="flex-1 bg-[#f8f5f2] border border-neutral-300 rounded-xl px-4 py-2.5 text-sm text-[#1c1c1c] focus:outline-none focus:border-[#fc8019] focus:bg-white"
                />
                <button
                  type="submit"
                  disabled={chatLoading}
                  className="px-6 py-2.5 rounded-xl bg-[#fc8019] hover:bg-[#e86f0c] text-white font-bold text-sm shadow-sm disabled:opacity-50 transition"
                >
                  Send
                </button>
              </form>
            </div>
          )}

          {activeTab === "discover" && (
            <div className="bg-white border border-neutral-200/80 rounded-2xl p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-extrabold">
                  Restaurants in {user?.city || "Bengaluru"}
                </h2>
                <input
                  value={cuisineFilter}
                  onChange={(e) => setCuisineFilter(e.target.value)}
                  placeholder="Search restaurant or cuisine..."
                  className="bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3.5 py-2 text-sm focus:outline-none focus:border-[#fc8019]"
                />
              </div>

              {selectedRest ? (
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <button
                      onClick={() => setSelectedRest(null)}
                      className="text-xs font-semibold text-[#fc8019] hover:underline"
                    >
                      ← Back to all restaurants
                    </button>
                    <label className="flex items-center gap-1.5 text-xs text-neutral-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={onlySafeMenu}
                        onChange={(e) => {
                          setOnlySafeMenu(e.target.checked);
                          apiFetch<any>(
                            `/api/restaurants/${selectedRest.id}/menu?filter_safe=${e.target.checked}`,
                            {},
                            token
                          ).then((r) => setMenuDishes(r.dishes));
                        }}
                      />
                      Show only safe dishes
                    </label>
                  </div>
                  <h3 className="text-base font-extrabold mb-3">
                    {selectedRest.name} — {selectedRest.cuisine}
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {menuDishes.map((d) => (
                      <div
                        key={d.id}
                        className="p-4 rounded-xl bg-white border border-neutral-200 hover:border-orange-300 flex flex-col justify-between transition shadow-sm"
                      >
                        <div>
                          <div className="flex justify-between items-start gap-2">
                            <span className="font-bold text-sm text-[#1c1c1c]">{d.name}</span>
                            <span className="text-sm font-extrabold text-[#1c1c1c]">
                              ₹{d.price}
                            </span>
                          </div>
                          <div className="flex items-center gap-2 mt-1.5 text-xs text-neutral-600">
                            <span
                              className={`inline-block w-2.5 h-2.5 rounded-full ${
                                d.veg_type === "veg"
                                  ? "bg-emerald-600"
                                  : d.veg_type === "egg"
                                    ? "bg-amber-500"
                                    : "bg-rose-600"
                              }`}
                            />
                            <span>{d.veg_type.toUpperCase()}</span>
                            {d.jain_friendly && (
                              <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10px] font-bold">
                                JAIN
                              </span>
                            )}
                            <span>• Spice {d.spice_level}/5 • ETA {d.eta_minutes}m • ★ {d.rating}</span>
                          </div>
                          {d.allergens.length > 0 && (
                            <div className="text-[11px] text-amber-700 mt-1.5">
                              Allergens: {d.allergens.join(", ")}
                            </div>
                          )}
                        </div>
                        <button
                          onClick={() => addToCart(d.id)}
                          disabled={!d.is_safe_for_user}
                          className={`mt-3 w-full py-2 rounded-lg text-xs font-extrabold uppercase tracking-wide transition ${
                            d.is_safe_for_user
                              ? "bg-white border-2 border-[#fc8019] text-[#fc8019] hover:bg-[#fc8019] hover:text-white"
                              : "bg-neutral-100 text-neutral-400 cursor-not-allowed"
                          }`}
                        >
                          {d.is_safe_for_user ? "Add" : "Blocked by Guardrail"}
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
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
                        className="p-4 rounded-2xl bg-white border border-neutral-200 hover:border-[#fc8019] hover:shadow-md cursor-pointer transition"
                      >
                        <div className="flex justify-between items-center">
                          <span className="font-extrabold text-sm text-[#1c1c1c]">{r.name}</span>
                          <span className="text-xs font-bold px-2 py-0.5 rounded-lg bg-emerald-600 text-white">
                            ★ {r.rating}
                          </span>
                        </div>
                        <div className="text-xs font-semibold text-[#fc8019] mt-1">
                          {r.cuisine} • {"₹".repeat(r.price_band)}
                        </div>
                        <div className="text-xs text-neutral-500 mt-1">
                          {r.distance_km} km • ~{r.estimated_travel_minutes} mins travel • {r.open_hours}
                        </div>
                      </div>
                    ))}
                </div>
              )}
            </div>
          )}

          {activeTab === "orders" && (
            <div className="bg-white border border-neutral-200/80 rounded-2xl p-5 shadow-sm space-y-4">
              {lastPlacedOrder && (
                <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-300 space-y-1.5">
                  <div className="flex justify-between items-start">
                    <div>
                      <div className="text-emerald-800 font-extrabold text-base">
                        Your order has been placed!
                      </div>
                      <div className="text-xs text-emerald-900 mt-0.5">
                        Order <strong>{lastPlacedOrder.order_id}</strong> • {lastPlacedOrder.restaurant_name} • ₹{lastPlacedOrder.total_amount} (Cash on Delivery)
                      </div>
                      <div className="text-[11px] text-emerald-700">
                        Email notification:{" "}
                        {lastPlacedOrder.email_status === "sent"
                          ? "Sent via Resend"
                          : "Not configured (in-app notification recorded)"}
                      </div>
                    </div>
                    <button
                      onClick={() => setLastPlacedOrder(null)}
                      className="text-xs font-semibold text-emerald-800 underline"
                    >
                      Dismiss
                    </button>
                  </div>
                </div>
              )}

              <div className="flex flex-wrap justify-between items-center gap-2">
                <h2 className="text-lg font-extrabold">
                  My Orders {unreadCount > 0 ? `(${unreadCount} new)` : ""}
                </h2>
                <div className="flex items-center gap-2">
                  {unreadCount > 0 && (
                    <button
                      onClick={async () => {
                        await apiFetch("/api/notifications/read-all", { method: "POST" }, token);
                        setUnreadCount(0);
                      }}
                      className="text-xs px-3 py-1.5 rounded-lg bg-orange-50 text-[#c95300] font-semibold border border-orange-200"
                    >
                      Mark read
                    </button>
                  )}
                  <button
                    onClick={() => loadAll(token)}
                    className="text-xs px-3 py-1.5 rounded-lg bg-neutral-100 hover:bg-neutral-200 font-semibold"
                  >
                    Refresh
                  </button>
                </div>
              </div>

              <div className="flex gap-2 text-xs">
                {(["all", "active", "delivered", "cancelled"] as const).map((f) => (
                  <button
                    key={f}
                    onClick={() => setOrderFilter(f)}
                    className={`px-3.5 py-1.5 rounded-full font-semibold capitalize transition ${
                      orderFilter === f
                        ? "bg-[#fc8019] text-white"
                        : "bg-neutral-100 text-neutral-600 hover:bg-orange-50"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>

              {orders.length === 0 ? (
                <p className="text-sm text-neutral-500 py-4">
                  No orders placed yet for {user?.name || "this account"}.
                </p>
              ) : (
                <div className="space-y-4">
                  {orders
                    .filter((o) => {
                      if (orderFilter === "active") return o.status !== "DELIVERED" && o.status !== "CANCELLED";
                      if (orderFilter === "delivered") return o.status === "DELIVERED";
                      if (orderFilter === "cancelled") return o.status === "CANCELLED";
                      return true;
                    })
                    .map((o) => {
                      const idx = stages.indexOf(o.status);
                      const statusLabel =
                        o.status === "DELIVERED"
                          ? "Delivered"
                          : o.status === "CANCELLED"
                            ? "Cancelled"
                            : `ETA ${o.eta_minutes} mins`;
                      return (
                        <div
                          key={o.order_id}
                          className="p-4 rounded-2xl bg-[#f8f5f2] border border-neutral-200 space-y-3"
                        >
                          <div className="flex justify-between items-center">
                            <div>
                              <span className="font-extrabold text-sm">{o.order_id}</span>
                              <span className="text-xs text-neutral-500 ml-2">
                                {o.restaurant_name}
                              </span>
                            </div>
                            <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-orange-100 text-[#c95300]">
                              {o.status}
                            </span>
                          </div>
                          {o.status !== "CANCELLED" && (
                            <div className="grid grid-cols-5 gap-1.5">
                              {stages.map((s, i) => (
                                <div
                                  key={s}
                                  className={`h-1.5 rounded-full ${
                                    i <= idx ? "bg-[#fc8019]" : "bg-neutral-300"
                                  }`}
                                  title={s}
                                />
                              ))}
                            </div>
                          )}
                          <div className="flex justify-between items-center text-xs text-neutral-600">
                            <span>
                              Total: <strong>₹{o.total_amount}</strong> • Cash on Delivery • {statusLabel}
                            </span>
                            {o.status !== "CANCELLED" && o.status !== "DELIVERED" && (
                              <button
                                onClick={() => handleCancelOrder(o.order_id)}
                                className="text-rose-600 font-semibold hover:underline"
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
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="bg-white border border-neutral-200/80 rounded-2xl p-5 shadow-sm space-y-4">
                <h2 className="text-lg font-extrabold">Profile & Safety Guardrails</h2>
                <form onSubmit={handleUpdateProfile} className="space-y-3 text-sm">
                  <input
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                    placeholder="Full name"
                    className="w-full bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <select
                      value={editCity}
                      onChange={(e) => setEditCity(e.target.value)}
                      className="bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2"
                    >
                      {CITIES.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                    <select
                      value={editDiet}
                      onChange={(e) => setEditDiet(e.target.value)}
                      className="bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2"
                    >
                      <option value="veg">Veg</option>
                      <option value="jain">Jain</option>
                      <option value="eggetarian">Eggetarian</option>
                      <option value="nonveg">Non-Veg</option>
                    </select>
                  </div>
                  <input
                    value={editAddress}
                    onChange={(e) => setEditAddress(e.target.value)}
                    placeholder="Delivery address"
                    className="w-full bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2"
                  />
                  <input
                    type="number"
                    value={editBudget}
                    onChange={(e) => setEditBudget(Number(e.target.value))}
                    placeholder="Default budget (₹)"
                    className="w-full bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2"
                  />
                  <div>
                    <div className="text-xs text-neutral-500 mb-1.5 font-semibold">Allergens to Block</div>
                    <div className="flex flex-wrap gap-1.5">
                      {ALLERGEN_OPTIONS.map((a) => (
                        <button
                          type="button"
                          key={a}
                          onClick={() => toggleAllergen(a)}
                          className={`px-2.5 py-1 rounded-full text-xs font-semibold border transition ${
                            editAllergens.includes(a)
                              ? "bg-amber-100 border-amber-500 text-amber-900"
                              : "bg-white border-neutral-300 text-neutral-600"
                          }`}
                        >
                          {a}
                        </button>
                      ))}
                    </div>
                  </div>
                  <button
                    type="submit"
                    className="w-full py-2.5 rounded-xl bg-[#fc8019] hover:bg-[#e86f0c] text-white font-bold"
                  >
                    Save Profile & Guardrails
                  </button>
                </form>
              </div>

              <div className="bg-white border border-neutral-200/80 rounded-2xl p-5 shadow-sm space-y-4">
                <h2 className="text-lg font-extrabold">Account & Authentication</h2>
                <form onSubmit={handleAuth} className="space-y-3 text-sm">
                  <div className="flex gap-2 text-xs">
                    <button
                      type="button"
                      onClick={() => setAuthMode("login")}
                      className={`px-3.5 py-1.5 rounded-full font-semibold ${
                        authMode === "login" ? "bg-[#fc8019] text-white" : "bg-neutral-100 text-neutral-600"
                      }`}
                    >
                      Login
                    </button>
                    <button
                      type="button"
                      onClick={() => setAuthMode("register")}
                      className={`px-3.5 py-1.5 rounded-full font-semibold ${
                        authMode === "register" ? "bg-[#fc8019] text-white" : "bg-neutral-100 text-neutral-600"
                      }`}
                    >
                      Register
                    </button>
                  </div>
                  {authMode === "register" && (
                    <input
                      value={authName}
                      onChange={(e) => setAuthName(e.target.value)}
                      placeholder="Full name"
                      required
                      className="w-full bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2"
                    />
                  )}
                  <input
                    type="email"
                    required
                    value={authEmail}
                    onChange={(e) => setAuthEmail(e.target.value)}
                    placeholder="Email"
                    className="w-full bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2"
                  />
                  <div className="relative">
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      value={authPassword}
                      onChange={(e) => setAuthPassword(e.target.value)}
                      placeholder="Password"
                      className="w-full bg-[#f8f5f2] border border-neutral-300 rounded-xl px-3 py-2 pr-14"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-2 text-xs text-neutral-500 font-semibold"
                    >
                      {showPassword ? "Hide" : "Show"}
                    </button>
                  </div>
                  <button
                    type="submit"
                    disabled={authBusy}
                    className="w-full py-2.5 rounded-xl bg-[#1c1c1c] hover:bg-neutral-800 text-white font-bold disabled:opacity-50"
                  >
                    {authBusy
                      ? "Authenticating..."
                      : authMode === "login"
                        ? "Sign In"
                        : "Create Account"}
                  </button>
                </form>
                <div className="pt-3 border-t border-neutral-200 text-xs text-neutral-500">
                  Demo login: <code>veg@twiggy.ai</code> / <code>demo123</code>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Right 4 columns: Live Cart + Tool-Call Activity Log */}
        <aside className="lg:col-span-4 flex flex-col gap-5">
          {/* Live Cart */}
          <div className="bg-white border border-neutral-200/80 rounded-2xl p-5 shadow-sm">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-base font-extrabold">Your Cart</h3>
              <span className="text-xs font-bold text-[#fc8019] bg-orange-50 px-2.5 py-0.5 rounded-full">
                {totalCartItems} {totalCartItems === 1 ? "item" : "items"}
              </span>
            </div>
            {!cart || cart.items.length === 0 ? (
              <p className="text-xs text-neutral-500 py-2">Your cart is empty. Ask Genie or add a dish from Discover!</p>
            ) : (
              <div className="space-y-3">
                <div className="text-xs font-bold text-[#c95300]">
                  {cart.restaurant_name} • ETA {cart.eta_minutes} mins
                </div>
                {cart.items.map((item) => (
                  <div
                    key={item.dish_id}
                    className="flex justify-between items-center text-sm bg-[#f8f5f2] p-2.5 rounded-xl border border-neutral-200/70"
                  >
                    <div>
                      <div className="font-semibold text-[#1c1c1c]">{item.name}</div>
                      <div className="text-xs text-neutral-500">₹{item.unit_price}</div>
                    </div>
                    <div className="flex items-center gap-2 bg-white border border-orange-300 rounded-lg px-1.5 py-0.5">
                      <button
                        onClick={() => updateQty(item.dish_id, item.quantity - 1)}
                        className="w-5 h-5 font-bold text-[#fc8019]"
                      >
                        -
                      </button>
                      <span className="text-xs font-extrabold">{item.quantity}</span>
                      <button
                        onClick={() => updateQty(item.dish_id, item.quantity + 1)}
                        className="w-5 h-5 font-bold text-[#fc8019]"
                      >
                        +
                      </button>
                    </div>
                  </div>
                ))}
                <div className="border-t border-neutral-200 pt-3 text-xs space-y-1">
                  <div className="flex justify-between text-neutral-600">
                    <span>Item Subtotal</span>
                    <span>₹{cart.subtotal}</span>
                  </div>
                  <div className="flex justify-between text-neutral-600">
                    <span>Delivery Fee</span>
                    <span>₹{cart.delivery_fee}</span>
                  </div>
                  <div className="flex justify-between text-sm font-extrabold text-[#1c1c1c] pt-1">
                    <span>To Pay (Cash on Delivery)</span>
                    <span>₹{cart.total_amount}</span>
                  </div>
                </div>
                {cart.budget_exceeded && (
                  <div className="text-xs text-amber-900 bg-amber-50 border border-amber-300 p-2.5 rounded-xl">
                    ⚠️ Exceeds your ₹{cart.budget} budget by ₹{(cart.total_amount - cart.budget).toFixed(0)}.
                  </div>
                )}
                {!preview ? (
                  <button
                    onClick={handlePreviewOrder}
                    className="w-full py-2.5 rounded-xl bg-[#fc8019] hover:bg-[#e86f0c] text-white text-sm font-extrabold shadow-sm transition"
                  >
                    Preview Order
                  </button>
                ) : (
                  <div className="space-y-2.5">
                    <div className="text-[11px] text-neutral-600 bg-orange-50 border border-orange-200 p-2.5 rounded-xl">
                      Confirmation ID: <code>{preview.confirmation_id.slice(0, 14)}…</code>
                      <br />
                      Payment Method: <strong>Cash on Delivery</strong>
                    </div>
                    {preview.requires_high_value_ack && (
                      <label className="flex items-start gap-2 text-xs text-amber-900 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={highValueAck}
                          onChange={(e) => setHighValueAck(e.target.checked)}
                          className="mt-0.5"
                        />
                        <span>I explicitly confirm this order exceeds ₹2,000.</span>
                      </label>
                    )}
                    <button
                      onClick={handlePlaceOrder}
                      className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-extrabold shadow-sm transition"
                    >
                      Confirm Order (₹{cart.total_amount})
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Visible Tool-Call Activity Log */}
          <div className="bg-white border border-neutral-200/80 rounded-2xl p-5 shadow-sm flex-1">
            <h3 className="text-base font-extrabold mb-3">MCP Tool Activity</h3>
            {toolLogs.length === 0 ? (
              <p className="text-xs text-neutral-500">
                Send a message to Genie or add a dish to inspect live MCP/Commerce tool calls.
              </p>
            ) : (
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {toolLogs.map((t, i) => (
                  <div
                    key={i}
                    className={`p-2.5 rounded-xl border text-xs ${
                      t.status === "error"
                        ? "bg-rose-50 border-rose-200"
                        : "bg-[#f8f5f2] border-neutral-200"
                    }`}
                  >
                    <div className="flex justify-between items-center">
                      <span className="font-mono text-[#c95300] font-bold">
                        {t.tool}()
                      </span>
                      <span
                        className={`text-[10px] font-extrabold uppercase ${
                          t.status === "error" ? "text-rose-600" : "text-emerald-700"
                        }`}
                      >
                        {t.status === "error" ? "Failed" : "Completed"}
                      </span>
                    </div>
                    <div className="text-neutral-600 mt-0.5">{t.result}</div>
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
