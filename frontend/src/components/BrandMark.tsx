import React from 'react';

interface BrandMarkProps {
  compact?: boolean;
}

export const BrandMark: React.FC<BrandMarkProps> = ({ compact = false }) => (
  <div className="flex items-center gap-2.5">
    <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#FF7626] via-[#FF893D] to-[#FFB36B] shadow-glow">
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="text-[#111218]"
        aria-hidden="true"
      >
        <path
          d="M12 3.5L13.6 7.4L17.5 9L13.6 10.6L12 14.5L10.4 10.6L6.5 9L10.4 7.4L12 3.5Z"
          fill="currentColor"
        />
        <path
          d="M4.5 18.25C4.5 15.6 7.85 13.75 12 13.75C16.15 13.75 19.5 15.6 19.5 18.25H4.5Z"
          fill="currentColor"
          fillOpacity="0.9"
        />
        <rect x="3" y="19.25" width="18" height="1.75" rx="0.875" fill="currentColor" />
      </svg>
    </div>
    {!compact && (
      <div className="min-w-0 leading-tight">
        <div className="flex items-center gap-1.5">
          <span className="truncate text-[15px] font-bold tracking-[-0.02em] text-ink">
            Twiggy Genie
          </span>
        </div>
        <p className="truncate text-[10px] font-medium uppercase tracking-[0.14em] text-ink-muted">
          Cravings, decoded
        </p>
      </div>
    )}
  </div>
);
