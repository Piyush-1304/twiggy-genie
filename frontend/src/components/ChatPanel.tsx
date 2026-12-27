import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowUp,
  CheckCircle2,
  Clock,
  History,
  Loader2,
  MessageSquarePlus,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { api } from '../api/client';
import type {
  ChatMessage,
  ConversationSummary,
  Order,
  OrderPreview,
  ToolTraceItem,
  User,
} from '../types';
import { HERO_FEAST_IMAGE } from '../utils/cuisineImages';
import { GenieActivity } from './GenieActivity';
import { MarkdownText } from './MarkdownText';

interface ChatPanelProps {
  token: string;
  user: User;
  resetSignal: number;
  onCartChanged: () => void;
  onPreviewReceived: (preview: OrderPreview) => void;
  onOrderPlaced: (order: Order) => void;
  onToast: (type: 'success' | 'error' | 'info' | 'warning', message: string) => void;
}

const WELCOME_PROMPTS = [
  'Find spicy vegetarian food under ₹300.',
  'Get me a Jain-friendly lunch.',
  'Something healthy, high-rated and quick.',
  'Find dinner for two without peanuts.',
];

export const ChatPanel: React.FC<ChatPanelProps> = ({
  token,
  user,
  resetSignal,
  onCartChanged,
  onPreviewReceived,
  onOrderPlaced,
  onToast,
}) => {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [streamingText, setStreamingText] = useState('');
  const [liveTraces, setLiveTraces] = useState<ToolTraceItem[]>([]);
  const [highValueChecked, setHighValueChecked] = useState<Record<string, boolean>>({});
  const [confirmedIds, setConfirmedIds] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingText, statusNote, liveTraces.length]);

  useEffect(() => {
    if (resetSignal > 0) {
      setConversationId(null);
      setMessages([]);
      setLiveTraces([]);
      setStreamingText('');
      setStatusNote(null);
      setError(null);
      setInput('');
    }
  }, [resetSignal]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const list = await api.listConversations(token);
        if (active) setConversations(list);
      } catch {
        // ignore initial fetch error
      }
    })();
    return () => {
      active = false;
    };
  }, [token]);

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, [input]);

  const loadConversation = async (id: string) => {
    try {
      const detail = await api.getConversation(token, id);
      setConversationId(detail.id);
      setMessages(detail.messages);
      setHistoryOpen(false);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load conversation.');
    }
  };

  const startNewChat = () => {
    setConversationId(null);
    setMessages([]);
    setLiveTraces([]);
    setStreamingText('');
    setStatusNote(null);
    setError(null);
    setHistoryOpen(false);
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || streaming) return;

    setInput('');
    setError(null);
    setStreaming(true);
    setStatusNote('Decoding your craving...');
    setStreamingText('');
    setLiveTraces([]);

    const tempUserMsg: ChatMessage = {
      id: `tmp-user-${Date.now()}`,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    const accumulatedTraces: ToolTraceItem[] = [];
    let activeConvId = conversationId;
    let assistantText = '';
    let latestPreview: OrderPreview | undefined;
    let latestOrder: Order | undefined;

    try {
      await api.streamChat(
        token,
        { message: text, conversation_id: activeConvId },
        (event, data) => {
          if (event === 'meta') {
            if (typeof data.conversation_id === 'string') {
              activeConvId = data.conversation_id;
              setConversationId(activeConvId);
            }
          } else if (event === 'status') {
            setStatusNote(String(data.message || 'Thinking...'));
          } else if (event === 'tool_start') {
            const toolName = String(data.tool_name || 'tool');
            setStatusNote(`Running ${toolName}...`);
            accumulatedTraces.push({
              tool_name: toolName,
              arguments: (data.arguments as Record<string, unknown>) || {},
              status: 'running',
              duration_ms: 0,
              result_summary: null,
            });
            setLiveTraces([...accumulatedTraces]);
          } else if (event === 'tool_result') {
            const trace = data as unknown as ToolTraceItem;
            const idx = accumulatedTraces.findIndex(
              (t) => t.tool_name === trace.tool_name && t.status === 'running'
            );
            if (idx >= 0) {
              accumulatedTraces[idx] = trace;
            } else {
              accumulatedTraces.push(trace);
            }
            setLiveTraces([...accumulatedTraces]);
            if (trace.tool_name === 'add_to_cart' && trace.status === 'ok') {
              onCartChanged();
              onToast('success', 'Order updated by Genie.');
            }
          } else if (event === 'preview') {
            latestPreview = data as unknown as OrderPreview;
            onPreviewReceived(latestPreview);
          } else if (event === 'order') {
            latestOrder = data as unknown as Order;
            if (latestOrder.confirmation_id) {
              setConfirmedIds((prev) => ({
                ...prev,
                [latestOrder!.confirmation_id!]: latestOrder!.id,
              }));
            }
            onCartChanged();
            onOrderPlaced(latestOrder);
            onToast('success', `Order ${latestOrder.id} placed!`);
          } else if (event === 'token') {
            assistantText += String(data.text || '');
            setStreamingText(assistantText);
          } else if (event === 'error') {
            setError(String(data.message || 'Agent error'));
          } else if (event === 'done') {
            const content = String(data.content || assistantText);
            const finalTraces = (data.tool_traces as ToolTraceItem[]) || accumulatedTraces;
            const assistantMsg: ChatMessage = {
              id: String(data.message_id || `ast-${Date.now()}`),
              role: 'assistant',
              content,
              tool_traces: finalTraces,
              metadata_json:
                latestPreview || latestOrder
                  ? { preview: latestPreview, order: latestOrder }
                  : null,
              created_at: new Date().toISOString(),
            };
            setMessages((prev) => [...prev, assistantMsg]);
            setStreamingText('');
            setLiveTraces([]);
            setStatusNote(null);
          }
        }
      );

      const list = await api.listConversations(token);
      setConversations(list);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to reach Twiggy Genie.';
      setError(msg);
      onToast('error', msg);
      setStatusNote(null);
    } finally {
      setStreaming(false);
    }
  };

  const confirmOrderFromCard = async (preview: OrderPreview) => {
    if (preview.requires_high_value_reconfirm && !highValueChecked[preview.confirmation_id]) {
      onToast(
        'warning',
        `Please check the box confirming this order exceeds ₹${preview.high_value_threshold}.`
      );
      return;
    }
    setError(null);
    try {
      const order = await api.placeOrder(
        token,
        preview.confirmation_id,
        Boolean(highValueChecked[preview.confirmation_id])
      );
      setConfirmedIds((prev) => ({ ...prev, [preview.confirmation_id]: order.id }));
      onCartChanged();
      onOrderPlaced(order);
      onToast('success', `Order ${order.id} confirmed!`);
      setMessages((prev) => [
        ...prev,
        {
          id: `ord-${Date.now()}`,
          role: 'assistant',
          content: `**Order confirmed!** Your order \`${order.id}\` from **${order.restaurant_name}** (₹${order.total_amount}) is now **${order.status}**. Estimated delivery: **${order.eta_minutes} minutes**.`,
          metadata_json: { order },
          created_at: new Date().toISOString(),
        },
      ]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Order placement failed.';
      setError(msg);
      onToast('error', msg);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const isWelcome = messages.length === 0 && !streaming;

  return (
    <div className="relative flex h-full flex-col overflow-hidden bg-canvas bg-radial-ember">
      {/* Subtle Top Bar inside Concierge */}
      <div className="flex h-14 shrink-0 items-center justify-between border-b border-line-subtle px-5">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-6 w-6 items-center justify-center rounded-md bg-accent/15 text-accent">
            <Sparkles className="h-3.5 w-3.5" />
          </div>
          <span className="truncate text-xs font-semibold text-ink">
            {conversationId
              ? conversations.find((c) => c.id === conversationId)?.title || 'Genie Conversation'
              : 'Genie AI Concierge'}
          </span>
        </div>

        <div className="relative flex items-center gap-1.5">
          {conversations.length > 0 && (
            <button
              onClick={() => setHistoryOpen((o) => !o)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line-subtle bg-surface px-2.5 py-1.5 text-[11px] font-medium text-ink-secondary transition hover:border-line hover:text-ink"
            >
              <History className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Threads</span>
              <span className="rounded bg-elevated px-1 font-mono text-[9px] text-ink-muted">
                {conversations.length}
              </span>
            </button>
          )}
          <button
            onClick={startNewChat}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line-subtle bg-surface px-2.5 py-1.5 text-[11px] font-medium text-ink-secondary transition hover:border-accent/40 hover:text-ink"
            title="Start new conversation"
          >
            <MessageSquarePlus className="h-3.5 w-3.5 text-accent-soft" />
            <span className="hidden sm:inline">New</span>
          </button>

          {historyOpen && (
            <div className="absolute right-0 top-full z-40 mt-2 w-72 overflow-hidden rounded-2xl border border-line bg-elevated shadow-elevated animate-fade-up">
              <div className="border-b border-line-subtle px-3.5 py-2.5 text-[10px] font-bold uppercase tracking-[0.14em] text-ink-muted">
                Recent Conversations
              </div>
              <div className="max-h-64 overflow-y-auto p-1.5">
                {conversations.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => loadConversation(c.id)}
                    className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs transition ${
                      c.id === conversationId
                        ? 'bg-accent/15 text-ink'
                        : 'text-ink-secondary hover:bg-card hover:text-ink'
                    }`}
                  >
                    <span className="truncate pr-2">{c.title}</span>
                    <span className="shrink-0 font-mono text-[9px] text-ink-muted">
                      {new Date(c.updated_at).toLocaleDateString()}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Main Message Stream or Editorial Welcome */}
      <div className="flex-1 overflow-y-auto">
        {isWelcome ? (
          <div className="mx-auto flex h-full max-w-2xl flex-col justify-center px-5 py-8">
            {/* Atmospheric Hero Card */}
            <div className="relative overflow-hidden rounded-3xl border border-line-subtle bg-surface shadow-elevated animate-fade-up">
              <div className="relative h-48 w-full sm:h-56">
                <img
                  src={HERO_FEAST_IMAGE}
                  alt="Editorial Indian feast on matte charcoal slate"
                  className="h-full w-full object-cover"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-surface via-surface/55 to-transparent" />
                <div className="absolute left-5 top-4 inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-black/45 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-accent-soft backdrop-blur-md">
                  <Sparkles className="h-3 w-3 text-accent" />
                  Powered by MCP · 8 Live Tools
                </div>
              </div>

              <div className="relative -mt-12 px-6 pb-7 sm:px-8">
                <h1 className="font-display text-4xl leading-[1.06] tracking-[-0.01em] text-ink sm:text-[50px]">
                  Your cravings have a co-pilot.
                </h1>
                <p className="mt-3 max-w-lg text-[13.5px] leading-relaxed text-ink-secondary">
                  Tell Genie what you&apos;re in the mood for. It finds the right food, checks every{' '}
                  <span className="capitalize text-ink">{user.profile.diet}</span> &amp; allergen
                  constraint in <span className="text-ink">{user.profile.city}</span>, and handles
                  the ordering.
                </p>

                <div className="mt-6 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {WELCOME_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      onClick={() => {
                        setInput(prompt);
                        textareaRef.current?.focus();
                      }}
                      className="group flex items-center justify-between gap-2 rounded-xl border border-line-subtle bg-elevated/80 px-3.5 py-2.5 text-left text-xs text-ink-secondary transition hover:border-accent/45 hover:bg-card hover:text-ink"
                    >
                      <span>{prompt}</span>
                      <ArrowUp className="h-3.5 w-3.5 shrink-0 rotate-45 text-ink-muted transition group-hover:text-accent" />
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-5 px-4 py-6 sm:px-6">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`animate-fade-up ${
                  msg.role === 'user' ? 'flex justify-end' : 'flex items-start gap-3'
                }`}
              >
                {msg.role === 'assistant' && (
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-soft text-[#111218] shadow-glow">
                    <Sparkles className="h-4 w-4" />
                  </div>
                )}

                <div
                  className={`min-w-0 ${
                    msg.role === 'user' ? 'max-w-[82%]' : 'flex-1 space-y-2.5'
                  }`}
                >
                  {msg.role === 'assistant' && msg.tool_traces && msg.tool_traces.length > 0 && (
                    <GenieActivity traces={msg.tool_traces} compact />
                  )}

                  {msg.role === 'user' ? (
                    <div className="rounded-2xl rounded-br-md border border-line bg-elevated px-4 py-2.5 text-[13.5px] leading-relaxed text-ink">
                      {msg.content}
                    </div>
                  ) : (
                    <div className="rounded-2xl rounded-tl-md border border-line-subtle bg-surface px-4 py-3.5">
                      <MarkdownText text={msg.content} />
                    </div>
                  )}

                  {/* Inline Order Preview Card */}
                  {msg.metadata_json?.preview && (
                    <div className="overflow-hidden rounded-2xl border border-accent/35 bg-gradient-to-b from-accent/10 to-surface p-4 shadow-card">
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[10px] font-bold uppercase tracking-[0.14em] text-accent-soft">
                          Order Preview · Confirmation Required
                        </span>
                        <span className="font-mono text-[10px] text-ink-muted">
                          {msg.metadata_json.preview.confirmation_id}
                        </span>
                      </div>

                      <div className="text-sm font-bold text-ink">
                        {msg.metadata_json.preview.restaurant.name}
                      </div>
                      <div className="mt-2 space-y-1 text-xs text-ink-secondary">
                        {msg.metadata_json.preview.items.map((it) => (
                          <div key={it.id} className="flex justify-between gap-2">
                            <span>
                              <span className="font-mono text-accent-soft">{it.quantity}×</span>{' '}
                              {it.dish_name}
                            </span>
                            <span className="tabular-nums text-ink">₹{it.line_total}</span>
                          </div>
                        ))}
                        <div className="flex justify-between border-t border-line-subtle pt-2 text-sm font-bold text-ink">
                          <span>Total</span>
                          <span className="tabular-nums text-accent-soft">
                            ₹{msg.metadata_json.preview.total}
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5 pt-1 text-[11px] text-ink-muted tabular-nums">
                          <Clock className="h-3.5 w-3.5 text-accent-soft" />
                          ETA {msg.metadata_json.preview.eta_minutes} mins (
                          {msg.metadata_json.preview.distance_km} km)
                        </div>
                      </div>

                      {msg.metadata_json.preview.exceeds_budget && (
                        <div className="mt-2.5 rounded-xl border border-warn/30 bg-warn/10 px-3 py-1.5 text-[11px] text-warn">
                          Exceeds default budget (₹{msg.metadata_json.preview.budget}) by ₹
                          {msg.metadata_json.preview.overage_amount}.
                        </div>
                      )}

                      {msg.metadata_json.preview.requires_high_value_reconfirm &&
                        !confirmedIds[msg.metadata_json.preview.confirmation_id] && (
                          <label className="mt-2.5 flex cursor-pointer items-start gap-2 rounded-xl border border-warn/40 bg-warn/10 p-2.5 text-[11px] text-[#FCEAC6]">
                            <input
                              type="checkbox"
                              className="mt-0.5 accent-[#FF7626]"
                              checked={Boolean(
                                highValueChecked[msg.metadata_json.preview.confirmation_id]
                              )}
                              onChange={(e) =>
                                setHighValueChecked((prev) => ({
                                  ...prev,
                                  [msg.metadata_json!.preview!.confirmation_id]: e.target.checked,
                                }))
                              }
                            />
                            <span>
                              <ShieldAlert className="mr-1 inline h-3.5 w-3.5 text-warn" />I
                              explicitly confirm this order exceeds ₹
                              {msg.metadata_json.preview.high_value_threshold}.
                            </span>
                          </label>
                        )}

                      {confirmedIds[msg.metadata_json.preview.confirmation_id] ? (
                        <div className="mt-3 flex items-center justify-center gap-1.5 rounded-xl bg-ok/15 py-2.5 text-xs font-semibold text-ok ring-1 ring-ok/30">
                          <CheckCircle2 className="h-4 w-4" />
                          Order Confirmed ({confirmedIds[msg.metadata_json.preview.confirmation_id]})
                        </div>
                      ) : (
                        <button
                          onClick={() => confirmOrderFromCard(msg.metadata_json!.preview!)}
                          className="mt-3 w-full rounded-xl bg-accent py-2.5 text-xs font-bold uppercase tracking-[0.08em] text-[#111218] shadow-glow transition hover:bg-accent-hover"
                        >
                          Confirm &amp; Place Order · ₹{msg.metadata_json.preview.total}
                        </button>
                      )}
                    </div>
                  )}

                  {/* Inline Placed Order Card */}
                  {msg.metadata_json?.order && (
                    <div className="rounded-2xl border border-ok/30 bg-ok/[0.08] p-3.5 text-xs text-[#D7F7EB]">
                      <div className="flex items-center gap-2 font-semibold text-ok">
                        <CheckCircle2 className="h-4 w-4" />
                        Order Confirmed ·{' '}
                        <span className="font-mono">{msg.metadata_json.order.id}</span>
                      </div>
                      <p className="mt-1 text-[11px] text-[#B7EBD8] tabular-nums">
                        {msg.metadata_json.order.restaurant_name} · ₹
                        {msg.metadata_json.order.total_amount} · Status:{' '}
                        <strong>{msg.metadata_json.order.status}</strong> · ETA{' '}
                        {msg.metadata_json.order.eta_minutes} mins
                      </p>
                    </div>
                  )}
                </div>
              </div>
            ))}

            {/* Active Streaming Turn + Live GENIE ACTIVITY */}
            {streaming && (
              <div className="flex items-start gap-3 animate-fade-up">
                <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-soft text-[#111218] shadow-glow">
                  <Loader2 className="h-4 w-4 animate-spin" />
                </div>
                <div className="min-w-0 flex-1 space-y-2.5">
                  {liveTraces.length > 0 && <GenieActivity traces={liveTraces} defaultExpanded />}

                  {streamingText ? (
                    <div className="rounded-2xl rounded-tl-md border border-line-subtle bg-surface px-4 py-3.5">
                      <MarkdownText text={streamingText} />
                    </div>
                  ) : (
                    <div className="inline-flex items-center gap-2 rounded-full border border-line-subtle bg-surface px-3.5 py-2 text-xs text-ink-secondary">
                      <span className="flex gap-1">
                        <span className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse" />
                        <span
                          className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse"
                          style={{ animationDelay: '0.15s' }}
                        />
                        <span
                          className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse"
                          style={{ animationDelay: '0.3s' }}
                        />
                      </span>
                      <span>{statusNote || 'Thinking...'}</span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {error && (
              <div className="flex items-start gap-2 rounded-xl border border-err/30 bg-err/10 px-4 py-3 text-xs text-err">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Prominent Premium Composer */}
      <div className="shrink-0 border-t border-line-subtle bg-canvas/90 px-4 pt-3 pb-4 backdrop-blur-md sm:px-6">
        <div className="mx-auto max-w-3xl">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="group relative flex items-end gap-2 rounded-2xl border border-line bg-surface p-2 transition focus-within:border-accent/65 focus-within:shadow-glow"
          >
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={streaming}
              placeholder="Ask Genie — e.g. “Spicy veg under ₹300”..."
              className="max-h-36 flex-1 resize-none overflow-hidden bg-transparent px-3 py-2 text-[13.5px] leading-relaxed text-ink placeholder:truncate placeholder:text-ink-muted focus:outline-none disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              aria-label="Send message"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent text-[#111218] transition hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-elevated disabled:text-ink-muted"
            >
              {streaming ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <ArrowUp className="h-4 w-4 stroke-[2.5]" />
              )}
            </button>
          </form>
          <div className="mt-2 flex items-center justify-between px-1 text-[10px] text-ink-muted">
            <span>Enter to send · Shift+Enter for new line</span>
            <span>All safety checks verified server-side over MCP</span>
          </div>
        </div>
      </div>
    </div>
  );
};
