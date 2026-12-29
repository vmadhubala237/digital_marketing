import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  DollarSign,
  Eye,
  Heart,
  Layers,
  MousePointerClick,
  Target,
  TrendingUp,
  Users,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { fmtCompact, fmtCurrency, fmtDateTime, fmtPct, PLATFORM_COLORS, PLATFORMS } from '../lib/format';
import { KpiCard } from '../components/ui/KpiCard';
import { DataBadge } from '../components/ui/DataBadge';
import { StatusBadge } from '../components/ui/StatusBadge';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';

export function OverviewPage() {
  const { activeWorkspace } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [platform, setPlatform] = useState('All');
  const [campaignId, setCampaignId] = useState('');

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams({ workspace_id: String(activeWorkspace.id) });
      if (dateFrom) params.set('date_from', dateFrom);
      if (dateTo) params.set('date_to', dateTo);
      if (platform && platform !== 'All') params.set('platform', platform);
      if (campaignId) params.set('campaign_id', campaignId);
      const res = await apiRequest(`/api/dashboard?${params.toString()}`);
      setData(res);
    } catch (err: any) {
      setError(err.message || 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, dateFrom, dateTo, platform, campaignId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading && !data) return <LoadingState message="Calculating live marketing KPIs..." />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  const k = data?.kpis || {};
  const cur = data?.currency || 'USD';
  const healthSum = data?.health_summary || {};
  const allCampaigns = data?.campaigns || [];

  return (
    <div className="space-y-6">
      {/* Header & Filters */}
      <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight">Overview Dashboard</h1>
            {data?.has_demo_data ? (
              <DataBadge type="demo" />
            ) : (
              <DataBadge type="workspace" />
            )}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Executive marketing performance for <strong>{data?.workspace_name}</strong> — all metrics computed directly from stored campaign records.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="mm-input w-auto py-1.5 text-xs"
            title="Start Date"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="mm-input w-auto py-1.5 text-xs"
            title="End Date"
          />
          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            className="mm-input w-auto py-1.5 text-xs"
          >
            <option value="All">All Platforms</option>
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <select
            value={campaignId}
            onChange={(e) => setCampaignId(e.target.value)}
            className="mm-input w-auto py-1.5 text-xs max-w-[200px]"
          >
            <option value="">All Campaigns</option>
            {allCampaigns.map((c: any) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
          {(dateFrom || dateTo || platform !== 'All' || campaignId) && (
            <button
              onClick={() => {
                setDateFrom('');
                setDateTo('');
                setPlatform('All');
                setCampaignId('');
              }}
              className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 cursor-pointer"
            >
              Reset
            </button>
          )}
        </div>
      </div>

      {/* 12 KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6 gap-3.5">
        <KpiCard label="Total Campaigns" value={k.total_campaigns ?? 0} icon={Layers} accent="teal" subtext={`${k.draft_campaigns ?? 0} draft`} />
        <KpiCard label="Active Campaigns" value={k.active_campaigns ?? 0} icon={Activity} accent="emerald" subtext={`${k.paused_campaigns ?? 0} paused`} />
        <KpiCard label="Total Impressions" value={fmtCompact(k.impressions)} icon={Eye} accent="blue" />
        <KpiCard label="Total Reach" value={fmtCompact(k.reach)} icon={Users} accent="purple" />
        <KpiCard label="Engagement Rate" value={fmtPct(k.engagement_rate)} icon={Heart} accent="rose" subtext={`${fmtCompact(k.engagements)} eng`} />
        <KpiCard label="Click-Through Rate" value={fmtPct(k.ctr)} icon={MousePointerClick} accent="teal" subtext={`${fmtCompact(k.clicks)} clicks`} />
        <KpiCard label="Total Conversions" value={fmtCompact(k.conversions)} icon={Target} accent="emerald" subtext={`${fmtPct(k.conversion_rate)} CVR`} />
        <KpiCard label="Cost Per Click (CPC)" value={fmtCurrency(k.cpc, cur)} icon={DollarSign} accent="amber" />
        <KpiCard label="Cost Per Acquisition" value={fmtCurrency(k.cpa, cur)} icon={DollarSign} accent="amber" />
        <KpiCard label="ROAS" value={`${Number(k.roas ?? 0).toFixed(2)}x`} icon={TrendingUp} accent="teal" subtext={`Rev: ${fmtCurrency(k.revenue, cur)}`} />
        <KpiCard label="Marketing ROI" value={fmtPct(k.roi)} icon={BarChart3} accent="purple" />
        <KpiCard label="Total Ad Spend" value={fmtCurrency(k.spend, cur)} icon={DollarSign} accent="blue" subtext={`${k.budget_utilization ?? 0}% of budget`} />
      </div>

      {allCampaigns.length === 0 ? (
        <EmptyState
          icon={Layers}
          title="No campaigns in this workspace yet"
          description="Create your first campaign in Campaign Manager or load clearly labeled simulated demo data inside Settings."
        />
      ) : (
        <>
          {/* Charts Row 1 */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
            <div className="mm-card p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-sm font-semibold">Campaign Performance Trend</h3>
                  <p className="text-[11px] text-[var(--text-muted)]">Daily revenue vs. advertising spend</p>
                </div>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.timeseries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#94a3b8' }} tickFormatter={(v) => v.slice(5)} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="revenue" name="Revenue" stroke="#14D9C5" strokeWidth={2.2} dot={false} />
                    <Line type="monotone" dataKey="spend" name="Spend" stroke="#8B5CF6" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mm-card p-5">
              <div className="mb-4">
                <h3 className="text-sm font-semibold">Impressions & Reach</h3>
                <p className="text-[11px] text-[var(--text-muted)]">Daily visibility footprint across selected channels</p>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.timeseries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#94a3b8' }} tickFormatter={(v) => v.slice(5)} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Area type="monotone" dataKey="impressions" name="Impressions" stroke="#38BDF8" fill="#38BDF8" fillOpacity={0.18} />
                    <Area type="monotone" dataKey="reach" name="Reach" stroke="#14D9C5" fill="#14D9C5" fillOpacity={0.18} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Charts Row 2 */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="mm-card p-5">
              <h3 className="text-sm font-semibold mb-1">Engagement Analytics</h3>
              <p className="text-[11px] text-[var(--text-muted)] mb-4">Clicks and engagements over time</p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.timeseries.slice(-14)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} tickFormatter={(v) => v.slice(5)} />
                    <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Bar dataKey="engagements" name="Engagements" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="clicks" name="Clicks" fill="#14D9C5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mm-card p-5">
              <h3 className="text-sm font-semibold mb-1">Conversion Performance</h3>
              <p className="text-[11px] text-[var(--text-muted)] mb-4">Daily conversions volume</p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.timeseries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} tickFormatter={(v) => v.slice(5)} />
                    <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Area type="monotone" dataKey="conversions" name="Conversions" stroke="#10B981" fill="#10B981" fillOpacity={0.22} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mm-card p-5">
              <h3 className="text-sm font-semibold mb-1">Platform Comparison (ROAS)</h3>
              <p className="text-[11px] text-[var(--text-muted)] mb-4">Return on ad spend by channel</p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.platform_breakdown} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis type="number" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis type="category" dataKey="platform" tick={{ fontSize: 10, fill: '#94a3b8' }} width={76} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Bar dataKey="roas" name="ROAS (x)" radius={[0, 5, 5, 0]}>
                      {data.platform_breakdown.map((entry: any) => (
                        <Cell key={entry.platform} fill={PLATFORM_COLORS[entry.platform] || '#14D9C5'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Bottom Grid: Budget, Health, Top Campaigns, Recs & Activity */}
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
            {/* Top Performing Campaigns */}
            <div className="mm-card p-5 xl:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold">Top-Performing Campaigns & Budget Utilization</h3>
                <Link to="/campaigns" className="text-xs text-[#14d9c5] hover:underline flex items-center gap-1">
                  View all <ArrowUpRight className="w-3.5 h-3.5" />
                </Link>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-[var(--text-muted)] border-b border-[var(--border-subtle)]">
                      <th className="pb-2.5 font-medium">Campaign</th>
                      <th className="pb-2.5 font-medium">Platform</th>
                      <th className="pb-2.5 font-medium">Health</th>
                      <th className="pb-2.5 font-medium">Budget Util</th>
                      <th className="pb-2.5 font-medium text-right">Conv</th>
                      <th className="pb-2.5 font-medium text-right">ROAS</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {(data.top_campaigns || []).map((c: any) => (
                      <tr key={c.id} className="hover:bg-[var(--bg-surface-elevated)]/60">
                        <td className="py-3 pr-2">
                          <Link to={`/campaigns/${c.id}`} className="font-medium hover:text-[#14d9c5]">
                            {c.name}
                          </Link>
                        </td>
                        <td className="py-3 pr-2 text-[var(--text-muted)]">{c.platform}</td>
                        <td className="py-3 pr-2">
                          <StatusBadge label={c.health.label} />
                        </td>
                        <td className="py-3 pr-2 w-32">
                          <div className="flex items-center gap-2">
                            <div className="flex-1 h-1.5 rounded-full bg-slate-700/40 overflow-hidden">
                              <div
                                className="h-full rounded-full bg-[#14d9c5]"
                                style={{ width: `${Math.min(100, c.budget_utilization)}%` }}
                              />
                            </div>
                            <span className="text-[10px] text-[var(--text-muted)] w-8">{c.budget_utilization}%</span>
                          </div>
                        </td>
                        <td className="py-3 text-right font-medium">{c.metrics.conversions}</td>
                        <td className="py-3 text-right font-semibold text-[#14d9c5]">{c.metrics.roas}x</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Health Indicators */}
            <div className="mm-card p-5 space-y-4">
              <h3 className="text-sm font-semibold">Campaign Health Indicators</h3>
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                {[
                  { label: 'Excellent', count: healthSum.excellent ?? 0, color: 'text-[#14d9c5]' },
                  { label: 'Healthy', count: healthSum.healthy ?? 0, color: 'text-emerald-400' },
                  { label: 'Needs Review', count: healthSum.needs_review ?? 0, color: 'text-amber-400' },
                  { label: 'At Risk', count: healthSum.at_risk ?? 0, color: 'text-rose-400' },
                ].map((item) => (
                  <div key={item.label} className="mm-card-elevated p-3">
                    <div className="text-[11px] text-[var(--text-muted)]">{item.label}</div>
                    <div className={`text-xl font-bold mt-1 ${item.color}`}>{item.count}</div>
                  </div>
                ))}
              </div>

              <div className="pt-2 border-t border-[var(--border-subtle)]">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold flex items-center gap-1.5">
                    <Zap className="w-3.5 h-3.5 text-[#8b5cf6]" /> AI Recommendations
                  </span>
                  <Link to="/optimization" className="text-[11px] text-[#14d9c5] hover:underline">Review</Link>
                </div>
                <div className="space-y-2">
                  {(data.ai_recommendations || []).slice(0, 3).map((r: any) => (
                    <div key={r.id} className="p-2.5 rounded-lg bg-[var(--bg-surface-elevated)] border border-[var(--border-subtle)] text-[11px]">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium truncate">{r.title}</span>
                        <StatusBadge label={r.priority} />
                      </div>
                      <p className="text-[var(--text-muted)] mt-1 truncate">{r.expected_impact}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* Recent Activities */}
          <div className="mm-card p-5">
            <h3 className="text-sm font-semibold mb-3">Recent Marketing Activities</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {(data.recent_activities || []).map((a: any) => (
                <div key={a.id} className="mm-card-elevated p-3.5 text-xs">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-semibold truncate">{a.title}</span>
                    <span className="text-[10px] text-[#14d9c5] shrink-0">{a.category}</span>
                  </div>
                  <p className="text-[var(--text-muted)] line-clamp-2">{a.message}</p>
                  <div className="text-[10px] text-[var(--text-muted)] mt-1.5">{fmtDateTime(a.created_at)}</div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
