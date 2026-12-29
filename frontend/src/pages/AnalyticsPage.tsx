import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, Download } from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest, downloadFile } from '../lib/api';
import { fmtCompact, fmtCurrency, fmtPct, PLATFORM_COLORS, PLATFORMS } from '../lib/format';
import { KpiCard } from '../components/ui/KpiCard';
import { DataBadge } from '../components/ui/DataBadge';
import { ErrorState, LoadingState } from '../components/ui/States';

export function AnalyticsPage() {
  const { activeWorkspace } = useAuth();
  const { showToast } = useToast();

  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [platform, setPlatform] = useState('All');

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const p = new URLSearchParams({ workspace_id: String(activeWorkspace.id) });
      if (dateFrom) p.set('date_from', dateFrom);
      if (dateTo) p.set('date_to', dateTo);
      if (platform !== 'All') p.set('platform', platform);
      const res = await apiRequest(`/api/analytics?${p.toString()}`);
      setData(res);
    } catch (err: any) {
      setError(err.message || 'Failed to load analytics');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, dateFrom, dateTo, platform]);

  useEffect(() => {
    load();
  }, [load]);

  const exportCsv = async () => {
    if (!activeWorkspace) return;
    const p = new URLSearchParams({ workspace_id: String(activeWorkspace.id) });
    if (dateFrom) p.set('date_from', dateFrom);
    if (dateTo) p.set('date_to', dateTo);
    if (platform !== 'All') p.set('platform', platform);
    await downloadFile(`/api/analytics/export/csv?${p.toString()}`, 'marketmind-analytics.csv');
    showToast('Analytics CSV exported', 'success');
  };

  if (loading && !data) return <LoadingState message="Computing analytics formulas..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  const k = data?.kpis || {};
  const cur = data?.currency || 'USD';
  const forecast = data?.forecast_30d;

  return (
    <div className="space-y-6">
      <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
              <BarChart3 className="w-6 h-6 text-[#14d9c5]" /> Marketing Analytics
            </h1>
            {data?.has_demo_data ? (
              <DataBadge type="demo" label={data?.data_origin === 'mixed' ? 'Mixed Real & Demo Data' : undefined} />
            ) : (
              <DataBadge type="workspace" />
            )}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">{data?.summary}</p>
          {data?.kpi_notes?.roas_vs_roi && (
            <p className="text-[11px] text-[var(--text-muted)] mt-1">{data.kpi_notes.roas_vs_roi}</p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="mm-input py-1.5 text-xs w-auto" />
          <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="mm-input py-1.5 text-xs w-auto" />
          <select value={platform} onChange={(e) => setPlatform(e.target.value)} className="mm-input py-1.5 text-xs w-auto">
            <option value="All">All Platforms</option>
            {PLATFORMS.map((p) => <option key={p}>{p}</option>)}
          </select>
          <button onClick={exportCsv} className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-[#14d9c5] text-[#0b111c] flex items-center gap-1.5 cursor-pointer">
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
        </div>
      </div>

      {/* All 14 Analytics Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-7 gap-3">
        <KpiCard label="Impressions" value={fmtCompact(k.impressions)} accent="blue" />
        <KpiCard label="Reach" value={fmtCompact(k.reach)} accent="purple" />
        <KpiCard label="Clicks" value={fmtCompact(k.clicks)} accent="teal" />
        <KpiCard label="Eng. Rate" value={fmtPct(k.engagement_rate)} accent="rose" />
        <KpiCard label="CTR" value={fmtPct(k.ctr)} accent="teal" />
        <KpiCard label="CPC" value={fmtCurrency(k.cpc, cur)} accent="amber" />
        <KpiCard label="CPM" value={fmtCurrency(k.cpm, cur)} accent="amber" />
        <KpiCard label="CPA" value={fmtCurrency(k.cpa, cur)} accent="amber" />
        <KpiCard label="Conversions" value={fmtCompact(k.conversions)} accent="emerald" />
        <KpiCard label="Conv. Rate" value={fmtPct(k.conversion_rate)} accent="emerald" />
        <KpiCard label="Ad Spend" value={fmtCurrency(k.spend, cur)} accent="blue" />
        <KpiCard label="Revenue" value={fmtCurrency(k.revenue, cur)} accent="teal" />
        <KpiCard label="ROI" value={fmtPct(k.roi)} accent="purple" />
        <KpiCard label="ROAS" value={`${k.roas ?? 0}x`} accent="teal" />
      </div>

      {forecast && (
        <div className="mm-card p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div>
            <div className="font-semibold text-[#14d9c5]">30-Day Directional Forecast ({forecast.confidence})</div>
            <div className="text-[var(--text-muted)]">{forecast.methodology}</div>
          </div>
          <div className="flex flex-wrap gap-4">
            <span>Projected Conversions: <strong>{forecast.projected_conversions}</strong></span>
            <span>Projected Spend: <strong>{fmtCurrency(forecast.projected_spend, cur)}</strong></span>
            <span>Projected Revenue: <strong>{fmtCurrency(forecast.projected_revenue, cur)}</strong></span>
            <span>Projected ROAS: <strong>{forecast.projected_roas}x</strong></span>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="mm-card p-5">
          <h3 className="text-sm font-semibold mb-3">Conversion Funnel Analysis</h3>
          <div className="space-y-3">
            {(data?.funnel || []).map((stage: any, idx: number) => {
              const widths = [100, 74, 52, 34, 18];
              return (
                <div key={stage.stage} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="font-medium">{stage.stage}</span>
                    <span className="text-[var(--text-muted)]">
                      {fmtCompact(stage.value)} <strong className="text-[#14d9c5]">({stage.rate}%)</strong>
                    </span>
                  </div>
                  <div className="h-7 rounded-lg bg-[var(--bg-surface-elevated)] overflow-hidden">
                    <div
                      className="h-full rounded-lg transition-all"
                      style={{
                        width: `${Math.max(8, widths[idx] || 15)}%`,
                        background: idx % 2 === 0 ? '#14D9C5' : '#8B5CF6',
                        opacity: 0.9 - idx * 0.1,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="mm-card p-5">
          <h3 className="text-sm font-semibold mb-3">Platform Performance Comparison (Revenue vs. Spend)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.platform_breakdown || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis dataKey="platform" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="spend" name="Spend" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="revenue" name="Revenue" fill="#14D9C5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="mm-card p-5">
          <h3 className="text-sm font-semibold mb-3">Performance Trends (CTR % & Conv Rate %)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data?.timeseries || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area type="monotone" dataKey="ctr" name="CTR %" stroke="#14D9C5" fill="#14D9C5" fillOpacity={0.18} />
                <Area type="monotone" dataKey="conversion_rate" name="Conv Rate %" stroke="#8B5CF6" fill="#8B5CF6" fillOpacity={0.18} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mm-card p-5">
          <h3 className="text-sm font-semibold mb-3">Budget Utilization by Platform (%)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.platform_breakdown || []} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis type="number" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <YAxis type="category" dataKey="platform" width={80} tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="budget_utilization" name="Utilization %" radius={[0, 5, 5, 0]}>
                  {(data?.platform_breakdown || []).map((e: any) => (
                    <Cell key={e.platform} fill={PLATFORM_COLORS[e.platform] || '#14D9C5'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
