import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Pause, Play, Plus, Trash2 } from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { fmtCompact, fmtCurrency, fmtPct } from '../lib/format';
import { Campaign } from '../types';
import { KpiCard } from '../components/ui/KpiCard';
import { StatusBadge } from '../components/ui/StatusBadge';
import { DataBadge } from '../components/ui/DataBadge';
import { Modal } from '../components/ui/Modal';
import { ErrorState, LoadingState } from '../components/ui/States';

export function CampaignDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [campaign, setCampaign] = useState<Campaign | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [logOpen, setLogOpen] = useState(false);
  const [metricForm, setMetricForm] = useState({
    date: new Date().toISOString().slice(0, 10),
    impressions: 5000,
    reach: 3800,
    clicks: 160,
    engagements: 320,
    conversions: 8,
    spend: 120,
    revenue: 480,
  });

  const load = useCallback(async () => {
    if (!activeWorkspace || !id) return;
    setLoading(true);
    try {
      const res = await apiRequest<Campaign>(
        `/api/campaigns/${id}?workspace_id=${activeWorkspace.id}`
      );
      setCampaign(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, id]);

  useEffect(() => {
    load();
  }, [load]);

  const handleToggle = async () => {
    if (!activeWorkspace || !campaign) return;
    await apiRequest(`/api/campaigns/${campaign.id}/toggle-status?workspace_id=${activeWorkspace.id}`, {
      method: 'POST',
    });
    showToast('Campaign status updated', 'success');
    load();
  };

  const handleDelete = async () => {
    if (!activeWorkspace || !campaign) return;
    const ok = await confirmAction({
      title: 'Delete Campaign',
      message: `Delete "${campaign.name}" permanently?`,
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/campaigns/${campaign.id}?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    showToast('Campaign deleted', 'info');
    navigate('/campaigns');
  };

  const handleLogMetric = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !campaign) return;
    await apiRequest(`/api/campaigns/${campaign.id}/metrics?workspace_id=${activeWorkspace.id}`, {
      method: 'POST',
      body: JSON.stringify({
        ...metricForm,
        impressions: Number(metricForm.impressions),
        reach: Number(metricForm.reach),
        clicks: Number(metricForm.clicks),
        engagements: Number(metricForm.engagements),
        conversions: Number(metricForm.conversions),
        spend: Number(metricForm.spend),
        revenue: Number(metricForm.revenue),
      }),
    });
    showToast('Performance metric logged', 'success');
    setLogOpen(false);
    load();
  };

  if (loading) return <LoadingState message="Loading campaign performance..." />;
  if (error || !campaign) return <ErrorState message={error || 'Campaign not found'} onRetry={load} />;

  const cur = activeWorkspace?.currency || 'USD';
  const m = campaign.metrics;

  return (
    <div className="space-y-5">
      <Link to="/campaigns" className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)] hover:text-[#14d9c5]">
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Campaign Manager
      </Link>

      <div className="mm-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold">{campaign.name}</h1>
            <StatusBadge label={campaign.status} />
            <StatusBadge label={campaign.health.label} />
            {campaign.is_demo ? <DataBadge type="demo" /> : <DataBadge type="workspace" />}
          </div>
          <p className="text-xs text-[var(--text-muted)]">{campaign.description || 'No description provided.'}</p>
          <div className="text-[11px] text-[var(--text-secondary)]">
            {campaign.platform} • {campaign.campaign_type} • {campaign.objective} • {campaign.start_date} → {campaign.end_date}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => setLogOpen(true)} className="px-3 py-2 rounded-lg text-xs font-semibold bg-[#8b5cf6] hover:bg-[#7c3aed] text-white flex items-center gap-1.5 cursor-pointer">
            <Plus className="w-3.5 h-3.5" /> Log Daily Metric
          </button>
          <button onClick={handleToggle} className="px-3 py-2 rounded-lg text-xs border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1.5 cursor-pointer">
            {campaign.status === 'Active' ? <><Pause className="w-3.5 h-3.5" /> Pause</> : <><Play className="w-3.5 h-3.5" /> Resume</>}
          </button>
          <button onClick={handleDelete} className="px-3 py-2 rounded-lg text-xs border border-rose-500/30 text-rose-400 hover:bg-rose-500/10 flex items-center gap-1.5 cursor-pointer">
            <Trash2 className="w-3.5 h-3.5" /> Delete
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-3">
        <KpiCard label="Impressions" value={fmtCompact(m.impressions)} accent="blue" />
        <KpiCard label="Clicks" value={fmtCompact(m.clicks)} accent="teal" />
        <KpiCard label="CTR" value={fmtPct(m.ctr)} accent="teal" />
        <KpiCard label="CPC" value={fmtCurrency(m.cpc, cur)} accent="amber" />
        <KpiCard label="Conversions" value={m.conversions} accent="emerald" />
        <KpiCard label="CPA" value={fmtCurrency(m.cpa, cur)} accent="amber" />
        <KpiCard label="ROAS" value={`${m.roas}x`} accent="teal" />
        <KpiCard label="ROI" value={fmtPct(m.roi)} accent="purple" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="mm-card p-5 xl:col-span-2">
          <h3 className="text-sm font-semibold mb-3">Daily Spend vs. Revenue</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={campaign.daily_metrics || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="revenue" stroke="#14D9C5" strokeWidth={2.2} dot={false} />
                <Line type="monotone" dataKey="spend" stroke="#8B5CF6" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mm-card p-5 space-y-4">
          <h3 className="text-sm font-semibold">Budget & Creative Preview</h3>
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-[var(--text-muted)]">Budget Utilization</span>
              <span className="font-semibold text-[#14d9c5]">{campaign.budget_utilization}%</span>
            </div>
            <div className="h-2 rounded-full bg-slate-700/40 overflow-hidden">
              <div className="h-full bg-[#14d9c5]" style={{ width: `${Math.min(100, campaign.budget_utilization)}%` }} />
            </div>
            <div className="text-[11px] text-[var(--text-muted)] mt-1">
              {fmtCurrency(m.spend, cur)} spent of {fmtCurrency(campaign.budget, cur)} total ({fmtCurrency(campaign.daily_budget, cur)}/day)
            </div>
          </div>

          <div className="mm-card-elevated p-4 space-y-2 text-xs">
            <div className="text-[10px] uppercase tracking-wider text-[#8b5cf6] font-semibold">Ad Preview ({campaign.platform})</div>
            <div className="font-bold text-sm">{campaign.ad_headline || campaign.name}</div>
            <p className="text-[var(--text-secondary)] leading-relaxed">{campaign.ad_content || 'No ad copy saved yet.'}</p>
            <div className="pt-1">
              <span className="inline-block px-3 py-1 rounded-lg bg-[#14d9c5]/15 text-[#14d9c5] border border-[#14d9c5]/30 font-semibold text-[11px]">
                {campaign.call_to_action || 'Learn More'}
              </span>
            </div>
          </div>

          <div className="text-[11px] text-[var(--text-muted)] space-y-1">
            <div><strong>Target Audience:</strong> {campaign.target_audience || '—'}</div>
            <div><strong>Location:</strong> {campaign.target_location || '—'}</div>
          </div>
        </div>
      </div>

      <div className="mm-card p-5">
        <h3 className="text-sm font-semibold mb-3">Clicks & Conversions Trend</h3>
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={campaign.daily_metrics || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} tickFormatter={(v) => v.slice(5)} />
              <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
              <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Area type="monotone" dataKey="clicks" stroke="#38BDF8" fill="#38BDF8" fillOpacity={0.18} />
              <Area type="monotone" dataKey="conversions" stroke="#10B981" fill="#10B981" fillOpacity={0.22} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <Modal open={logOpen} onClose={() => setLogOpen(false)} title="Log Daily Campaign Metric">
        <form onSubmit={handleLogMetric} className="grid grid-cols-2 gap-3 text-xs">
          <div className="col-span-2">
            <label className="mm-label">Date</label>
            <input type="date" required className="mm-input" value={metricForm.date} onChange={(e) => setMetricForm({ ...metricForm, date: e.target.value })} />
          </div>
          {(['impressions', 'reach', 'clicks', 'engagements', 'conversions', 'spend', 'revenue'] as const).map((field) => (
            <div key={field}>
              <label className="mm-label capitalize">{field}</label>
              <input type="number" min={0} step="any" required className="mm-input" value={metricForm[field]} onChange={(e) => setMetricForm({ ...metricForm, [field]: Number(e.target.value) })} />
            </div>
          ))}
          <div className="col-span-2 flex justify-end gap-2 pt-3">
            <button type="button" onClick={() => setLogOpen(false)} className="px-4 py-2 rounded-lg border border-[var(--border-subtle)] cursor-pointer">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Save Metric</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
