import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Loader2,
  Play,
  RotateCcw,
  ShieldCheck,
  Terminal,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { AgentDefinition, AgentRun } from '../types';
import { StatusBadge } from '../components/ui/StatusBadge';
import { DataBadge } from '../components/ui/DataBadge';
import { fmtDateTime } from '../lib/format';

export function AgentCenterPage() {
  const { activeWorkspace } = useAuth();
  const { showToast } = useToast();

  const [defs, setDefs] = useState<AgentDefinition[]>([]);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [selectedRun, setSelectedRun] = useState<AgentRun | null>(null);
  const [requestText, setRequestText] = useState(
    'Analyze our current campaigns, identify audience & competitor gaps, draft fresh ad copy, forecast 30-day conversions, and propose a human-approved budget optimization.'
  );
  const [objective, setObjective] = useState('Full Campaign Intelligence');
  const [requireApproval, setRequireApproval] = useState(true);
  const [selectedAgents, setSelectedAgents] = useState<string[]>([
    'orchestrator', 'research', 'strategy', 'audience', 'content', 'analytics', 'prediction', 'optimization',
  ]);
  const [launching, setLaunching] = useState(false);

  useEffect(() => {
    if (!activeWorkspace || !selectedRun || selectedRun.status !== 'Running') return;
    const timer = setInterval(async () => {
      try {
        const updated = await apiRequest<AgentRun>(
          `/api/agents/runs/${selectedRun.id}?workspace_id=${activeWorkspace.id}`
        );
        setSelectedRun(updated);
        setRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      } catch {
        // ignore transient poll error
      }
    }, 800);
    return () => clearInterval(timer);
  }, [activeWorkspace, selectedRun]);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const [d, r] = await Promise.all([
      apiRequest<AgentDefinition[]>('/api/agents/definitions'),
      apiRequest<AgentRun[]>(`/api/agents/runs?workspace_id=${activeWorkspace.id}`),
    ]);
    setDefs(d);
    setRuns(r);
    setSelectedRun((prev) => (prev ? r.find((x) => x.id === prev.id) || r[0] || null : r[0] || null));
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleAgent = (key: string) => {
    if (key === 'orchestrator') return;
    setSelectedAgents((prev) =>
      prev.includes(key) ? (prev.length > 2 ? prev.filter((k) => k !== key) : prev) : [...prev, key]
    );
  };

  const launchWorkflow = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !requestText.trim()) return;
    setLaunching(true);
    try {
      const run = await apiRequest<AgentRun>(
        `/api/agents/runs?workspace_id=${activeWorkspace.id}`,
        {
          method: 'POST',
          body: JSON.stringify({
            user_request: requestText.trim(),
            objective,
            selected_agents: selectedAgents,
            require_approval_gate: requireApproval,
            run_in_background: true,
          }),
        }
      );
      setRuns((prev) => [run, ...prev]);
      setSelectedRun(run);
      showToast(`Agent workflow #${run.id} launched (${run.status})`, 'success');
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLaunching(false);
    }
  };

  const retryTask = async (taskId: number) => {
    if (!activeWorkspace) return;
    const updated = await apiRequest<AgentRun>(
      `/api/agents/tasks/${taskId}/retry?workspace_id=${activeWorkspace.id}`,
      { method: 'POST' }
    );
    setRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    setSelectedRun(updated);
    showToast('Task retried', 'success');
  };

  const decideApproval = async (taskId: number, approved: boolean) => {
    if (!activeWorkspace) return;
    const updated = await apiRequest<AgentRun>(
      `/api/agents/tasks/${taskId}/approve?workspace_id=${activeWorkspace.id}`,
      {
        method: 'POST',
        body: JSON.stringify({ approved }),
      }
    );
    setRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    setSelectedRun(updated);
    showToast(approved ? 'Optimization proposal approved' : 'Optimization proposal rejected', approved ? 'success' : 'info');
  };

  const taskByKey = (key: string) => selectedRun?.tasks.find((t) => t.agent_key === key);

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Bot className="w-6 h-6 text-[#14d9c5]" /> AI Agent Command Center
          </h1>
          <DataBadge
            type={selectedRun?.generation_mode?.startsWith('live_llm') ? 'live_llm' : 'local_engine'}
          />
        </div>
        <p className="text-xs text-[var(--text-muted)] mt-1">
          Real backend multi-agent orchestration across 8 specialized agents passing structured context downstream with approval gates & audit logs.
        </p>
      </div>

      {/* Pipeline Visualization */}
      <div className="mm-card p-5 overflow-x-auto">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-3">
          Execution Pipeline Flow
        </div>
        <div className="flex items-center gap-2 min-w-[900px]">
          <div className="px-3 py-2 rounded-xl bg-[#8b5cf6]/15 border border-[#8b5cf6]/35 text-[11px] font-semibold text-[#c4b5fd] shrink-0">
            User Request
          </div>
          {defs.map((d) => {
            const t = taskByKey(d.key);
            const active = selectedAgents.includes(d.key);
            return (
              <React.Fragment key={d.key}>
                <ArrowRight className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                <div
                  className={`px-3 py-2 rounded-xl border text-[11px] shrink-0 transition-colors ${
                    t?.status === 'Completed'
                      ? 'bg-[#14d9c5]/12 border-[#14d9c5]/40 text-[#14d9c5]'
                      : t?.status === 'Waiting for Approval'
                      ? 'bg-[#8b5cf6]/15 border-[#8b5cf6]/45 text-[#c4b5fd]'
                      : t?.status === 'Failed'
                      ? 'bg-rose-500/15 border-rose-500/40 text-rose-400'
                      : active
                      ? 'bg-[var(--bg-surface-elevated)] border-[var(--border-subtle)] text-[var(--text-primary)]'
                      : 'opacity-40 border-[var(--border-subtle)] text-[var(--text-muted)]'
                  }`}
                >
                  <div className="font-semibold">{d.name.replace(' Agent', '')}</div>
                  <div className="text-[9px] opacity-80">{t?.status || (active ? 'Ready' : 'Skipped')}</div>
                </div>
              </React.Fragment>
            );
          })}
          <ArrowRight className="w-3.5 h-3.5 text-slate-500 shrink-0" />
          <div className="px-3 py-2 rounded-xl bg-emerald-500/15 border border-emerald-500/35 text-[11px] font-semibold text-emerald-400 shrink-0">
            Final Output
          </div>
        </div>
      </div>

      {/* Launch Form */}
      <form onSubmit={launchWorkflow} className="mm-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Launch Multi-Agent Workflow</h2>
          <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer">
            <input type="checkbox" checked={requireApproval} onChange={(e) => setRequireApproval(e.target.checked)} className="accent-[#8b5cf6]" />
            Pause Optimization Agent at human approval gate
          </label>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-3">
          <textarea
            rows={2}
            required
            className="mm-input lg:col-span-3 text-xs"
            value={requestText}
            onChange={(e) => setRequestText(e.target.value)}
            placeholder="Describe your marketing objective for the Master Orchestrator..."
          />
          <div className="flex flex-col gap-2">
            <select className="mm-input text-xs" value={objective} onChange={(e) => setObjective(e.target.value)}>
              <option>Full Campaign Intelligence</option>
              <option>ROAS Optimization Audit</option>
              <option>Product Launch Planning</option>
              <option>Audience & Content Refresh</option>
            </select>
            <button
              type="submit"
              disabled={launching}
              className="py-2.5 rounded-xl bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              {launching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              {launching ? 'Executing Agents...' : 'Execute Workflow'}
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {defs.map((d) => (
            <button
              key={d.key}
              type="button"
              onClick={() => toggleAgent(d.key)}
              className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border cursor-pointer ${
                selectedAgents.includes(d.key)
                  ? 'bg-[#14d9c5]/15 text-[#14d9c5] border-[#14d9c5]/35'
                  : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
              }`}
            >
              {d.name}
            </button>
          ))}
        </div>
      </form>

      {/* 8 Agent Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5">
        {defs.map((d) => {
          const t = taskByKey(d.key);
          return (
            <div key={d.key} className="mm-card p-4 flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-start justify-between gap-2 mb-1.5">
                  <span className="text-[10px] font-semibold uppercase text-[#8b5cf6]">Agent {d.order}</span>
                  <StatusBadge label={t?.status || 'Idle'} />
                </div>
                <h3 className="text-sm font-semibold">{d.name}</h3>
                <p className="text-[11px] text-[var(--text-muted)] mt-1 leading-relaxed">{d.description}</p>
              </div>

              <div className="space-y-2 pt-2 border-t border-[var(--border-subtle)]">
                <div className="flex justify-between text-[10px] text-[var(--text-muted)]">
                  <span>Progress</span>
                  <span>{t?.progress ?? 0}%</span>
                </div>
                <div className="h-1.5 rounded-full bg-slate-700/40 overflow-hidden">
                  <div
                    className={`h-full transition-all ${
                      t?.status === 'Failed' ? 'bg-rose-500' : t?.status === 'Waiting for Approval' ? 'bg-[#8b5cf6]' : 'bg-[#14d9c5]'
                    }`}
                    style={{ width: `${t?.progress ?? 0}%` }}
                  />
                </div>
                <p className="text-[11px] text-[var(--text-secondary)] line-clamp-2">
                  {t?.current_task || 'Standing by for orchestrator task.'}
                </p>
                {t?.input_context && (t.input_context.duration_ms !== undefined || t.input_context.attempts !== undefined) && (
                  <div className="text-[10px] text-[var(--text-muted)]">
                    Attempts: {t.input_context.attempts ?? 1}
                    {t.input_context.duration_ms !== undefined ? ` · ${t.input_context.duration_ms} ms` : ''}
                  </div>
                )}

                {t?.error_message && (
                  <p className="text-[10px] text-rose-400 bg-rose-500/10 p-2 rounded">{t.error_message}</p>
                )}

                {t && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {t.status === 'Waiting for Approval' && (
                      <>
                        <button
                          onClick={() => decideApproval(t.id, true)}
                          className="px-2 py-1 rounded text-[10px] font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 flex items-center gap-1 cursor-pointer"
                        >
                          <CheckCircle2 className="w-3 h-3" /> Approve
                        </button>
                        <button
                          onClick={() => decideApproval(t.id, false)}
                          className="px-2 py-1 rounded text-[10px] font-semibold bg-rose-500/15 text-rose-400 border border-rose-500/30 flex items-center gap-1 cursor-pointer"
                        >
                          <XCircle className="w-3 h-3" /> Reject
                        </button>
                      </>
                    )}
                    <button
                      onClick={() => retryTask(t.id)}
                      className="px-2 py-1 rounded text-[10px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer"
                    >
                      <RotateCcw className="w-3 h-3" /> Retry
                    </button>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* History + Execution Logs & Output */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-4 mm-card p-4 space-y-2.5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            Execution History ({runs.length})
          </h3>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {runs.map((r) => (
              <div
                key={r.id}
                onClick={() => setSelectedRun(r)}
                className={`p-3 rounded-xl border cursor-pointer text-xs ${
                  selectedRun?.id === r.id
                    ? 'border-[#14d9c5]/50 bg-[#14d9c5]/[0.06]'
                    : 'border-[var(--border-subtle)] hover:bg-[var(--bg-surface-elevated)]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="font-semibold">Run #{r.id} — {r.objective}</span>
                  <StatusBadge label={r.status} />
                </div>
                <p className="text-[11px] text-[var(--text-muted)] line-clamp-2">{r.user_request}</p>
                <div className="text-[10px] text-[var(--text-muted)] mt-1">{fmtDateTime(r.created_at)}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="xl:col-span-8 space-y-4">
          {selectedRun && (
            <>
              <div className="mm-card p-4">
                <div className="flex items-center justify-between mb-2">
                  <h3 className="text-sm font-semibold flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-[#14d9c5]" /> Final Synthesized Output (Run #{selectedRun.id})
                  </h3>
                  <StatusBadge label={selectedRun.status} />
                </div>
                <p className="text-xs text-[var(--text-secondary)] mb-3">
                  {selectedRun.final_output?.executive_summary || 'Workflow output ready.'}
                </p>
                <div className="space-y-2 max-h-60 overflow-y-auto">
                  {selectedRun.tasks.map((t) =>
                    t.output_data ? (
                      <div key={t.id} className="mm-card-elevated p-3 text-xs">
                        <div className="font-semibold text-[#14d9c5] mb-0.5">{t.agent_name}</div>
                        <p className="text-[var(--text-secondary)]">{t.output_data.summary}</p>
                        {t.output_data.recommendations && (
                          <ul className="list-disc pl-4 mt-1.5 space-y-0.5 text-[11px] text-[var(--text-muted)]">
                            {t.output_data.recommendations.map((rec: string, i: number) => <li key={i}>{rec}</li>)}
                          </ul>
                        )}
                        {t.output_data.forecast_30d && (
                          <div className="text-[11px] text-amber-300 mt-1">
                            30-Day Estimate: {t.output_data.forecast_30d.projected_conversions_low}–{t.output_data.forecast_30d.projected_conversions_high} conversions | ROAS {t.output_data.forecast_30d.projected_roas_range} ({t.output_data.forecast_30d.confidence})
                          </div>
                        )}
                      </div>
                    ) : null
                  )}
                </div>
              </div>

              <div className="mm-card p-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] flex items-center gap-1.5 mb-2.5">
                  <Terminal className="w-3.5 h-3.5 text-[#14d9c5]" /> Execution Logs
                </h3>
                <div className="bg-[#0b111c] rounded-xl border border-slate-800 p-3 font-mono text-[11px] max-h-56 overflow-y-auto space-y-1">
                  {selectedRun.logs.map((l) => (
                    <div key={l.id} className="flex gap-2">
                      <span className="text-slate-500 shrink-0">[{l.agent_key}]</span>
                      <span
                        className={
                          l.level === 'ERROR'
                            ? 'text-rose-400'
                            : l.level === 'WARNING'
                            ? 'text-amber-400'
                            : l.level === 'SUCCESS'
                            ? 'text-[#14d9c5]'
                            : 'text-slate-300'
                        }
                      >
                        {l.message}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
