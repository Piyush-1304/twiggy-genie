import React, { useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  Clock,
  FastForward,
  RefreshCw,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import type { Order } from '../types';

interface OrderTrackerProps {
  token: string;
  orders: Order[];
  mode?: 'active' | 'history';
  onRefresh: () => Promise<void>;
  onOrderUpdated: (order: Order) => void;
  onToast: (type: 'success' | 'error' | 'info' | 'warning', message: string) => void;
}

const STEPS = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED'] as const;

export const OrderTracker: React.FC<OrderTrackerProps> = ({
  token,
  orders,
  mode = 'active',
  onRefresh,
  onOrderUpdated,
  onToast,
}) => {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const visibleOrders =
    mode === 'history'
      ? orders
      : orders.filter((o) => o.status !== 'DELIVERED' && o.status !== 'CANCELLED');

  const displayList = visibleOrders.length > 0 || mode === 'history' ? visibleOrders : orders;

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  const handleAdvance = async (orderId: string) => {
    setBusyId(orderId);
    try {
      const updated = await api.advanceOrder(token, orderId);
      onOrderUpdated(updated);
      onToast('success', `${orderId} advanced to ${updated.status.replace(/_/g, ' ')}.`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Failed to advance order.');
    } finally {
      setBusyId(null);
    }
  };

  const handleCancel = async (orderId: string) => {
    setBusyId(orderId);
    try {
      const updated = await api.cancelOrder(token, orderId);
      onOrderUpdated(updated);
      onToast('info', `${orderId} cancelled.`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Failed to cancel order.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-canvas">
      <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-accent-soft">
              {mode === 'history' ? 'Archive' : 'Live Fulfillment'}
            </p>
            <h1 className="mt-1 font-display text-4xl text-ink">
              {mode === 'history' ? 'Order History.' : 'Your Orders.'}
            </h1>
            <p className="mt-1 text-xs text-ink-secondary">
              Track real-time lifecycle stages or step through the deterministic order simulator.
            </p>
          </div>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-ink-secondary transition hover:border-accent/40 hover:text-ink"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {displayList.length === 0 ? (
          <div className="flex flex-col items-center rounded-3xl border border-dashed border-line bg-surface py-16 text-center">
            <ClipboardList className="mb-3 h-9 w-9 text-ink-muted" />
            <p className="text-sm font-medium text-ink">No orders yet</p>
            <p className="mt-1 text-xs text-ink-muted">
              Ask Genie or explore restaurants to place your first confirmed order.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {displayList.map((order) => {
              const isCancelled = order.status === 'CANCELLED';
              const stepIndex = STEPS.indexOf(order.status as (typeof STEPS)[number]);
              const isExpanded = expandedId === order.id;

              return (
                <div
                  key={order.id}
                  className="overflow-hidden rounded-3xl border border-line-subtle bg-surface p-5 shadow-card transition hover:border-line"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-sm font-bold text-ink">{order.id}</span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                            isCancelled
                              ? 'bg-err/15 text-err ring-1 ring-err/30'
                              : order.status === 'DELIVERED'
                                ? 'bg-ok/15 text-ok ring-1 ring-ok/30'
                                : 'bg-accent/15 text-accent-soft ring-1 ring-accent/30'
                          }`}
                        >
                          {order.status.replace(/_/g, ' ')}
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs text-ink-secondary">
                        <span className="font-medium text-ink">{order.restaurant_name}</span> (
                        {order.restaurant_city}) ·{' '}
                        <Clock className="mx-0.5 inline h-3.5 w-3.5 text-accent-soft" />
                        <span className="tabular-nums">
                          ETA {order.eta_minutes}m · {order.distance_km} km
                        </span>
                      </p>
                    </div>
                    <div className="text-right">
                      <div className="text-xl font-bold text-ink tabular-nums">
                        ₹{order.total_amount}
                      </div>
                      <div className="mt-0.5 text-[11px] text-ink-muted tabular-nums">
                        {new Date(order.placed_at).toLocaleString()}
                      </div>
                    </div>
                  </div>

                  {/* Lifecycle Stepper */}
                  {!isCancelled ? (
                    <div className="mt-5 grid grid-cols-5 gap-2">
                      {STEPS.map((st, idx) => {
                        const completed = idx < stepIndex;
                        const active = idx === stepIndex;
                        return (
                          <div key={st} className="text-center">
                            <div className="relative mb-2 flex items-center justify-center">
                              <div
                                className={`h-1.5 w-full rounded-full transition-all duration-500 ${
                                  completed
                                    ? 'bg-ok'
                                    : active
                                      ? 'bg-gradient-to-r from-ok via-accent to-accent-soft shadow-glow'
                                      : 'bg-elevated'
                                }`}
                              />
                            </div>
                            <div
                              className={`text-[9px] font-bold uppercase tracking-[0.08em] ${
                                completed
                                  ? 'text-ok'
                                  : active
                                    ? 'text-accent-soft'
                                    : 'text-ink-muted'
                              }`}
                            >
                              {st.replace(/_/g, ' ')}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="mt-4 flex items-center gap-2 rounded-xl border border-err/25 bg-err/10 px-3 py-2 text-xs text-err">
                      <XCircle className="h-4 w-4 shrink-0" />
                      This order was cancelled.
                    </div>
                  )}

                  {/* Line Items */}
                  <div className="mt-4 space-y-1.5 border-t border-line-subtle pt-3.5 text-xs">
                    {order.items.map((it, i) => (
                      <div
                        key={`${it.dish_id}-${i}`}
                        className="flex items-center justify-between text-ink-secondary"
                      >
                        <span>
                          <span className="font-mono text-accent-soft">{it.quantity}×</span>{' '}
                          <span className="text-ink">{it.dish_name}</span>{' '}
                          <span className="font-mono text-[10px] text-ink-muted">
                            ({it.dish_id})
                          </span>
                        </span>
                        <span className="font-semibold text-ink tabular-nums">
                          ₹{it.line_total}
                        </span>
                      </div>
                    ))}
                  </div>

                  {/* Actions + Expandable History */}
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-line-subtle pt-3.5">
                    <div className="flex flex-wrap items-center gap-2">
                      {order.next_status && (
                        <button
                          disabled={busyId === order.id}
                          onClick={() => handleAdvance(order.id)}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-accent px-3.5 py-2 text-xs font-bold text-[#111218] transition hover:bg-accent-hover disabled:opacity-50"
                        >
                          <FastForward className="h-3.5 w-3.5" />
                          Simulate → {order.next_status.replace(/_/g, ' ')}
                        </button>
                      )}
                      {order.status === 'DELIVERED' && (
                        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ok">
                          <CheckCircle2 className="h-4 w-4" />
                          Delivered
                        </span>
                      )}
                      {order.can_cancel && (
                        <button
                          disabled={busyId === order.id}
                          onClick={() => handleCancel(order.id)}
                          className="inline-flex items-center gap-1.5 rounded-xl border border-err/30 px-3.5 py-2 text-xs font-semibold text-err transition hover:bg-err/10 disabled:opacity-50"
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          Cancel Order
                        </button>
                      )}
                    </div>

                    <button
                      onClick={() => setExpandedId(isExpanded ? null : order.id)}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-ink-muted transition hover:text-ink"
                    >
                      Timeline
                      {isExpanded ? (
                        <ChevronDown className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>

                  {isExpanded && order.status_history && (
                    <div className="mt-3 space-y-2 rounded-2xl border border-line-subtle bg-canvas/60 p-3.5 animate-fade-up">
                      {order.status_history.map((ev, idx) => (
                        <div key={idx} className="flex items-start justify-between gap-3 text-xs">
                          <div>
                            <span className="font-mono text-[10px] font-bold text-accent-soft">
                              {ev.status}
                            </span>
                            {ev.note && (
                              <span className="ml-2 text-[11px] text-ink-secondary">{ev.note}</span>
                            )}
                          </div>
                          <span className="shrink-0 font-mono text-[10px] text-ink-muted">
                            {new Date(ev.at).toLocaleTimeString()}
                          </span>
                        </div>
                      ))}
                      <p className="border-t border-line-subtle pt-2 text-[10px] text-ink-muted">
                        Delivery address: {order.delivery_address}
                      </p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
