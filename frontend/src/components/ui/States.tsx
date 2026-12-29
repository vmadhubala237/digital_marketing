import React from 'react';
import { Loader2, LucideIcon } from 'lucide-react';

export function LoadingState({ message = 'Loading workspace data...' }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 gap-3 text-[var(--text-muted)]">
      <Loader2 className="w-7 h-7 animate-spin text-[#14d9c5]" />
      <span className="text-sm">{message}</span>
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  onAction,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <div className="mm-card p-10 text-center flex flex-col items-center gap-3">
      <div className="w-12 h-12 rounded-2xl bg-[#14d9c5]/10 border border-[#14d9c5]/20 flex items-center justify-center text-[#14d9c5]">
        <Icon className="w-6 h-6" />
      </div>
      <h3 className="text-base font-semibold">{title}</h3>
      <p className="text-sm text-[var(--text-muted)] max-w-md">{description}</p>
      {actionLabel && onAction && (
        <button
          onClick={onAction}
          className="mt-2 px-4 py-2 rounded-lg text-sm font-semibold bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] cursor-pointer"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="mm-card p-6 border-rose-500/30 bg-rose-500/5 text-center space-y-3">
      <p className="text-sm text-rose-400 font-medium">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-4 py-1.5 rounded-lg text-xs font-semibold border border-rose-500/40 text-rose-300 hover:bg-rose-500/10 cursor-pointer"
        >
          Retry
        </button>
      )}
    </div>
  );
}
