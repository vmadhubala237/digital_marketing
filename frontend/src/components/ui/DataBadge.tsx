import React from 'react';
import { Sparkles, Database, Cpu } from 'lucide-react';

export function DataBadge({
  type,
  label,
}: {
  type: 'demo' | 'live_llm' | 'local_engine' | 'workspace';
  label?: string;
}) {
  if (type === 'demo') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-amber-500/10 text-amber-400 border border-amber-500/25">
        <Database className="w-3 h-3" />
        {label || 'Simulated Demo Data'}
      </span>
    );
  }
  if (type === 'live_llm') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-[#14d9c5]/12 text-[#14d9c5] border border-[#14d9c5]/30">
        <Sparkles className="w-3 h-3" />
        {label || 'Live LLM Connected'}
      </span>
    );
  }
  if (type === 'local_engine') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-[#8b5cf6]/12 text-[#a78bfa] border border-[#8b5cf6]/30">
        <Cpu className="w-3 h-3" />
        {label || 'Local Intelligence Engine'}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/25">
      <Database className="w-3 h-3" />
      {label || 'Stored Workspace Data'}
    </span>
  );
}
