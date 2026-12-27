import React from 'react';
import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

export interface ToastItem {
  id: string;
  type: 'success' | 'error' | 'info' | 'warning';
  message: string;
}

interface ToastContainerProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}

export const ToastContainer: React.FC<ToastContainerProps> = ({ toasts, onDismiss }) => {
  if (toasts.length === 0) return null;

  return (
    <div className="pointer-events-none fixed bottom-20 left-1/2 z-[70] flex w-full max-w-sm -translate-x-1/2 flex-col gap-2 px-4 sm:bottom-6 sm:left-auto sm:right-6 sm:translate-x-0">
      {toasts.map((t) => {
        const styles =
          t.type === 'success'
            ? 'border-ok/35 bg-[#192622] text-[#D7F7EB]'
            : t.type === 'error'
              ? 'border-err/35 bg-[#2A1A1D] text-[#FCE0E0]'
              : t.type === 'warning'
                ? 'border-warn/35 bg-[#2A2419] text-[#FAEBCC]'
                : 'border-line bg-elevated text-ink';
        const Icon =
          t.type === 'success'
            ? CheckCircle2
            : t.type === 'error' || t.type === 'warning'
              ? AlertTriangle
              : Info;
        const iconColor =
          t.type === 'success'
            ? 'text-ok'
            : t.type === 'error'
              ? 'text-err'
              : t.type === 'warning'
                ? 'text-warn'
                : 'text-accent-soft';

        return (
          <div
            key={t.id}
            role="status"
            className={`pointer-events-auto flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs font-medium shadow-elevated backdrop-blur-md animate-slide-up ${styles}`}
          >
            <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${iconColor}`} />
            <span className="flex-1 leading-relaxed">{t.message}</span>
            <button
              onClick={() => onDismiss(t.id)}
              className="rounded p-0.5 text-ink-muted transition hover:text-ink"
              aria-label="Dismiss notification"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
