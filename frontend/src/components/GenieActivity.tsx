import React, { useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Cpu,
  Loader2,
  XCircle,
} from 'lucide-react';
import type { ToolTraceItem } from '../types';

const TOOL_DESCRIPTIONS: Record<string, string> = {
  search_restaurants: 'Searching suitable restaurants',
  get_menu: 'Retrieving available dishes',
  add_to_cart: 'Updating your order cart',
  view_cart: 'Validating selected items',
  preview_order: 'Preparing order confirmation',
  place_order: 'Executing confirmed order',
  track_order: 'Checking live order status',
  cancel_order: 'Processing cancellation request',
};

interface GenieActivityProps {
  traces: ToolTraceItem[];
  defaultExpanded?: boolean;
  compact?: boolean;
  totalLatencyMs?: number;
}

export const GenieActivity: React.FC<GenieActivityProps> = ({
  traces,
  defaultExpanded = false,
  compact = false,
  totalLatencyMs,
}) => {
  const [open, setOpen] = useState(defaultExpanded);
  const [expandedStep, setExpandedStep] = useState<number | null>(null);

  if (traces.length === 0) return null;

  const isRunning = traces.some((t) => t.status === 'running');
  const hasError = traces.some((t) => t.status === 'error');
  const totalMs =
    totalLatencyMs ?? Math.round(traces.reduce((acc, t) => acc + (t.duration_ms || 0), 0));

  return (
    <div
      className={`overflow-hidden rounded-xl border transition ${
        isRunning
          ? 'border-accent/40 bg-accent/[0.04]'
          : hasError
            ? 'border-err/30 bg-surface/80'
            : 'border-line-subtle bg-surface/80'
      }`}
    >
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={`flex w-full items-center justify-between gap-3 text-left transition hover:bg-elevated/50 ${
          compact ? 'px-3 py-2' : 'px-3.5 py-2.5'
        }`}
      >
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="relative flex h-5 w-5 shrink-0 items-center justify-center">
            {isRunning && (
              <span className="absolute inset-0 rounded-full bg-accent/40 animate-pulse-ring" />
            )}
            <Cpu
              className={`relative h-3.5 w-3.5 ${
                isRunning ? 'text-accent' : hasError ? 'text-warn' : 'text-ok'
              }`}
            />
          </div>
          <span className="text-[10px] font-bold uppercase tracking-[0.14em] text-ink">
            Genie Activity
          </span>
          <span className="rounded-full bg-elevated px-2 py-0.5 font-mono text-[10px] font-semibold text-ink-secondary">
            {traces.length} {traces.length === 1 ? 'tool' : 'tools'}
          </span>
          {isRunning && (
            <span className="truncate text-[11px] text-accent-soft">Running live MCP tool...</span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2 text-[10px] font-mono text-ink-muted">
          {totalMs > 0 && !isRunning && <span>{totalMs}ms</span>}
          {open ? (
            <ChevronDown className="h-3.5 w-3.5 text-ink-secondary" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-ink-secondary" />
          )}
        </div>
      </button>

      {open && (
        <div className="divide-y divide-line-subtle border-t border-line-subtle bg-canvas/50">
          {traces.map((trace, idx) => {
            const stepNum = String(idx + 1).padStart(2, '0');
            const desc = TOOL_DESCRIPTIONS[trace.tool_name] || 'Executing MCP tool';
            const detailOpen = expandedStep === idx;

            return (
              <div key={`${trace.tool_name}-${idx}`} className="animate-fade-up">
                <button
                  type="button"
                  onClick={() => setExpandedStep(detailOpen ? null : idx)}
                  className="flex w-full items-center justify-between gap-3 px-3.5 py-2.5 text-left transition hover:bg-elevated/40"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="font-mono text-[10px] font-semibold text-accent-soft">
                      {stepNum}
                    </span>
                    <span className="text-line">—</span>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate font-mono text-[11px] font-semibold text-ink">
                          {trace.tool_name}
                        </span>
                        {trace.status === 'running' ? (
                          <Loader2 className="h-3 w-3 shrink-0 animate-spin text-accent" />
                        ) : trace.status === 'ok' ? (
                          <CheckCircle2 className="h-3 w-3 shrink-0 text-ok" />
                        ) : (
                          <XCircle className="h-3 w-3 shrink-0 text-err" />
                        )}
                      </div>
                      <p className="truncate text-[11px] text-ink-muted">{desc}</p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2 text-[10px] font-mono text-ink-muted">
                    {trace.duration_ms > 0 && (
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {Math.round(trace.duration_ms)}ms
                      </span>
                    )}
                    {detailOpen ? (
                      <ChevronDown className="h-3.5 w-3.5" />
                    ) : (
                      <ChevronRight className="h-3.5 w-3.5" />
                    )}
                  </div>
                </button>

                {trace.error && (
                  <div className="mx-3.5 mb-2 rounded-lg border border-err/25 bg-err/10 px-2.5 py-1.5 text-[11px] text-err">
                    {trace.error}
                  </div>
                )}

                {detailOpen && (
                  <div className="space-y-2 px-3.5 pb-3 text-[10px]">
                    <div>
                      <div className="mb-1 font-semibold uppercase tracking-[0.12em] text-ink-muted">
                        Arguments
                      </div>
                      <pre className="max-h-36 overflow-auto rounded-lg border border-line-subtle bg-[#0B0C10] p-2.5 font-mono text-[#D5D7E0]">
                        {JSON.stringify(trace.arguments, null, 2)}
                      </pre>
                    </div>
                    {trace.result_summary !== undefined && (
                      <div>
                        <div className="mb-1 font-semibold uppercase tracking-[0.12em] text-ink-muted">
                          Result Summary
                        </div>
                        <pre className="max-h-48 overflow-auto rounded-lg border border-line-subtle bg-[#0B0C10] p-2.5 font-mono text-[#B7F2DC]">
                          {JSON.stringify(trace.result_summary, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
