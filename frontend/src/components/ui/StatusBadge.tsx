import React from 'react';

const STYLES: Record<string, string> = {
  Active: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  Completed: 'bg-[#14d9c5]/15 text-[#14d9c5] border-[#14d9c5]/30',
  Paused: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  Draft: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  Idle: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  Running: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  Failed: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  'Waiting for Approval': 'bg-[#8b5cf6]/15 text-[#a78bfa] border-[#8b5cf6]/35',
  Scheduled: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  Published: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  Pending: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  Accepted: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  Rejected: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  Implemented: 'bg-[#14d9c5]/15 text-[#14d9c5] border-[#14d9c5]/30',
  High: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  Medium: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  Low: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  Ready: 'bg-[#14d9c5]/15 text-[#14d9c5] border-[#14d9c5]/30',
  Excellent: 'bg-[#14d9c5]/15 text-[#14d9c5] border-[#14d9c5]/30',
  Healthy: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  'Needs Review': 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  'At Risk': 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  'Awaiting Data': 'bg-slate-500/15 text-slate-400 border-slate-500/30',
};

export function StatusBadge({ label, className = '' }: { label: string; className?: string }) {
  const style = STYLES[label] || 'bg-slate-500/15 text-slate-300 border-slate-500/30';
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border whitespace-nowrap ${style} ${className}`}
    >
      {label}
    </span>
  );
}
