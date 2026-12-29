import React, { useCallback, useEffect, useState } from 'react';
import { Check, RefreshCw, ShieldAlert, X, Zap } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { AIRecommendation } from '../types';
import { StatusBadge } from '../components/ui/StatusBadge';
import { DataBadge } from '../components/ui/DataBadge';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';

export function OptimizationPage() {
  const { activeWorkspace } = useAuth();
  const { showToast } = useToast();

  const [recs, setRecs] = useState<AIRecommendation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const [filterStatus, setFilterStatus] = useState('All');
  const [outcomeNotes, setOutcomeNotes] = useState<Record<number, string>>({});

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const list = await apiRequest<AIRecommendation[]>(
        `/api/optimization?workspace_id=${activeWorkspace.id}`
      );
      setRecs(list);
    } catch (err: any) {
      setError(err.message || 'Failed to load recommendations');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const regenerate = async () => {
    if (!activeWorkspace) return;
    setRefreshing(true);
    try {
      const list = await apiRequest<AIRecommendation[]>(
        `/api/optimization/generate?workspace_id=${activeWorkspace.id}`,
        { method: 'POST' }
      );
      setRecs(list);
      showToast('Optimization recommendations regenerated from stored campaign KPIs', 'success');
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setRefreshing(false);
    }
  };

  const updateStatus = async (id: number, status: 'Accepted' | 'Rejected' | 'Implemented', actualOutcome?: string) => {
    if (!activeWorkspace) return;
    try {
      const updated = await apiRequest<AIRecommendation>(
        `/api/optimization/${id}/status?workspace_id=${activeWorkspace.id}`,
        {
          method: 'PUT',
          body: JSON.stringify({
            status,
            ...(actualOutcome !== undefined ? { actual_outcome: actualOutcome } : {}),
          }),
        }
      );
      setRecs((prev) => prev.map((r) => (r.id === id ? updated : r)));
      showToast(`Recommendation marked as ${status} (no budgets auto-changed)`, 'success');
    } catch (err: any) {
      showToast(err.message || 'Could not update recommendation status', 'error');
    }
  };

  const visible = filterStatus === 'All' ? recs : recs.filter((r) => r.status === filterStatus);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
              <Zap className="w-6 h-6 text-[#14d9c5]" /> AI Optimization Engine
            </h1>
            {recs.some((r) => r.is_demo) && <DataBadge type="demo" label="Derived from Demo Metrics" />}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1 flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            Human-in-the-loop safety: recommendations never auto-modify advertising budgets or trigger external changes.
          </p>
        </div>

        <button
          onClick={regenerate}
          disabled={refreshing}
          className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          Analyze & Refresh
        </button>
      </div>

      {/* Filter pills */}
      <div className="flex flex-wrap gap-1.5">
        {['All', 'Pending', 'Accepted', 'Implemented', 'Rejected'].map((st) => (
          <button
            key={st}
            onClick={() => setFilterStatus(st)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium border cursor-pointer ${
              filterStatus === st
                ? 'bg-[#14d9c5]/15 border-[#14d9c5]/40 text-[#14d9c5]'
                : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
            }`}
          >
            {st} ({st === 'All' ? recs.length : recs.filter((r) => r.status === st).length})
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingState message="Analyzing campaign performance anomalies..." />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : visible.length === 0 ? (
        <EmptyState
          icon={Zap}
          title="No recommendations in this view"
          description="Click Analyze & Refresh to evaluate your current campaigns and surface optimization actions."
          actionLabel="Analyze Campaigns"
          onAction={regenerate}
        />
      ) : (
        <div className="space-y-4">
          {visible.map((r) => (
            <div key={r.id} className="mm-card p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <span className="text-[11px] font-semibold text-[#8b5cf6]">{r.category}</span>
                    <StatusBadge label={r.priority} />
                    <StatusBadge label={r.status} />
                    {r.confidence_level && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-sky-500/10 text-sky-400 border border-sky-500/25">
                        Confidence: {r.confidence_level}
                      </span>
                    )}
                  </div>
                  <h3 className="text-base font-bold">{r.title}</h3>
                  <div className="text-[11px] text-[var(--text-muted)] mt-0.5">Target: {r.campaign_name}</div>
                </div>

                <div className="flex flex-wrap gap-2">
                  {r.status === 'Pending' && (
                    <>
                      <button
                        onClick={() => updateStatus(r.id, 'Accepted')}
                        className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/25 flex items-center gap-1 cursor-pointer"
                      >
                        <Check className="w-3.5 h-3.5" /> Accept
                      </button>
                      <button
                        onClick={() => updateStatus(r.id, 'Rejected')}
                        className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/30 hover:bg-rose-500/20 flex items-center gap-1 cursor-pointer"
                      >
                        <X className="w-3.5 h-3.5" /> Reject
                      </button>
                    </>
                  )}
                  {r.status === 'Accepted' && (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        className="mm-input py-1 text-xs w-52"
                        placeholder="Observed outcome (optional)"
                        value={outcomeNotes[r.id] ?? ''}
                        onChange={(e) => setOutcomeNotes((p) => ({ ...p, [r.id]: e.target.value }))}
                      />
                      <button
                        onClick={() => updateStatus(r.id, 'Implemented', outcomeNotes[r.id] || '')}
                        className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#14d9c5]/15 text-[#14d9c5] border border-[#14d9c5]/30 cursor-pointer"
                      >
                        Mark Implemented
                      </button>
                    </div>
                  )}
                </div>
              </div>
              {r.actual_outcome && (
                <div className="text-xs px-3 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-emerald-300">
                  <strong>Actual Outcome:</strong> {r.actual_outcome}
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="mm-card-elevated p-3">
                  <div className="text-[10px] uppercase tracking-wider text-rose-400 font-semibold mb-1">Problem Identified</div>
                  <p className="text-[var(--text-secondary)] leading-relaxed">{r.problem_identified}</p>
                </div>
                <div className="mm-card-elevated p-3">
                  <div className="text-[10px] uppercase tracking-wider text-sky-400 font-semibold mb-1">Performance Evidence</div>
                  <p className="text-[var(--text-secondary)] leading-relaxed">{r.evidence}</p>
                </div>
                <div className="mm-card-elevated p-3">
                  <div className="text-[10px] uppercase tracking-wider text-[#14d9c5] font-semibold mb-1">Suggested Improvement</div>
                  <p className="text-[var(--text-secondary)] leading-relaxed">{r.suggested_improvement}</p>
                </div>
                <div className="mm-card-elevated p-3">
                  <div className="text-[10px] uppercase tracking-wider text-[#a78bfa] font-semibold mb-1">Expected Impact</div>
                  <p className="text-[var(--text-secondary)] leading-relaxed">{r.expected_impact}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
