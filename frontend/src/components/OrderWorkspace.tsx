import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Loader2,
  Minus,
  Plus,
  ShieldAlert,
  ShieldCheck,
  ShoppingBag,
  Trash2,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type { Cart, Order, OrderPreview, User } from '../types';
import { EMPTY_ORDER_IMAGE } from '../utils/cuisineImages';

interface OrderWorkspaceProps {
  token: string | null;
  user: User | null;
  cart: Cart | null;
  externalPreview: OrderPreview | null;
  onClearExternalPreview: () => void;
  onCartUpdated: (cart: Cart) => void;
  onOrderPlaced: (order: Order) => void;
  onToast: (type: 'success' | 'error' | 'info' | 'warning', message: string) => void;
  onRequireAuth: () => void;
  onCloseMobile?: () => void;
}

export const OrderWorkspace: React.FC<OrderWorkspaceProps> = ({
  token,
  user,
  cart,
  externalPreview,
  onClearExternalPreview,
  onCartUpdated,
  onOrderPlaced,
  onToast,
  onRequireAuth,
  onCloseMobile,
}) => {
  const [localPreview, setLocalPreview] = useState<OrderPreview | null>(null);
  const [highValueAck, setHighValueAck] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activePreview = localPreview || externalPreview;

  const clearPreviewState = () => {
    setLocalPreview(null);
    setHighValueAck(false);
    onClearExternalPreview();
  };

  const updateQty = async (itemId: string, qty: number) => {
    if (!token) return onRequireAuth();
    setError(null);
    clearPreviewState();
    try {
      const updated =
        qty <= 0
          ? await api.removeCartItem(token, itemId)
          : await api.updateCartItem(token, itemId, qty);
      onCartUpdated(updated);
      if (qty <= 0) onToast('info', 'Item removed from order.');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to update cart.';
      setError(msg);
      onToast('error', msg);
    }
  };

  const handleClear = async () => {
    if (!token) return;
    setError(null);
    clearPreviewState();
    try {
      const updated = await api.clearCart(token);
      onCartUpdated(updated);
      onToast('info', 'Order cart cleared.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not clear cart.');
    }
  };

  const handlePreview = async () => {
    if (!token) return onRequireAuth();
    setBusy(true);
    setError(null);
    setHighValueAck(false);
    try {
      const p = await api.previewOrder(token);
      setLocalPreview(p);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Could not preview order.';
      setError(msg);
      onToast('error', msg);
    } finally {
      setBusy(false);
    }
  };

  const handlePlaceOrder = async () => {
    if (!token || !activePreview) return;
    setBusy(true);
    setError(null);
    try {
      const order = await api.placeOrder(token, activePreview.confirmation_id, highValueAck);
      clearPreviewState();
      const freshCart = await api.getCart(token);
      onCartUpdated(freshCart);
      onOrderPlaced(order);
      onToast('success', `Order ${order.id} placed with ${order.restaurant_name}!`);
      onCloseMobile?.();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to place order.';
      setError(msg);
      onToast('error', msg);
    } finally {
      setBusy(false);
    }
  };

  const expiryLabel = activePreview?.expires_at
    ? new Date(activePreview.expires_at).toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
      })
    : null;

  return (
    <div className="flex h-full flex-col bg-surface text-ink">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-line-subtle px-5 py-4">
        <div className="flex items-center gap-2.5">
          <ShoppingBag className="h-4 w-4 text-accent" />
          <h2 className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink">
            {activePreview ? 'Confirm Order' : 'Your Order'}
          </h2>
          {cart && cart.item_count > 0 && !activePreview && (
            <span className="rounded-full bg-accent/15 px-2 py-0.5 font-mono text-[10px] font-bold text-accent-soft ring-1 ring-accent/30">
              {cart.item_count}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          {activePreview && (
            <button
              onClick={clearPreviewState}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-medium text-ink-secondary hover:bg-elevated hover:text-ink"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Edit
            </button>
          )}
          {onCloseMobile && (
            <button
              onClick={onCloseMobile}
              className="rounded-lg p-1 text-ink-muted hover:bg-elevated hover:text-ink"
              aria-label="Close order drawer"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto px-5 py-4">
        {error && (
          <div className="mb-3 flex items-start gap-2 rounded-xl border border-err/30 bg-err/10 px-3 py-2.5 text-xs text-err">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Confirmation Receipt State */}
        {activePreview ? (
          <div className="space-y-4 animate-fade-up">
            <div className="rounded-2xl border border-accent/35 bg-gradient-to-b from-accent/10 to-elevated p-4">
              <div className="mb-2 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-[0.14em] text-accent-soft">
                  <CheckCircle2 className="h-3.5 w-3.5 text-ok" />
                  Preview Verified
                </span>
                <span className="font-mono text-[10px] text-ink-muted">
                  {activePreview.confirmation_id}
                </span>
              </div>
              <div className="text-base font-bold text-ink">{activePreview.restaurant.name}</div>
              <p className="text-xs text-ink-secondary">
                {activePreview.restaurant.cuisine} · {activePreview.restaurant.city}
              </p>

              <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-ink-secondary">
                <span className="inline-flex items-center gap-1 rounded-lg bg-canvas/60 px-2 py-1 tabular-nums">
                  <Clock className="h-3.5 w-3.5 text-accent-soft" />
                  {activePreview.eta_minutes} min · {activePreview.distance_km} km
                </span>
                {expiryLabel && (
                  <span className="inline-flex items-center gap-1 rounded-lg bg-canvas/60 px-2 py-1 font-mono text-[10px]">
                    Expires {expiryLabel}
                  </span>
                )}
              </div>
            </div>

            <div className="space-y-2 rounded-2xl border border-line-subtle bg-elevated/60 p-3.5">
              {activePreview.items.map((it) => (
                <div key={it.id} className="flex items-start justify-between gap-2 text-xs">
                  <div className="min-w-0">
                    <div className="truncate font-medium text-ink">
                      <span className="font-mono text-accent-soft">{it.quantity}×</span>{' '}
                      {it.dish_name}
                    </div>
                    <div className="text-[10px] text-ink-muted tabular-nums">
                      ₹{it.unit_price} each
                    </div>
                  </div>
                  <span className="shrink-0 font-semibold text-ink tabular-nums">
                    ₹{it.line_total}
                  </span>
                </div>
              ))}
              <div className="mt-2 flex items-center justify-between border-t border-line-subtle pt-2.5 text-sm font-bold text-ink">
                <span>Total</span>
                <span className="tabular-nums text-accent-soft">₹{activePreview.total}</span>
              </div>
            </div>

            {/* Verified Constraints */}
            {user && (
              <div className="rounded-xl border border-ok/20 bg-ok/[0.06] px-3 py-2.5 text-[11px] text-ok">
                <div className="flex items-center gap-1.5 font-semibold">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Safety Validated
                </div>
                <p className="mt-0.5 text-[#AEE8D3]">
                  Diet <span className="capitalize">{user.profile.diet}</span>
                  {user.profile.allergens.length > 0
                    ? ` · Free of ${user.profile.allergens.join(', ')}`
                    : ''}{' '}
                  · Restaurant open
                </p>
              </div>
            )}

            {activePreview.exceeds_budget && (
              <div className="rounded-xl border border-warn/35 bg-warn/10 px-3 py-2 text-[11px] text-warn">
                Exceeds your default budget (₹{activePreview.budget}) by ₹
                {activePreview.overage_amount}.
              </div>
            )}

            {activePreview.requires_high_value_reconfirm && (
              <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-warn/40 bg-warn/10 p-3 text-[11px] text-[#FCEAC6]">
                <input
                  type="checkbox"
                  checked={highValueAck}
                  onChange={(e) => setHighValueAck(e.target.checked)}
                  className="mt-0.5 accent-[#FF7626]"
                />
                <span>
                  <ShieldAlert className="mr-1 inline h-3.5 w-3.5 text-warn" />I explicitly
                  confirm placing this high-value order exceeding ₹
                  {activePreview.high_value_threshold}.
                </span>
              </label>
            )}

            <p className="text-[10px] leading-relaxed text-ink-muted">
              {activePreview.cross_contamination_disclaimer}
            </p>
          </div>
        ) : !user ? (
          /* Signed-out empty state */
          <div className="flex h-full flex-col items-center justify-center py-8 text-center">
            <div className="relative mb-5 h-32 w-32 overflow-hidden rounded-full ring-1 ring-line">
              <img
                src={EMPTY_ORDER_IMAGE}
                alt="Empty ceramic dining plate"
                className="h-full w-full object-cover opacity-90"
              />
            </div>
            <h3 className="font-display text-2xl text-ink">Your next great meal starts here.</h3>
            <p className="mt-1.5 max-w-[220px] text-xs leading-relaxed text-ink-muted">
              Sign in or launch an isolated sandbox session to build your live order.
            </p>
            <button
              onClick={onRequireAuth}
              className="mt-5 rounded-xl bg-accent px-5 py-2.5 text-xs font-semibold text-[#111218] shadow-glow transition hover:bg-accent-hover"
            >
              Start Ordering
            </button>
          </div>
        ) : !cart || cart.items.length === 0 ? (
          /* Signed-in empty cart */
          <div className="flex h-full flex-col items-center justify-center py-8 text-center">
            <div className="relative mb-5 h-36 w-36 overflow-hidden rounded-full ring-1 ring-line shadow-card">
              <img
                src={EMPTY_ORDER_IMAGE}
                alt="Minimal ceramic plate waiting for an order"
                className="h-full w-full object-cover opacity-90"
              />
            </div>
            <h3 className="font-display text-2xl leading-tight text-ink">
              Your next great meal starts here.
            </h3>
            <p className="mt-2 max-w-[230px] text-xs leading-relaxed text-ink-muted">
              Ask Genie for a craving or pick dishes from Discover — every item is checked against
              your diet &amp; allergens.
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-1.5 text-[10px]">
              <span className="inline-flex items-center gap-1 rounded-full border border-ok/25 bg-ok/10 px-2.5 py-1 text-ok capitalize">
                <ShieldCheck className="h-3 w-3" />
                {user.profile.diet}
              </span>
              {user.profile.allergens.length > 0 && (
                <span className="rounded-full border border-err/25 bg-err/10 px-2.5 py-1 capitalize text-err">
                  No {user.profile.allergens.join(', ')}
                </span>
              )}
            </div>
          </div>
        ) : (
          /* Active Cart Items */
          <div className="space-y-4">
            {cart.restaurant && (
              <div className="flex items-start justify-between gap-2 rounded-2xl border border-line-subtle bg-elevated p-3.5">
                <div className="min-w-0">
                  <div className="truncate text-sm font-bold text-ink">{cart.restaurant.name}</div>
                  <div className="mt-0.5 text-[11px] text-ink-secondary">
                    {cart.restaurant.cuisine} · {cart.restaurant.city}
                  </div>
                </div>
                <button
                  onClick={handleClear}
                  className="rounded-lg p-1.5 text-ink-muted transition hover:bg-err/15 hover:text-err"
                  title="Clear order"
                  aria-label="Clear order"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            )}

            {/* Safety Badges */}
            <div className="flex flex-wrap gap-1.5 text-[10px]">
              <span className="inline-flex items-center gap-1 rounded-full bg-ok/10 px-2.5 py-1 font-medium capitalize text-ok ring-1 ring-ok/25">
                <ShieldCheck className="h-3 w-3" />
                {user.profile.diet} compatible
              </span>
              {user.profile.allergens.length > 0 && (
                <span className="rounded-full bg-err/10 px-2.5 py-1 font-medium capitalize text-err ring-1 ring-err/25">
                  No {user.profile.allergens.join(', ')}
                </span>
              )}
            </div>

            {cart.warnings.map((w, i) => (
              <div
                key={i}
                className="rounded-xl border border-warn/30 bg-warn/10 px-3 py-2 text-[11px] text-warn"
              >
                {w}
              </div>
            ))}

            {/* Item Rows */}
            <div className="space-y-2.5">
              {cart.items.map((item) => (
                <div
                  key={item.id}
                  className="rounded-2xl border border-line-subtle bg-card/70 p-3 transition hover:border-line"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`h-2 w-2 shrink-0 rounded-full ${
                            item.veg_type === 'veg'
                              ? 'bg-ok'
                              : item.veg_type === 'egg'
                                ? 'bg-warn'
                                : 'bg-err'
                          }`}
                        />
                        <span className="truncate text-[13px] font-semibold text-ink">
                          {item.dish_name}
                        </span>
                      </div>
                      <div className="mt-0.5 pl-3.5 text-[11px] text-ink-muted tabular-nums">
                        ₹{item.unit_price} each ·{' '}
                        <span className="font-mono text-[10px]">{item.dish_id}</span>
                      </div>
                    </div>
                    <span className="shrink-0 text-sm font-semibold text-ink tabular-nums">
                      ₹{item.line_total}
                    </span>
                  </div>

                  <div className="mt-2.5 flex items-center justify-between pl-3.5">
                    <div className="inline-flex items-center rounded-lg border border-line bg-canvas/70">
                      <button
                        onClick={() => updateQty(item.id, item.quantity - 1)}
                        className="p-1.5 text-ink-secondary transition hover:text-accent"
                        aria-label="Decrease quantity"
                      >
                        <Minus className="h-3 w-3" />
                      </button>
                      <span className="w-7 text-center font-mono text-xs font-semibold text-ink tabular-nums">
                        {item.quantity}
                      </span>
                      <button
                        onClick={() => updateQty(item.id, item.quantity + 1)}
                        className="p-1.5 text-ink-secondary transition hover:text-accent"
                        aria-label="Increase quantity"
                      >
                        <Plus className="h-3 w-3" />
                      </button>
                    </div>
                    <button
                      onClick={() => updateQty(item.id, 0)}
                      className="text-[11px] font-medium text-ink-muted transition hover:text-err"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
            </div>

            {/* ETA Summary */}
            <div className="rounded-xl border border-line-subtle bg-elevated/60 p-3 text-xs">
              <div className="flex items-center justify-between text-ink-secondary">
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5 text-accent-soft" />
                  Estimated delivery
                </span>
                <span className="font-semibold text-ink tabular-nums">
                  {cart.estimated_eta_minutes} min
                  {cart.distance_km !== null ? ` · ${cart.distance_km} km` : ''}
                </span>
              </div>
              {cart.location_note && (
                <p className="mt-1.5 text-[10px] leading-relaxed text-ink-muted">
                  {cart.location_note}
                </p>
              )}
            </div>

            <p className="text-[10px] leading-relaxed text-ink-muted">
              {cart.cross_contamination_disclaimer}
            </p>
          </div>
        )}
      </div>

      {/* Footer CTA */}
      {user && (activePreview || (cart && cart.items.length > 0)) && (
        <div className="border-t border-line-subtle bg-surface px-5 py-4">
          <div className="mb-3 flex items-baseline justify-between">
            <span className="text-xs font-medium text-ink-secondary">Subtotal</span>
            <span className="text-xl font-bold tracking-tight text-ink tabular-nums">
              ₹{activePreview ? activePreview.total : cart?.total}
            </span>
          </div>

          {activePreview ? (
            <button
              disabled={busy || (activePreview.requires_high_value_reconfirm && !highValueAck)}
              onClick={handlePlaceOrder}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-ok py-3 text-xs font-bold uppercase tracking-[0.08em] text-[#0D1A15] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-45"
            >
              {busy ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle2 className="h-4 w-4" />
              )}
              {busy ? 'Placing Order...' : `Confirm & Place · ₹${activePreview.total}`}
            </button>
          ) : (
            <button
              disabled={busy}
              onClick={handlePreview}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-accent py-3 text-xs font-bold uppercase tracking-[0.08em] text-[#111218] shadow-glow transition hover:bg-accent-hover disabled:opacity-50"
            >
              {busy && <Loader2 className="h-4 w-4 animate-spin" />}
              {busy ? 'Validating Safety...' : 'Preview Order'}
            </button>
          )}
        </div>
      )}
    </div>
  );
};
