import React from 'react';
import { LucideIcon } from 'lucide-react';

interface KpiCardProps {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: LucideIcon;
  accent?: 'teal' | 'purple' | 'blue' | 'emerald' | 'amber' | 'rose' | 'slate';
}

const ACCENT_MAP: Record<string, string> = {
  teal: 'text-[#14d9c5] bg-[#14d9c5]/10 border-[#14d9c5]/20',
  purple: 'text-[#8b5cf6] bg-[#8b5cf6]/10 border-[#8b5cf6]/20',
  blue: 'text-sky-400 bg-sky-500/10 border-sky-500/20',
  emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
  amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
  rose: 'text-rose-400 bg-rose-500/10 border-rose-500/20',
  slate: 'text-slate-400 bg-slate-500/10 border-slate-500/20',
};

export function KpiCard({ label, value, subtext, icon: Icon, accent = 'teal' }: KpiCardProps) {
  return (
    <div className="mm-card p-4 flex flex-col justify-between transition-colors hover:border-[#14d9c5]/40">
      <div className="flex items-start justify-between gap-2 mb-2.5">
        <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
          {label}
        </span>
        {Icon && (
          <div className={`w-7 h-7 rounded-lg border flex items-center justify-center shrink-0 ${ACCENT_MAP[accent]}`}>
            <Icon className="w-3.5 h-3.5" />
          </div>
        )}
      </div>
      <div className="text-xl font-bold tracking-tight text-[var(--text-primary)]">{value}</div>
      {subtext && <div className="text-[11px] text-[var(--text-muted)] mt-1">{subtext}</div>}
    </div>
  );
}
