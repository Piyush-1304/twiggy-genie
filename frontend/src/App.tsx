import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowRight,
  Menu,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Terminal,
  UtensilsCrossed,
} from 'lucide-react';
import { api } from './api/client';
import { AuthModal } from './components/AuthModal';
import { BrandMark } from './components/BrandMark';
import { ChatPanel } from './components/ChatPanel';
import { OrderTracker } from './components/OrderTracker';
import { OrderWorkspace } from './components/OrderWorkspace';
import { ProfileModal } from './components/ProfileModal';
import { RestaurantExplorer } from './components/RestaurantExplorer';
import { Sidebar, type AppView } from './components/Sidebar';
import { ToastContainer, type ToastItem } from './components/ToastContainer';
import { useAuth } from './context/AuthContext';
import type { Cart, Dish, Order, OrderPreview, User } from './types';
import { HERO_FEAST_IMAGE } from './utils/cuisineImages';

export default function App() {
  const { token, user, loading, health, setSession, refreshUser, refreshHealth, logout } =
    useAuth();
  const [view, setView] = useState<AppView>('chat');
  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [externalPreview, setExternalPreview] = useState<OrderPreview | null>(null);
  const [chatResetSignal, setChatResetSignal] = useState(0);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [mobileCartOpen, setMobileCartOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback(
    (type: ToastItem['type'], message: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, type, message }]);
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 3600);
    },
    []
  );

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const loadCart = useCallback(async () => {
    if (!token) {
      setCart(null);
      return;
    }
    try {
      const c = await api.getCart(token);
      setCart(c);
    } catch {
      // ignore if signed out
    }
  }, [token]);

  const loadOrders = useCallback(async () => {
    if (!token) {
      setOrders([]);
      return;
    }
    try {
      const o = await api.listOrders(token);
      setOrders(o.items);
    } catch {
      // ignore
    }
  }, [token]);

  useEffect(() => {
    loadCart();
    loadOrders();
  }, [loadCart, loadOrders]);

  const handleAuthenticated = (newToken: string, newUser: User) => {
    setSession(newToken, newUser);
    pushToast('success', `Welcome, ${newUser.name}. Guardrails active.`);
  };

  const handleAddToCart = async (dish: Dish) => {
    if (!token) throw new Error('Please sign in first.');
    const updated = await api.addToCart(token, { dish_id: dish.id, quantity: 1 });
    setExternalPreview(null);
    setCart(updated);
  };

  const handleOrderPlaced = (order: Order) => {
    setOrders((prev) => [order, ...prev.filter((o) => o.id !== order.id)]);
    setExternalPreview(null);
    loadCart();
  };

  const handleOrderUpdated = (order: Order) => {
    setOrders((prev) => prev.map((o) => (o.id === order.id ? order : o)));
  };

  const activeOrderCount = orders.filter(
    (o) => o.status !== 'DELIVERED' && o.status !== 'CANCELLED'
  ).length;

  if (loading) {
    return (
      <div className="flex h-screen flex-col items-center justify-center gap-3 bg-canvas text-ink-secondary">
        <BrandMark />
        <div className="h-1 w-32 overflow-hidden rounded-full bg-elevated">
          <div className="h-full w-1/2 animate-pulse rounded-full bg-accent" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen w-full overflow-hidden bg-canvas text-ink">
      {/* LEFT: Premium Navigation Sidebar */}
      <Sidebar
        view={view}
        onChangeView={setView}
        onNewChat={() => setChatResetSignal((n) => n + 1)}
        user={user}
        activeOrderCount={activeOrderCount}
        health={health}
        onRefreshHealth={refreshHealth}
        onOpenProfile={() => setProfileOpen(true)}
        onOpenAuth={() => setAuthOpen(true)}
        onLogout={() => {
          logout();
          setCart(null);
          setOrders([]);
          setExternalPreview(null);
          pushToast('info', 'Signed out cleanly.');
        }}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
      />

      {/* CENTER: Primary Workspace */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Compact Mobile / Tablet Header */}
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-line-subtle bg-surface px-4 lg:hidden">
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg p-1.5 text-ink-secondary hover:bg-elevated hover:text-ink"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <BrandMark compact />
            <span className="text-sm font-bold text-ink">Twiggy Genie</span>
          </div>

          <button
            onClick={() => (user ? setMobileCartOpen(true) : setAuthOpen(true))}
            className="inline-flex items-center gap-1.5 rounded-xl bg-accent px-3 py-1.5 text-xs font-bold text-[#111218]"
          >
            <ShoppingBag className="h-3.5 w-3.5" />
            <span className="tabular-nums">{cart?.item_count || 0}</span>
          </button>
        </header>

        <main className="min-h-0 flex-1 overflow-hidden">
          {!user && (view === 'chat' || view === 'orders' || view === 'history') ? (
            /* Signed-out Luxury Welcome Hero */
            <div className="h-full overflow-y-auto bg-canvas bg-radial-ember">
              <div className="mx-auto flex min-h-full max-w-4xl flex-col justify-center px-5 py-10">
                <div className="overflow-hidden rounded-3xl border border-line-subtle bg-surface shadow-elevated animate-fade-up">
                  <div className="relative h-60 w-full sm:h-72">
                    <img
                      src={HERO_FEAST_IMAGE}
                      alt="Editorial Indian dining flat-lay"
                      className="h-full w-full object-cover"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-surface via-surface/55 to-black/25" />
                    <div className="absolute left-6 top-5 inline-flex items-center gap-2 rounded-full border border-white/15 bg-black/50 px-3.5 py-1 text-[10px] font-bold uppercase tracking-[0.16em] text-accent-soft backdrop-blur-md">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          health.llmConfigured ? 'bg-ok' : 'bg-warn'
                        }`}
                      />
                      {health.llmConfigured ? 'Gemini Live · MCP Ready' : 'MCP Ready'}
                    </div>
                  </div>

                  <div className="relative -mt-16 px-6 pb-8 sm:px-10">
                    <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-accent-soft">
                      Cravings, decoded. Orders, handled.
                    </p>
                    <h1 className="mt-2 font-display text-4xl leading-[1.04] text-ink sm:text-[56px]">
                      Your cravings have a co-pilot.
                    </h1>
                    <p className="mt-3 max-w-xl text-sm leading-relaxed text-ink-secondary">
                      An intelligent food commerce workspace where AI discovers dishes, verifies
                      every diet &amp; allergen constraint, and executes orders safely through MCP.
                    </p>

                    <div className="mt-7 flex flex-wrap gap-3">
                      <button
                        onClick={() => setAuthOpen(true)}
                        className="inline-flex items-center gap-2 rounded-xl bg-accent px-6 py-3 text-xs font-bold uppercase tracking-[0.08em] text-[#111218] shadow-glow transition hover:bg-accent-hover"
                      >
                        Start with Genie
                        <ArrowRight className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => setView('explore')}
                        className="inline-flex items-center gap-2 rounded-xl border border-line bg-elevated px-6 py-3 text-xs font-semibold text-ink transition hover:border-accent/40 hover:bg-card"
                      >
                        Explore 120 Restaurants
                      </button>
                    </div>

                    <div className="mt-9 grid grid-cols-1 gap-3 border-t border-line-subtle pt-6 sm:grid-cols-3">
                      {[
                        {
                          icon: Terminal,
                          title: '8 Remote MCP Tools',
                          body: 'Streamable HTTP /mcp with Bearer JWT auth for Claude, Cursor, and MCP Inspector.',
                        },
                        {
                          icon: ShieldCheck,
                          title: 'Verified Food Safety',
                          body: 'Server-enforced veg/jain/egg diets, allergen guards, >₹2,000 double confirm, anti-injection.',
                        },
                        {
                          icon: UtensilsCrossed,
                          title: '6 Cities · 3,000 Dishes',
                          body: 'Editorial discovery with Haversine ETAs, spice meters, and live order tracking.',
                        },
                      ].map(({ icon: Icon, title, body }) => (
                        <div
                          key={title}
                          className="rounded-2xl border border-line-subtle bg-elevated/50 p-4"
                        >
                          <Icon className="mb-2 h-4.5 w-4.5 text-accent" />
                          <h3 className="text-xs font-bold text-ink">{title}</h3>
                          <p className="mt-1 text-[11px] leading-relaxed text-ink-muted">{body}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          ) : view === 'chat' && user && token ? (
            <ChatPanel
              token={token}
              user={user}
              resetSignal={chatResetSignal}
              onCartChanged={loadCart}
              onPreviewReceived={setExternalPreview}
              onOrderPlaced={handleOrderPlaced}
              onToast={pushToast}
            />
          ) : view === 'explore' || view === 'cuisines' ? (
            <RestaurantExplorer
              token={token}
              user={user}
              initialCuisineMode={view === 'cuisines'}
              onAddToCart={handleAddToCart}
              onRequireAuth={() => setAuthOpen(true)}
              onToast={pushToast}
            />
          ) : (view === 'orders' || view === 'history') && token ? (
            <OrderTracker
              token={token}
              orders={orders}
              mode={view === 'history' ? 'history' : 'active'}
              onRefresh={loadOrders}
              onOrderUpdated={handleOrderUpdated}
              onToast={pushToast}
            />
          ) : null}
        </main>
      </div>

      {/* RIGHT: Persistent Live Order Workspace (Desktop xl+) */}
      <aside className="hidden h-screen w-[336px] shrink-0 border-l border-line-subtle xl:block">
        <OrderWorkspace
          token={token}
          user={user}
          cart={cart}
          externalPreview={externalPreview}
          onClearExternalPreview={() => setExternalPreview(null)}
          onCartUpdated={setCart}
          onOrderPlaced={handleOrderPlaced}
          onToast={pushToast}
          onRequireAuth={() => setAuthOpen(true)}
        />
      </aside>

      {/* Tablet/Laptop Floating Order Pill (shown below xl when cart has items) */}
      {user && (cart?.item_count || 0) > 0 && !mobileCartOpen && (
        <button
          onClick={() => setMobileCartOpen(true)}
          className="fixed bottom-5 right-5 z-30 hidden items-center gap-2.5 rounded-full bg-accent px-5 py-3 text-xs font-bold text-[#111218] shadow-glow transition hover:bg-accent-hover lg:flex xl:hidden"
        >
          <ShoppingBag className="h-4 w-4" />
          <span>Your Order · {cart?.item_count}</span>
          <span className="tabular-nums">₹{cart?.total}</span>
        </button>
      )}

      {/* Mobile / Tablet Order Drawer */}
      {mobileCartOpen && (
        <div className="fixed inset-0 z-50 flex items-end justify-end bg-black/70 backdrop-blur-sm sm:items-stretch xl:hidden">
          <div
            className="fixed inset-0"
            onClick={() => setMobileCartOpen(false)}
          />
          <div className="relative z-10 h-[86vh] w-full overflow-hidden rounded-t-3xl border-t border-line bg-surface shadow-elevated animate-slide-up sm:h-full sm:max-w-sm sm:rounded-none sm:border-l sm:border-t-0">
            <OrderWorkspace
              token={token}
              user={user}
              cart={cart}
              externalPreview={externalPreview}
              onClearExternalPreview={() => setExternalPreview(null)}
              onCartUpdated={setCart}
              onOrderPlaced={handleOrderPlaced}
              onToast={pushToast}
              onRequireAuth={() => {
                setMobileCartOpen(false);
                setAuthOpen(true);
              }}
              onCloseMobile={() => setMobileCartOpen(false)}
            />
          </div>
        </div>
      )}

      {/* Modals */}
      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthenticated={handleAuthenticated}
      />

      {token && user && (
        <ProfileModal
          open={profileOpen}
          onClose={() => setProfileOpen(false)}
          token={token}
          user={user}
          onUpdated={(u) => {
            setSession(token, u);
            refreshUser();
            loadCart();
          }}
          onToast={pushToast}
        />
      )}

      {/* Toast Notifications */}
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
