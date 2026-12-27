import React, { useState } from 'react';
import {
  CheckCircle2,
  ClipboardList,
  Compass,
  History,
  LogOut,
  Plus,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  UserCircle2,
  UtensilsCrossed,
  Wifi,
  WifiOff,
  X,
  AlertCircle,
} from 'lucide-react';
import { MCP_ENDPOINT_URL } from '../api/client';
import type { SystemHealth } from '../context/AuthContext';
import type { User } from '../types';
import { BrandMark } from './BrandMark';

export type AppView = 'chat' | 'explore' | 'cuisines' | 'orders' | 'history';

interface SidebarProps {
  view: AppView;
  onChangeView: (view: AppView) => void;
  onNewChat: () => void;
  user: User | null;
  activeOrderCount: number;
  health: SystemHealth;
  onRefreshHealth: () => Promise<void>;
  onOpenProfile: () => void;
  onOpenAuth: () => void;
  onLogout: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  view,
  onChangeView,
  onNewChat,
  user,
  activeOrderCount,
  health,
  onRefreshHealth,
  onOpenProfile,
  onOpenAuth,
  onLogout,
  mobileOpen,
  onCloseMobile,
}) => {
  const [statusOpen, setStatusOpen] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const handleNav = (next: AppView) => {
    onChangeView(next);
    onCloseMobile();
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await onRefreshHealth();
    } finally {
      setRefreshing(false);
    }
  };

  const overallHealthy = health.backendOnline && health.llmConfigured && Boolean(user);
  const overallPartial = health.backendOnline && (!health.llmConfigured || !user);

  const initials = user?.name
    ? user.name
        .split(' ')
        .map((p) => p[0])
        .slice(0, 2)
        .join('')
        .toUpperCase()
    : 'TG';

  const navItems: {
    id: AppView;
    label: string;
    icon: React.FC<{ className?: string }>;
    badge?: number;
  }[] = [
    { id: 'chat', label: 'Genie AI', icon: Sparkles },
    { id: 'explore', label: 'Discover', icon: Compass },
    { id: 'cuisines', label: 'Cuisines', icon: UtensilsCrossed },
    { id: 'orders', label: 'My Orders', icon: ClipboardList, badge: activeOrderCount || undefined },
    { id: 'history', label: 'Order History', icon: History },
  ];

  const content = (
    <div className="flex h-full w-full flex-col bg-surface text-ink">
      {/* Top brand + mobile close */}
      <div className="flex items-center justify-between px-4 pt-5 pb-4">
        <button
          onClick={() => handleNav('chat')}
          className="text-left transition hover:opacity-90"
        >
          <BrandMark />
        </button>
        <button
          onClick={onCloseMobile}
          className="rounded-lg p-1.5 text-ink-muted hover:bg-elevated hover:text-ink lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Primary New Chat Action */}
      <div className="px-3 pb-4">
        <button
          onClick={() => {
            onNewChat();
            handleNav('chat');
          }}
          className="group flex w-full items-center justify-between rounded-xl border border-line bg-elevated px-3.5 py-2.5 text-xs font-semibold text-ink transition hover:border-accent/50 hover:bg-card hover:shadow-glow"
        >
          <span className="flex items-center gap-2">
            <Plus className="h-4 w-4 text-accent transition group-hover:rotate-90" />
            New conversation
          </span>
          <span className="rounded bg-canvas/70 px-1.5 py-0.5 font-mono text-[9px] text-ink-muted">
            AI
          </span>
        </button>
      </div>

      {/* Navigation Groups */}
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 pb-4">
        <div>
          <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
            Workspace
          </div>
          <div className="space-y-0.5">
            {navItems.map(({ id, label, icon: Icon, badge }) => {
              const active = view === id;
              return (
                <button
                  key={id}
                  onClick={() => handleNav(id)}
                  className={`group relative flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-[13px] font-medium transition ${
                    active
                      ? 'bg-accent/15 text-ink shadow-[inset_0_0_0_1px_rgba(255,118,38,0.28)]'
                      : 'text-ink-secondary hover:bg-elevated hover:text-ink'
                  }`}
                >
                  {active && (
                    <span className="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent" />
                  )}
                  <span className="flex items-center gap-2.5">
                    <Icon
                      className={`h-4 w-4 transition ${
                        active ? 'text-accent' : 'text-ink-muted group-hover:text-ink-secondary'
                      }`}
                    />
                    {label}
                  </span>
                  {badge !== undefined && badge > 0 && (
                    <span className="rounded-full bg-accent px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#111218]">
                      {badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
            Preferences
          </div>
          <div className="space-y-0.5">
            <button
              onClick={() => {
                user ? onOpenProfile() : onOpenAuth();
                onCloseMobile();
              }}
              className="group flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-[13px] font-medium text-ink-secondary transition hover:bg-elevated hover:text-ink"
            >
              <SlidersHorizontal className="h-4 w-4 text-ink-muted group-hover:text-ink-secondary" />
              Saved Preferences
            </button>
            <button
              onClick={() => {
                user ? onOpenProfile() : onOpenAuth();
                onCloseMobile();
              }}
              className="group flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-[13px] font-medium text-ink-secondary transition hover:bg-elevated hover:text-ink"
            >
              <UserCircle2 className="h-4 w-4 text-ink-muted group-hover:text-ink-secondary" />
              Profile &amp; MCP Key
            </button>
          </div>
        </div>

        {user && (
          <div className="rounded-xl border border-line-subtle bg-canvas/50 p-3">
            <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ok">
              <ShieldCheck className="h-3.5 w-3.5" />
              Active Guardrails
            </div>
            <div className="flex flex-wrap gap-1.5 text-[11px]">
              <span className="rounded-md bg-elevated px-2 py-0.5 font-medium capitalize text-ink">
                {user.profile.diet}
              </span>
              <span className="rounded-md bg-elevated px-2 py-0.5 text-ink-secondary">
                {user.profile.city}
              </span>
              {user.profile.default_budget && (
                <span className="rounded-md bg-elevated px-2 py-0.5 font-mono text-[10px] text-accent-soft">
                  ≤ ₹{user.profile.default_budget}
                </span>
              )}
              {user.profile.allergens.map((a) => (
                <span
                  key={a}
                  className="rounded-md bg-err/10 px-2 py-0.5 text-[10px] font-medium capitalize text-err ring-1 ring-err/25"
                >
                  No {a.replace('_', ' ')}
                </span>
              ))}
            </div>
          </div>
        )}
      </nav>

      {/* Bottom Connectivity + User */}
      <div className="relative border-t border-line-subtle p-3 space-y-2">
        {/* Connectivity Popover */}
        {statusOpen && (
          <div className="absolute bottom-full left-3 right-3 z-50 mb-2 rounded-2xl border border-line bg-elevated p-4 shadow-elevated animate-fade-up">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-xs font-semibold text-ink">System Connectivity</span>
              <button
                onClick={handleRefresh}
                disabled={refreshing}
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[10px] font-medium text-ink-secondary hover:bg-card hover:text-ink"
              >
                <RefreshCw className={`h-3 w-3 ${refreshing ? 'animate-spin' : ''}`} />
                Check
              </button>
            </div>
            <div className="space-y-2 text-xs">
              <StatusRow
                label="Backend API"
                ok={health.backendOnline}
                detail={
                  health.backendOnline
                    ? `Online (${health.restaurantsCount} / ${health.dishesCount})`
                    : 'Unreachable'
                }
              />
              <StatusRow
                label="MCP Server"
                ok={health.backendOnline}
                detail={health.backendOnline ? `${health.mcpEndpoint || '/mcp'} Ready` : 'Offline'}
              />
              <StatusRow
                label="Gemini LLM"
                ok={health.llmConfigured}
                warn={health.backendOnline && !health.llmConfigured}
                detail={
                  health.llmConfigured
                    ? 'Gemini Live'
                    : 'API Key Missing'
                }
              />
              <StatusRow
                label="Authentication"
                ok={Boolean(user)}
                warn={!user}
                detail={user ? 'Verified Bearer JWT' : 'Auth Required'}
              />
            </div>
            <div className="mt-3 rounded-lg bg-canvas/70 px-2.5 py-1.5 font-mono text-[10px] text-ink-muted truncate">
              {MCP_ENDPOINT_URL}
            </div>
          </div>
        )}

        <button
          onClick={() => setStatusOpen((s) => !s)}
          className="flex w-full items-center justify-between rounded-xl border border-line-subtle bg-canvas/40 px-3 py-2 text-[11px] font-medium text-ink-secondary transition hover:border-line hover:text-ink"
        >
          <span className="flex items-center gap-2">
            {health.backendOnline ? (
              <Wifi
                className={`h-3.5 w-3.5 ${
                  overallHealthy ? 'text-ok' : overallPartial ? 'text-warn' : 'text-err'
                }`}
              />
            ) : (
              <WifiOff className="h-3.5 w-3.5 text-err" />
            )}
            <span>
              {!health.backendOnline
                ? 'Backend Offline'
                : health.llmConfigured
                  ? 'Gemini Live · MCP Ready'
                  : 'MCP Ready · No LLM Key'}
            </span>
          </span>
          <span className="relative flex h-2 w-2">
            {health.backendOnline && (
              <span
                className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-60 ${
                  overallHealthy ? 'bg-ok' : 'bg-warn'
                }`}
              />
            )}
            <span
              className={`relative inline-flex h-2 w-2 rounded-full ${
                overallHealthy ? 'bg-ok' : health.backendOnline ? 'bg-warn' : 'bg-err'
              }`}
            />
          </span>
        </button>

        {user ? (
          <div className="flex items-center justify-between gap-2 rounded-xl bg-elevated px-2.5 py-2">
            <button
              onClick={onOpenProfile}
              className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
            >
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-accent/25 to-accent-soft/15 text-xs font-bold text-accent-soft ring-1 ring-accent/30">
                {initials}
              </div>
              <div className="min-w-0">
                <div className="truncate text-xs font-semibold text-ink">{user.name}</div>
                <div className="truncate text-[10px] text-ink-muted">{user.profile.city}</div>
              </div>
            </button>
            <button
              onClick={onLogout}
              className="rounded-lg p-1.5 text-ink-muted transition hover:bg-err/15 hover:text-err"
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : (
          <button
            onClick={() => {
              onOpenAuth();
              onCloseMobile();
            }}
            className="w-full rounded-xl bg-accent py-2.5 text-xs font-semibold text-[#111218] shadow-glow transition hover:bg-accent-hover"
          >
            Sign in / Start Session
          </button>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop fixed left rail */}
      <aside className="hidden h-screen w-[248px] shrink-0 border-r border-line-subtle lg:block">
        {content}
      </aside>

      {/* Mobile slide-over */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={onCloseMobile}
          />
          <aside className="relative z-10 h-full w-[264px] border-r border-line shadow-elevated">
            {content}
          </aside>
        </div>
      )}
    </>
  );
};

const StatusRow: React.FC<{
  label: string;
  ok: boolean;
  warn?: boolean;
  detail: string;
}> = ({ label, ok, warn = false, detail }) => (
  <div className="flex items-center justify-between gap-2">
    <span className="text-ink-secondary">{label}</span>
    <span
      className={`inline-flex items-center gap-1 text-[11px] font-medium ${
        ok ? 'text-ok' : warn ? 'text-warn' : 'text-err'
      }`}
    >
      {ok ? (
        <CheckCircle2 className="h-3.5 w-3.5" />
      ) : (
        <AlertCircle className="h-3.5 w-3.5" />
      )}
      {detail}
    </span>
  </div>
);
