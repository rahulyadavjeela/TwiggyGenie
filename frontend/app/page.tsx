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
      text: "Hi! I'm Twiggy Genie, your AI Food Ordering Assistant. Tell me what you're craving, your budget, spice preference, or delivery time — I'll enforce your diet & allergen guardrails automatically.",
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
    <div className="min-h-screen bg-[#0B0D10] text-[#F5F7FA] font-sans">
      {/* Header */}
      <header className="sticky top-0 z-30 bg-[#15191F]/95 backdrop-blur border-b border-[#2A313C]">
        <div className="max-w-7xl mx-auto px-4 md:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-[#FF7A1A] flex items-center justify-center text-[#0B0D10] font-black text-lg">
              T
            </div>
            <div>
              <div className="text-lg font-extrabold tracking-tight leading-none text-[#F5F7FA]">
                Twiggy <span className="text-[#FF7A1A]">Genie</span>
              </div>
              <div className="text-[11px] text-slate-400">
                {user ? `${user.city} • ${user.diet.toUpperCase()}` : "AI Food Ordering via MCP"}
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
                    ? "bg-[#FF7A1A] text-[#0B0D10]"
                    : "text-slate-300 hover:bg-[#1D232B] hover:text-[#F5F7FA]"
                }`}
              >
                {label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#1D232B] border border-[#2A313C] text-xs font-semibold text-[#FF7A1A]">
              Cart: {totalCartItems} {totalCartItems === 1 ? "item" : "items"}
            </span>
          </div>
        </div>

        {/* Mobile Nav */}
        <div className="md:hidden flex border-t border-[#2A313C] bg-[#15191F] overflow-x-auto">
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
                activeTab === id ? "text-[#FF7A1A] border-b-2 border-[#FF7A1A]" : "text-slate-400"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      <main className="max-w-7xl mx-auto p-4 md:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        {statusMsg && (
          <div className="lg:col-span-12 bg-amber-500/10 border border-amber-500/40 text-amber-200 px-4 py-3 rounded-2xl text-sm flex justify-between items-center">
            <span>{statusMsg}</span>
            <button onClick={() => setStatusMsg(null)} className="text-xs font-semibold underline ml-4">
              Dismiss
            </button>
          </div>
        )}

        {/* Left 8 columns */}
        <section className="lg:col-span-8 flex flex-col gap-5">
          {/* Active Safety Profile Bar */}
          <div className="bg-[#15191F] rounded-2xl p-4 border border-[#2A313C] flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-[10px] font-bold text-[#FF7A1A] uppercase tracking-widest">
                Active Safety Profile
              </div>
              <div className="text-base font-bold text-[#F5F7FA]">
                {user ? `${user.name} — ${user.city}` : "Loading profile..."}
              </div>
              <div className="text-xs text-slate-400">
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
                      ? "bg-[#FF7A1A] text-[#0B0D10] border-[#FF7A1A]"
                      : "bg-[#1D232B] text-slate-300 border-[#2A313C] hover:border-[#FF7A1A]/60"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {activeTab === "chat" && (
            <div className="bg-[#15191F] border border-[#2A313C] rounded-2xl p-5 flex flex-col h-[70vh]">
              <div className="flex items-center justify-between mb-3 pb-3 border-b border-[#2A313C]">
                <div>
                  <h2 className="text-lg font-bold text-[#F5F7FA]">Genie AI Assistant</h2>
                  <p className="text-xs text-slate-400">
                    Natural-language ordering backed by 8 MCP tools & strict backend guardrails
                  </p>
                </div>
                <span className="px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-400 text-[11px] font-semibold border border-emerald-500/30">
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
                    className="text-xs px-3 py-1.5 rounded-full bg-[#1D232B] hover:bg-[#FF7A1A]/15 border border-[#2A313C] hover:border-[#FF7A1A]/50 text-slate-200 transition"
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
                        ? "ml-auto bg-[#FF7A1A] text-[#0B0D10] font-medium"
                        : "bg-[#1D232B] border border-[#2A313C] text-[#F5F7FA]"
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
                  <div className="p-3 rounded-2xl bg-[#1D232B] border border-[#2A313C] text-xs text-[#FF7A1A] animate-pulse w-52">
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
                  className="flex-1 bg-[#1D232B] border border-[#2A313C] rounded-xl px-4 py-2.5 text-sm text-[#F5F7FA] focus:outline-none focus:border-[#FF7A1A]"
                />
                <button
                  type="submit"
                  disabled={chatLoading}
                  className="px-6 py-2.5 rounded-xl bg-[#FF7A1A] hover:bg-[#ff8c3a] text-[#0B0D10] font-bold text-sm disabled:opacity-50 transition"
                >
                  Send
                </button>
              </form>
            </div>
          )}

          {activeTab === "discover" && (
            <div className="bg-[#15191F] border border-[#2A313C] rounded-2xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-bold">
                  Restaurants in {user?.city || "Bengaluru"}
                </h2>
                <input
                  value={cuisineFilter}
                  onChange={(e) => setCuisineFilter(e.target.value)}
                  placeholder="Search restaurant or cuisine..."
                  className="bg-[#1D232B] border border-[#2A313C] rounded-xl px-3.5 py-2 text-sm text-[#F5F7FA] focus:outline-none focus:border-[#FF7A1A]"
                />
              </div>

              {selectedRest ? (
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <button
                      onClick={() => setSelectedRest(null)}
                      className="text-xs font-semibold text-[#FF7A1A] hover:underline"
                    >
                      ← Back to all restaurants
                    </button>
                    <label className="flex items-center gap-1.5 text-xs text-slate-300 cursor-pointer">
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
                  <h3 className="text-base font-bold mb-3">
                    {selectedRest.name} — {selectedRest.cuisine}
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {menuDishes.map((d) => (
                      <div
                        key={d.id}
                        className="p-4 rounded-xl bg-[#1D232B] border border-[#2A313C] flex flex-col justify-between"
                      >
                        <div>
                          <div className="flex justify-between items-start gap-2">
                            <span className="font-bold text-sm text-[#F5F7FA]">{d.name}</span>
                            <span className="text-sm font-extrabold text-[#FF7A1A]">
                              ₹{d.price}
                            </span>
                          </div>
                          <div className="flex items-center gap-2 mt-1.5 text-xs text-slate-400">
                            <span
                              className={`inline-block w-2.5 h-2.5 rounded-full ${
                                d.veg_type === "veg"
                                  ? "bg-emerald-500"
                                  : d.veg_type === "egg"
                                    ? "bg-amber-400"
                                    : "bg-rose-500"
                              }`}
                            />
                            <span>{d.veg_type.toUpperCase()}</span>
                            {d.jain_friendly && (
                              <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400 text-[10px] font-bold">
                                JAIN
                              </span>
                            )}
                            <span>• Spice {d.spice_level}/5 • ETA {d.eta_minutes}m • ★ {d.rating}</span>
                          </div>
                          {d.allergens.length > 0 && (
                            <div className="text-[11px] text-amber-300 mt-1.5">
                              Allergens: {d.allergens.join(", ")}
                            </div>
                          )}
                        </div>
                        <button
                          onClick={() => addToCart(d.id)}
                          disabled={!d.is_safe_for_user}
                          className={`mt-3 w-full py-2 rounded-lg text-xs font-bold uppercase tracking-wide transition ${
                            d.is_safe_for_user
                              ? "bg-[#FF7A1A] hover:bg-[#ff8c3a] text-[#0B0D10]"
                              : "bg-[#15191F] text-slate-500 border border-[#2A313C] cursor-not-allowed"
                          }`}
                        >
                          {d.is_safe_for_user ? "Add to Cart" : "Blocked by Guardrail"}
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
                        className="p-4 rounded-2xl bg-[#1D232B] border border-[#2A313C] hover:border-[#FF7A1A] cursor-pointer transition"
                      >
                        <div className="flex justify-between items-center">
                          <span className="font-bold text-sm text-[#F5F7FA]">{r.name}</span>
                          <span className="text-xs font-bold px-2 py-0.5 rounded-lg bg-emerald-500/20 text-emerald-400">
                            ★ {r.rating}
                          </span>
                        </div>
                        <div className="text-xs font-semibold text-[#FF7A1A] mt-1">
                          {r.cuisine} • {"₹".repeat(r.price_band)}
                        </div>
                        <div className="text-xs text-slate-400 mt-1">
                          {r.distance_km} km • ~{r.estimated_travel_minutes} mins travel • {r.open_hours}
                        </div>
                      </div>
                    ))}
                </div>
              )}
            </div>
          )}

          {activeTab === "orders" && (
            <div className="bg-[#15191F] border border-[#2A313C] rounded-2xl p-5 space-y-4">
              {lastPlacedOrder && (
                <div className="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/40 space-y-1.5">
                  <div className="flex justify-between items-start">
                    <div>
                      <div className="text-emerald-400 font-bold text-base">
                        Your order is confirmed!
                      </div>
                      <div className="text-xs text-[#F5F7FA] mt-1">
                        Order: <strong>{lastPlacedOrder.order_id}</strong> • Restaurant: {lastPlacedOrder.restaurant_name} • Total: ₹{lastPlacedOrder.total_amount} • Payment: Cash on Delivery
                      </div>
                      <div className="text-[11px] text-slate-300 mt-1">
                        Email:{" "}
                        {lastPlacedOrder.email_status === "sent"
                          ? "Sent via Resend"
                          : "Email notifications are not configured yet. Your order is confirmed and your in-app notification is available."}
                      </div>
                    </div>
                    <button
                      onClick={() => setLastPlacedOrder(null)}
                      className="text-xs text-slate-400 underline"
                    >
                      Dismiss
                    </button>
                  </div>
                </div>
              )}

              <div className="flex flex-wrap justify-between items-center gap-2">
                <h2 className="text-lg font-bold">
                  My Orders {unreadCount > 0 ? `(${unreadCount} unread)` : ""}
                </h2>
                <div className="flex items-center gap-2">
                  {unreadCount > 0 && (
                    <button
                      onClick={async () => {
                        await apiFetch("/api/notifications/read-all", { method: "POST" }, token);
                        setUnreadCount(0);
                      }}
                      className="text-xs px-3 py-1.5 rounded-lg bg-[#1D232B] text-[#FF7A1A] border border-[#2A313C]"
                    >
                      Mark all read
                    </button>
                  )}
                  <button
                    onClick={() => loadAll(token)}
                    className="text-xs px-3 py-1.5 rounded-lg bg-[#1D232B] hover:bg-[#2A313C]"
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
                        ? "bg-[#FF7A1A] text-[#0B0D10]"
                        : "bg-[#1D232B] text-slate-400 hover:text-[#F5F7FA]"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>

              {orders.length === 0 ? (
                <div className="py-8 text-center space-y-3">
                  <p className="text-sm text-slate-400">
                    No orders placed yet for {user?.name || "this account"}.
                  </p>
                  <button
                    onClick={() => setActiveTab("discover")}
                    className="px-4 py-2 rounded-xl bg-[#FF7A1A] text-[#0B0D10] text-sm font-bold"
                  >
                    Discover Food
                  </button>
                </div>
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
                          className="p-4 rounded-2xl bg-[#1D232B] border border-[#2A313C] space-y-3"
                        >
                          <div className="flex justify-between items-center">
                            <div>
                              <span className="font-bold text-sm">{o.order_id}</span>
                              <span className="text-xs text-slate-400 ml-2">
                                {o.restaurant_name}
                              </span>
                            </div>
                            <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-[#FF7A1A]/20 text-[#FF7A1A]">
                              {o.status}
                            </span>
                          </div>
                          {o.status !== "CANCELLED" && (
                            <div className="grid grid-cols-5 gap-1.5">
                              {stages.map((s, i) => (
                                <div
                                  key={s}
                                  className={`h-1.5 rounded-full ${
                                    i <= idx ? "bg-[#FF7A1A]" : "bg-[#15191F]"
                                  }`}
                                  title={s}
                                />
                              ))}
                            </div>
                          )}
                          <div className="flex justify-between items-center text-xs text-slate-400">
                            <span>
                              Total: <strong className="text-[#F5F7FA]">₹{o.total_amount}</strong> • Cash on Delivery • {statusLabel}
                            </span>
                            {o.status !== "CANCELLED" && o.status !== "DELIVERED" && (
                              <button
                                onClick={() => handleCancelOrder(o.order_id)}
                                className="text-rose-400 font-semibold hover:underline"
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
              <div className="bg-[#15191F] border border-[#2A313C] rounded-2xl p-5 space-y-4">
                <h2 className="text-lg font-bold">Profile & Safety Guardrails</h2>
                <form onSubmit={handleUpdateProfile} className="space-y-3 text-sm">
                  <input
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                    placeholder="Full name"
                    className="w-full bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 text-[#F5F7FA]"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <select
                      value={editCity}
                      onChange={(e) => setEditCity(e.target.value)}
                      className="bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 text-[#F5F7FA]"
                    >
                      {CITIES.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                    <select
                      value={editDiet}
                      onChange={(e) => setEditDiet(e.target.value)}
                      className="bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 text-[#F5F7FA]"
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
                    className="w-full bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 text-[#F5F7FA]"
                  />
                  <input
                    type="number"
                    value={editBudget}
                    onChange={(e) => setEditBudget(Number(e.target.value))}
                    placeholder="Default budget (₹)"
                    className="w-full bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 text-[#F5F7FA]"
                  />
                  <div>
                    <div className="text-xs text-slate-400 mb-1.5 font-semibold">Allergens to Block</div>
                    <div className="flex flex-wrap gap-1.5">
                      {ALLERGEN_OPTIONS.map((a) => (
                        <button
                          type="button"
                          key={a}
                          onClick={() => toggleAllergen(a)}
                          className={`px-2.5 py-1 rounded-full text-xs font-semibold border transition ${
                            editAllergens.includes(a)
                              ? "bg-amber-500/20 border-amber-500 text-amber-200"
                              : "bg-[#1D232B] border-[#2A313C] text-slate-400"
                          }`}
                        >
                          {a}
                        </button>
                      ))}
                    </div>
                  </div>
                  <button
                    type="submit"
                    className="w-full py-2.5 rounded-xl bg-[#FF7A1A] hover:bg-[#ff8c3a] text-[#0B0D10] font-bold"
                  >
                    Save Profile & Guardrails
                  </button>
                </form>
              </div>

              <div className="bg-[#15191F] border border-[#2A313C] rounded-2xl p-5 space-y-4">
                <h2 className="text-lg font-bold">Account & Authentication</h2>
                <form onSubmit={handleAuth} className="space-y-3 text-sm">
                  <div className="flex gap-2 text-xs">
                    <button
                      type="button"
                      onClick={() => setAuthMode("login")}
                      className={`px-3.5 py-1.5 rounded-full font-semibold ${
                        authMode === "login" ? "bg-[#FF7A1A] text-[#0B0D10]" : "bg-[#1D232B] text-slate-400"
                      }`}
                    >
                      Login
                    </button>
                    <button
                      type="button"
                      onClick={() => setAuthMode("register")}
                      className={`px-3.5 py-1.5 rounded-full font-semibold ${
                        authMode === "register" ? "bg-[#FF7A1A] text-[#0B0D10]" : "bg-[#1D232B] text-slate-400"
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
                      className="w-full bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 text-[#F5F7FA]"
                    />
                  )}
                  <input
                    type="email"
                    required
                    value={authEmail}
                    onChange={(e) => setAuthEmail(e.target.value)}
                    placeholder="Email"
                    className="w-full bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 text-[#F5F7FA]"
                  />
                  <div className="relative">
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      value={authPassword}
                      onChange={(e) => setAuthPassword(e.target.value)}
                      placeholder="Password"
                      className="w-full bg-[#1D232B] border border-[#2A313C] rounded-xl px-3 py-2 pr-14 text-[#F5F7FA]"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-2 text-xs text-slate-400 font-semibold"
                    >
                      {showPassword ? "Hide" : "Show"}
                    </button>
                  </div>
                  <button
                    type="submit"
                    disabled={authBusy}
                    className="w-full py-2.5 rounded-xl bg-[#F5F7FA] hover:bg-white text-[#0B0D10] font-bold disabled:opacity-50"
                  >
                    {authBusy
                      ? "Authenticating..."
                      : authMode === "login"
                        ? "Sign In"
                        : "Create Account"}
                  </button>
                </form>
                <div className="pt-3 border-t border-[#2A313C] text-xs text-slate-400">
                  Demo login: <code>veg@twiggy.ai</code> / <code>demo123</code>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Right 4 columns: Live Cart + Tool-Call Activity Log */}
        <aside className="lg:col-span-4 flex flex-col gap-5">
          {/* Live Cart */}
          <div className="bg-[#15191F] border border-[#2A313C] rounded-2xl p-5">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-base font-bold">Your Cart</h3>
              <span className="text-xs font-bold text-[#FF7A1A] bg-[#1D232B] border border-[#2A313C] px-2.5 py-0.5 rounded-full">
                {totalCartItems} {totalCartItems === 1 ? "item" : "items"}
              </span>
            </div>
            {!cart || cart.items.length === 0 ? (
              <p className="text-xs text-slate-400 py-2">
                Your cart is empty. Ask Genie or add a dish from Discover!
              </p>
            ) : (
              <div className="space-y-3">
                <div className="text-xs font-semibold text-[#FF7A1A]">
                  {cart.restaurant_name} • ETA {cart.eta_minutes} mins
                </div>
                {cart.items.map((item) => (
                  <div
                    key={item.dish_id}
                    className="flex justify-between items-center text-sm bg-[#1D232B] p-2.5 rounded-xl border border-[#2A313C]"
                  >
                    <div>
                      <div className="font-semibold text-[#F5F7FA]">{item.name}</div>
                      <div className="text-xs text-slate-400">₹{item.unit_price}</div>
                    </div>
                    <div className="flex items-center gap-2 bg-[#15191F] border border-[#2A313C] rounded-lg px-1.5 py-0.5">
                      <button
                        onClick={() => updateQty(item.dish_id, item.quantity - 1)}
                        className="w-5 h-5 font-bold text-[#FF7A1A]"
                      >
                        -
                      </button>
                      <span className="text-xs font-bold">{item.quantity}</span>
                      <button
                        onClick={() => updateQty(item.dish_id, item.quantity + 1)}
                        className="w-5 h-5 font-bold text-[#FF7A1A]"
                      >
                        +
                      </button>
                    </div>
                  </div>
                ))}
                <div className="border-t border-[#2A313C] pt-3 text-xs space-y-1">
                  <div className="flex justify-between text-slate-400">
                    <span>Item Subtotal</span>
                    <span>₹{cart.subtotal}</span>
                  </div>
                  <div className="flex justify-between text-slate-400">
                    <span>Delivery Fee</span>
                    <span>₹{cart.delivery_fee}</span>
                  </div>
                  <div className="flex justify-between text-sm font-bold text-[#F5F7FA] pt-1">
                    <span>To Pay (Cash on Delivery)</span>
                    <span>₹{cart.total_amount}</span>
                  </div>
                </div>
                {cart.budget_exceeded && (
                  <div className="text-xs text-amber-200 bg-amber-500/10 border border-amber-500/40 p-2.5 rounded-xl">
                    ⚠️ Exceeds your ₹{cart.budget} budget by ₹{(cart.total_amount - cart.budget).toFixed(0)}.
                  </div>
                )}
                {!preview ? (
                  <button
                    onClick={handlePreviewOrder}
                    className="w-full py-2.5 rounded-xl bg-[#FF7A1A] hover:bg-[#ff8c3a] text-[#0B0D10] text-sm font-bold transition"
                  >
                    Preview Order
                  </button>
                ) : (
                  <div className="space-y-2.5">
                    <div className="text-[11px] text-slate-300 bg-[#1D232B] border border-[#2A313C] p-2.5 rounded-xl">
                      Confirmation ID: <code>{preview.confirmation_id.slice(0, 14)}…</code>
                      <br />
                      Payment Method: <strong>Cash on Delivery</strong>
                    </div>
                    {preview.requires_high_value_ack && (
                      <label className="flex items-start gap-2 text-xs text-amber-200 cursor-pointer">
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
                      className="w-full py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-[#0B0D10] text-sm font-bold transition"
                    >
                      Confirm Order (₹{cart.total_amount})
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Visible Tool-Call Activity Log */}
          <div className="bg-[#15191F] border border-[#2A313C] rounded-2xl p-5 flex-1">
            <h3 className="text-base font-bold mb-3">MCP Tool Activity</h3>
            {toolLogs.length === 0 ? (
              <p className="text-xs text-slate-400">
                Send a message to Genie or add a dish to inspect live MCP/Commerce tool calls.
              </p>
            ) : (
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {toolLogs.map((t, i) => (
                  <div
                    key={i}
                    className={`p-2.5 rounded-xl border text-xs ${
                      t.status === "error"
                        ? "bg-rose-500/10 border-rose-500/40"
                        : "bg-[#1D232B] border-[#2A313C]"
                    }`}
                  >
                    <div className="flex justify-between items-center">
                      <span className="font-mono text-[#FF7A1A] font-bold">
                        {t.tool}()
                      </span>
                      <span
                        className={`text-[10px] font-bold uppercase ${
                          t.status === "error" ? "text-rose-400" : "text-emerald-400"
                        }`}
                      >
                        {t.status === "error" ? "Failed" : "Completed"}
                      </span>
                    </div>
                    <div className="text-slate-300 mt-0.5">{t.result}</div>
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
