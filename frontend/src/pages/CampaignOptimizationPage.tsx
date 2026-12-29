import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bot,
  Check,
  Download,
  Edit3,
  FileSpreadsheet,
  GitCompare,
  Play,
  ShieldAlert,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import {
  Bar,
  BarChart,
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
import { apiRequest, downloadFile, getToken } from '../lib/api';
import { DataBadge } from '../components/ui/DataBadge';
import { KpiCard } from '../components/ui/KpiCard';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { EmptyState, LoadingState } from '../components/ui/States';

const KPIS = [
  ['impressions', 'Impressions'],
  ['clicks', 'Clicks'],
  ['spend', 'Spend'],
  ['conversions', 'Conversions'],
  ['ctr', 'CTR %'],
  ['cpc', 'CPC'],
  ['cpm', 'CPM'],
  ['cpa', 'CPA'],
  ['conversion_rate', 'CVR %'],
  ['roas', 'ROAS'],
  ['roi', 'ROI %'],
];

const MAPPING_FIELDS: Array<[string, string]> = [
  ['campaign', 'Campaign Name *'],
  ['platform', 'Platform'],
  ['date', 'Campaign Date'],
  ['impressions', 'Impressions'],
  ['clicks', 'Clicks'],
  ['spend', 'Spend / Cost'],
  ['conversions', 'Conversions'],
  ['value', 'Revenue / Conv. Value'],
  ['reach', 'Reach'],
  ['engagements', 'Engagements'],
  ['leads', 'Leads'],
  ['currency', 'Currency'],
];

const REC_FILTERS = ['All Campaigns', 'High Priority', 'Medium Priority', 'Low Priority', 'Approved', 'Pending', 'Rejected'];

const fmt = (v: number | null | undefined) =>
  v == null ? 'N/A' : v.toLocaleString(undefined, { maximumFractionDigits: 2 });

const fmtBytes = (bytes?: number) => {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
};

export function CampaignOptimizationPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [reports, setReports] = useState<any[]>([]);
  const [current, setCurrent] = useState<any>(null);
  const [platform, setPlatform] = useState('Google Ads');
  const [period, setPeriod] = useState('');
  const [metric, setMetric] = useState('spend');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  // Stage 1-2: Preview & Column Mapping state
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [previewData, setPreviewData] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [runAgents, setRunAgents] = useState(true);

  // Stage 4: Recommendation filtering & editing
  const [recFilter, setRecFilter] = useState('All Campaigns');
  const [editingRec, setEditingRec] = useState<any>(null);
  const [editForm, setEditForm] = useState({
    recommended_action: '',
    expected_impact: '',
    priority: 'Medium',
    implementation_status: 'Not Started',
    notes: '',
    actual_outcome: '',
  });

  // Stage 5: Compare reports modal
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [compareData, setCompareData] = useState<any[] | null>(null);

  const base = '/api/campaign-optimization/reports';
  const q = `?workspace_id=${activeWorkspace?.id ?? ''}`;

  const load = useCallback(async (selectId?: number) => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const list = await apiRequest<any[]>(base + q);
      setReports(list);
      if (selectId) {
        setCurrent(list.find((r) => r.id === selectId) ?? list[0] ?? null);
      } else {
        setCurrent((prev: any) => (prev ? list.find((r) => r.id === prev.id) ?? list[0] ?? null : list[0] ?? null));
      }
    } catch (e: any) {
      setError(e.message || 'Failed to load uploaded reports');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, q]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleFileSelected(file?: File) {
    if (!file || busy) return;
    if (!activeWorkspace) {
      setError('No active workspace selected.');
      return;
    }
    setBusy(true);
    setError('');
    const body = new FormData();
    body.append('file', file);
    try {
      const token = getToken();
      const res = await fetch(`${base}/preview${q}`, {
        method: 'POST',
        body,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = typeof data.detail === 'string'
          ? data.detail
          : Array.isArray(data.detail) ? data.detail.map((d: any) => d.msg).filter(Boolean).join(', ') : '';
        throw new Error(detail || `Preview failed (${res.status})`);
      }
      setPendingFile(file);
      setPreviewData(data);
      setMapping(data.detected_mapping || {});
      if (!period && data.date_range_detected) {
        setPeriod(data.date_range_detected);
      }
      if (data.platforms_detected?.length === 1) {
        const det = data.platforms_detected[0];
        if (['Google Ads', 'Meta Ads', 'Generic'].includes(det)) setPlatform(det);
      }
      showToast(`Preview extracted for "${file.name}" (${data.row_count} rows)`, 'info');
    } catch (e: any) {
      setPendingFile(null);
      setPreviewData(null);
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function runAnalysis() {
    if (!pendingFile || busy || !activeWorkspace) return;
    setBusy(true);
    setError('');
    const body = new FormData();
    body.append('file', pendingFile);
    body.append('platform', platform);
    body.append('period', period);
    body.append('column_mapping', JSON.stringify(mapping));
    body.append('run_ai_agents', String(runAgents));
    try {
      const token = getToken();
      const res = await fetch(base + q, {
        method: 'POST',
        body,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = typeof data.detail === 'string'
          ? data.detail
          : Array.isArray(data.detail) ? data.detail.map((d: any) => d.msg).filter(Boolean).join(', ') : '';
        throw new Error(detail || `Analysis failed (${res.status})`);
      }
      showToast(`Analysed "${pendingFile.name}" and generated AI recommendations`, 'success');
      setPendingFile(null);
      setPreviewData(null);
      setMapping({});
      await load(data.id);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function updateRecommendation(recId: number, patch: Record<string, any>, toastMsg: string) {
    if (!activeWorkspace || !current) return;
    try {
      const updated = await apiRequest<any>(`${base}/${current.id}/recommendations/${recId}${q}`, {
        method: 'PUT',
        body: JSON.stringify(patch),
      });
      setCurrent((prev: any) => {
        if (!prev) return prev;
        const recs = (prev.detailed_recommendations || []).map((r: any) => (r.id === recId ? updated : r));
        return { ...prev, detailed_recommendations: recs };
      });
      setReports((prev) =>
        prev.map((rep) =>
          rep.id === current.id
            ? { ...rep, detailed_recommendations: (rep.detailed_recommendations || []).map((r: any) => (r.id === recId ? updated : r)) }
            : rep
        )
      );
      showToast(toastMsg, 'success');
    } catch (e: any) {
      showToast(e.message || 'Could not update recommendation', 'error');
    }
  }

  function openEditModal(rec: any) {
    setEditingRec(rec);
    setEditForm({
      recommended_action: rec.recommended_action || '',
      expected_impact: rec.expected_impact || '',
      priority: rec.priority || 'Medium',
      implementation_status: rec.implementation_status || 'Not Started',
      notes: rec.notes || '',
      actual_outcome: rec.actual_outcome || '',
    });
  }

  async function saveEditModal(e: React.FormEvent) {
    e.preventDefault();
    if (!editingRec) return;
    await updateRecommendation(editingRec.id, editForm, 'Recommendation updated');
    setEditingRec(null);
  }

  async function remove(id: number) {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Delete Uploaded Report',
      message: 'Remove this imported campaign report analysis and its recommendations permanently?',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    try {
      await apiRequest(`${base}/${id}${q}`, { method: 'DELETE' });
      setCompareIds((prev) => prev.filter((x) => x !== id));
      showToast('Imported report removed', 'info');
      await load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function handleCompare() {
    if (!activeWorkspace || compareIds.length < 2) return;
    try {
      const list = await apiRequest<any[]>(`${base}/compare${q}&ids=${compareIds.join(',')}`);
      setCompareData(list);
    } catch (e: any) {
      showToast(e.message || 'Failed to compare reports', 'error');
    }
  }

  const detailedRecs: any[] = current?.detailed_recommendations || [];
  const filteredRecs = useMemo(() => {
    return detailedRecs.filter((r) => {
      if (recFilter === 'All Campaigns') return true;
      if (recFilter === 'High Priority') return r.priority === 'High';
      if (recFilter === 'Medium Priority') return r.priority === 'Medium';
      if (recFilter === 'Low Priority') return r.priority === 'Low';
      if (recFilter === 'Approved') return r.approval_status === 'Approved';
      if (recFilter === 'Pending') return r.approval_status === 'Pending';
      if (recFilter === 'Rejected') return r.approval_status === 'Rejected';
      return true;
    });
  }, [detailedRecs, recFilter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
              <FileSpreadsheet className="w-6 h-6 text-[#14d9c5]" /> Ad Report Analyzer & AI Campaign Optimization
            </h1>
            <DataBadge type="workspace" label="Real Imported Reports" />
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Upload exported Google Ads, Meta Ads, CSV, XLSX, or structured PDF reports for KPI verification and AI agent optimization.{' '}
            <Link className="underline text-[#14d9c5]" to="/campaigns">Campaign Manager</Link>
          </p>
        </div>
        {compareIds.length >= 2 && (
          <button
            onClick={handleCompare}
            className="px-3.5 py-2 rounded-xl bg-[#8b5cf6] hover:bg-[#7c3aed] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <GitCompare className="w-4 h-4" /> Compare Selected ({compareIds.length})
          </button>
        )}
      </div>

      {/* Stage 1: Upload Box */}
      <div
        className="mm-card p-5 space-y-4 border-dashed"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          handleFileSelected(e.dataTransfer.files[0]);
        }}
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
          <div>
            <label className="mm-label">Ad Platform</label>
            <select
              aria-label="Ad Platform"
              className="mm-input text-xs"
              value={platform}
              onChange={(e) => setPlatform(e.target.value)}
            >
              {['Google Ads', 'Meta Ads', 'LinkedIn', 'TikTok', 'Generic'].map((p) => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mm-label">Reporting Period (optional)</label>
            <input
              aria-label="Reporting Period"
              className="mm-input text-xs"
              placeholder="e.g., Last 7 days or 2026-01-01 to 2026-01-31"
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
            />
          </div>
          <div>
            <label className="mm-label">Upload Report (CSV, XLSX, or tabular PDF — max 5 MB)</label>
            <label className="mm-input text-xs flex items-center gap-2 cursor-pointer">
              <Upload className="w-4 h-4 text-[#14d9c5] shrink-0" />
              <span className="truncate">
                {busy ? 'Processing file...' : pendingFile ? pendingFile.name : 'Choose CSV / XLSX / PDF or drop here'}
              </span>
              <input
                type="file"
                accept=".csv,.xlsx,.pdf"
                className="sr-only"
                disabled={busy || !activeWorkspace}
                onChange={(e) => {
                  handleFileSelected(e.target.files?.[0]);
                  e.target.value = '';
                }}
              />
            </label>
          </div>
        </div>

        {error && (
          <p role="alert" className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/25 rounded-lg px-3 py-2">
            {error}
          </p>
        )}

        {/* Stage 2: Preview & Column Mapping */}
        {previewData && (
          <div className="mm-card-elevated p-4 space-y-4 border-[#14d9c5]/30">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-[#14d9c5]">
                  Step 2: Preview & Column Mapping — {previewData.filename}
                </h2>
                <p className="text-[11px] text-[var(--text-muted)]">
                  Format: <strong>{previewData.file_format}</strong> · Size: <strong>{fmtBytes(previewData.file_size)}</strong> · Rows: <strong>{previewData.row_count}</strong> · Campaigns detected: <strong>{previewData.campaign_count}</strong>
                  {previewData.date_range_detected ? ` · Dates: ${previewData.date_range_detected}` : ''}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-1.5 text-xs text-[var(--text-secondary)] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={runAgents}
                    onChange={(e) => setRunAgents(e.target.checked)}
                    className="accent-[#8b5cf6]"
                  />
                  Trigger AI Agent Optimization
                </label>
                <button
                  type="button"
                  onClick={() => { setPendingFile(null); setPreviewData(null); }}
                  className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={runAnalysis}
                  className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5" /> Analyze & Optimize
                </button>
              </div>
            </div>

            {(previewData.warnings || []).map((w: string) => (
              <p key={w} className="text-xs text-amber-400 bg-amber-500/10 border border-amber-500/25 rounded-lg px-3 py-2">
                {w}
              </p>
            ))}

            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                Column Mapping (Auto-detected — adjust if your headers differ)
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
                {MAPPING_FIELDS.map(([field, label]) => (
                  <div key={field}>
                    <label className="block text-[10px] text-[var(--text-muted)] mb-1">{label}</label>
                    <select
                      className="mm-input py-1 text-[11px]"
                      value={mapping[field] || ''}
                      onChange={(e) => setMapping((prev) => ({ ...prev, [field]: e.target.value }))}
                    >
                      <option value="">— Not Mapped —</option>
                      {(previewData.headers || []).map((h: string) => (
                        <option key={h} value={h}>{h}</option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            </div>

            {previewData.preview_rows?.length > 0 && (
              <div className="overflow-x-auto max-h-56 border border-[var(--border-subtle)] rounded-lg">
                <table className="w-full text-[11px]">
                  <thead className="bg-[var(--bg-surface)] sticky top-0">
                    <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                      {previewData.headers.map((h: string) => (
                        <th key={h} className="text-left py-1.5 px-2.5 whitespace-nowrap">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {previewData.preview_rows.map((row: Record<string, string>, idx: number) => (
                      <tr key={idx}>
                        {previewData.headers.map((h: string) => (
                          <td key={h} className="py-1.5 px-2.5 whitespace-nowrap text-[var(--text-secondary)]">
                            {row[h] || '—'}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {/* History Selector */}
      {reports.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {reports.map((r) => {
            const checked = compareIds.includes(r.id);
            return (
              <div
                key={r.id}
                className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs border transition-colors ${
                  current?.id === r.id
                    ? 'bg-[#14d9c5]/15 border-[#14d9c5]/40 text-[#14d9c5]'
                    : 'border-[var(--border-subtle)] text-[var(--text-secondary)]'
                }`}
              >
                <input
                  type="checkbox"
                  title="Select to compare"
                  checked={checked}
                  onChange={() =>
                    setCompareIds((prev) => (checked ? prev.filter((x) => x !== r.id) : [...prev, r.id]))
                  }
                  className="accent-[#8b5cf6] cursor-pointer"
                />
                <button onClick={() => setCurrent(r)} className="font-medium cursor-pointer">
                  {r.filename}
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Main Analysis Dashboard */}
      {loading ? (
        <LoadingState message="Loading imported report analyses..." />
      ) : !current ? (
        <EmptyState
          icon={FileSpreadsheet}
          title="No imported ad reports yet"
          description="Upload a CSV, XLSX, or tabular PDF ad report above to preview columns, calculate verified KPIs, and generate human-reviewed AI optimization proposals."
        />
      ) : (
        <div className="space-y-5">
          {/* Metadata & Export Bar */}
          <div className="mm-card p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="space-y-0.5">
              <div className="flex flex-wrap items-center gap-2">
                <strong className="text-sm">{current.filename}</strong>
                <span className="px-2 py-0.5 rounded bg-[var(--bg-surface-elevated)] text-[#14d9c5] text-[10px]">
                  {current.file_format || 'CSV'} · {fmtBytes(current.file_size)}
                </span>
                <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 text-[10px]">
                  {current.campaigns?.length || 0} Campaign(s)
                </span>
              </div>
              <div className="text-[var(--text-muted)]">
                Platform: <strong>{current.platform}</strong> · Period: <strong>{current.period || 'Not given'}</strong> · Currency: <strong>{current.currency || 'Not stated'}</strong>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {current.agent_run_id && (
                <Link
                  to="/agents"
                  className="px-3 py-1.5 rounded-lg border border-[#8b5cf6]/35 bg-[#8b5cf6]/10 text-[#c4b5fd] flex items-center gap-1"
                >
                  <Bot className="w-3.5 h-3.5" /> Agent Run #{current.agent_run_id}
                </Link>
              )}
              <button
                onClick={() => downloadFile(`${base}/${current.id}/download/pdf${q}`, `${current.filename}_optimization.pdf`)}
                className="px-3 py-1.5 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold flex items-center gap-1 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" /> Export PDF
              </button>
              <button
                onClick={() => downloadFile(`${base}/${current.id}/download/csv${q}`, `${current.filename}_kpis.csv`)}
                className="px-3 py-1.5 rounded-lg border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" /> Export CSV
              </button>
              <button
                onClick={() => remove(current.id)}
                className="px-3 py-1.5 rounded-lg border border-rose-500/30 text-rose-400 hover:bg-rose-500/10 flex items-center gap-1 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" /> Delete
              </button>
            </div>
          </div>

          {current.ai_summary && (
            <div className="mm-card p-4 flex items-start gap-2.5 text-xs">
              <Bot className="w-4 h-4 text-[#8b5cf6] shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold text-[#c4b5fd] mb-0.5">AI Orchestration Summary</div>
                <p className="text-[var(--text-secondary)]">{current.ai_summary}</p>
              </div>
            </div>
          )}

          {(current.warnings || []).map((w: string) => (
            <p key={w} className="text-xs text-amber-400 bg-amber-500/10 border border-amber-500/25 rounded-lg px-3 py-2">
              {w}
            </p>
          ))}

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
            {KPIS.map(([k, label]) => (
              <KpiCard key={k} label={label} value={fmt(current.totals?.[k])} accent={k === 'roas' || k === 'roi' ? 'teal' : 'blue'} />
            ))}
          </div>
          <p className="text-[11px] text-[var(--text-muted)]">
            {current.kpi_notes?.roas_vs_roi || 'ROAS = Revenue / Spend (multiplier); ROI = ((Revenue - Spend) / Spend) * 100% (net return percentage).'}
          </p>

          {/* Charts */}
          <div className={`grid grid-cols-1 ${current.date_series?.length > 1 ? 'xl:grid-cols-2' : ''} gap-4`}>
            <div className="mm-card p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold">Campaign Comparison</h2>
                <select
                  aria-label="Chart Metric"
                  className="mm-input w-auto py-1 text-xs"
                  value={metric}
                  onChange={(e) => setMetric(e.target.value)}
                >
                  {KPIS.map(([k, label]) => (
                    <option key={k} value={k}>{label} by campaign</option>
                  ))}
                </select>
              </div>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={current.campaigns}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                  <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                  <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                  <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                  <Bar dataKey={metric} fill="#14D9C5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            {current.date_series?.length > 1 && (
              <div className="mm-card p-5">
                <h2 className="text-sm font-semibold mb-3">Performance Trend Across Dates</h2>
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={current.date_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="spend" name="Spend" stroke="#8B5CF6" strokeWidth={2} />
                    <Line type="monotone" dataKey="clicks" name="Clicks" stroke="#14D9C5" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Campaign Table */}
          <div className="mm-card p-5 overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                  <th className="text-left py-2 pr-3">Campaign</th>
                  {KPIS.map(([k, l]) => (
                    <th key={k} className="text-right py-2 px-2 whitespace-nowrap">{l}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {(current.campaigns || []).map((c: any) => (
                  <tr key={c.name}>
                    <td className="py-2.5 pr-3 font-medium">
                      {c.name}
                      {c.platform && <span className="text-[10px] text-[var(--text-muted)] ml-1.5">({c.platform})</span>}
                    </td>
                    {KPIS.map(([k]) => (
                      <td key={k} className="text-right py-2.5 px-2">{fmt(c[k])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Stage 4: Recommendations & Human Approval */}
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold">AI Optimization Recommendations ({filteredRecs.length})</h2>
                <p className="text-[11px] text-[var(--text-muted)] flex items-center gap-1.5 mt-0.5">
                  <ShieldAlert className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                  No live Google Ads or Meta Ads budgets are modified automatically. Approve, edit, and track implementation manually.
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {REC_FILTERS.map((f) => (
                  <button
                    key={f}
                    onClick={() => setRecFilter(f)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border cursor-pointer ${
                      recFilter === f
                        ? 'bg-[#14d9c5]/15 border-[#14d9c5]/40 text-[#14d9c5]'
                        : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
            </div>

            {filteredRecs.length === 0 ? (
              <div className="mm-card p-6 text-center text-xs text-[var(--text-muted)]">
                No recommendations match the selected filter ({recFilter}).
              </div>
            ) : (
              filteredRecs.map((rec: any, idx: number) => (
                <div key={rec.id ?? idx} className="mm-card p-4 space-y-3 text-xs">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge label={rec.priority || 'Medium'} />
                        <StatusBadge label={rec.approval_status || 'Pending'} />
                        {rec.implementation_status && rec.implementation_status !== 'Not Started' && (
                          <span className="px-2 py-0.5 rounded-full text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/25">
                            {rec.implementation_status}
                          </span>
                        )}
                        <span className="px-2 py-0.5 rounded-full text-[10px] bg-sky-500/10 text-sky-400 border border-sky-500/25">
                          Confidence: {rec.confidence_level || 'Medium'}
                        </span>
                        <span className="text-[10px] text-[#a78bfa]">{rec.agent_source}</span>
                      </div>
                      <h3 className="text-sm font-semibold">{rec.campaign_name}: {rec.identified_issue}</h3>
                    </div>

                    {rec.id && (
                      <div className="flex flex-wrap gap-1.5">
                        {rec.approval_status !== 'Approved' && (
                          <button
                            onClick={() => updateRecommendation(rec.id, { approval_status: 'Approved' }, 'Recommendation approved')}
                            className="px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/25 flex items-center gap-1 cursor-pointer"
                          >
                            <Check className="w-3.5 h-3.5" /> Approve
                          </button>
                        )}
                        {rec.approval_status !== 'Rejected' && (
                          <button
                            onClick={() => updateRecommendation(rec.id, { approval_status: 'Rejected' }, 'Recommendation rejected')}
                            className="px-2.5 py-1 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/30 hover:bg-rose-500/20 flex items-center gap-1 cursor-pointer"
                          >
                            <X className="w-3.5 h-3.5" /> Reject
                          </button>
                        )}
                        <button
                          onClick={() => openEditModal(rec)}
                          className="px-2.5 py-1 rounded-lg border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer"
                        >
                          <Edit3 className="w-3.5 h-3.5" /> Edit / Track
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-2.5">
                    <div className="mm-card-elevated p-3">
                      <div className="text-[10px] uppercase text-rose-400 font-semibold mb-1">Explanation & Evidence</div>
                      <p className="text-[var(--text-secondary)]">{rec.explanation || rec.supporting_evidence}</p>
                      <p className="text-[10px] text-[var(--text-muted)] mt-1">{rec.supporting_evidence}</p>
                    </div>
                    <div className="mm-card-elevated p-3">
                      <div className="text-[10px] uppercase text-sky-400 font-semibold mb-1">Supporting KPI Values</div>
                      <div className="space-y-0.5 text-[var(--text-secondary)]">
                        {Object.entries(rec.supporting_kpi_values || {}).map(([k, v]) => (
                          <div key={k} className="flex justify-between">
                            <span className="text-[var(--text-muted)]">{k}:</span>
                            <strong>{v == null ? 'N/A' : String(v)}</strong>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div className="mm-card-elevated p-3">
                      <div className="text-[10px] uppercase text-[#14d9c5] font-semibold mb-1">Recommended Action</div>
                      <p className="text-[var(--text-secondary)]">{rec.recommended_action}</p>
                    </div>
                    <div className="mm-card-elevated p-3">
                      <div className="text-[10px] uppercase text-[#a78bfa] font-semibold mb-1">Expected Impact</div>
                      <p className="text-[var(--text-secondary)]">{rec.expected_impact}</p>
                    </div>
                  </div>

                  {(rec.notes || rec.actual_outcome) && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                      {rec.notes && (
                        <div className="px-3 py-2 rounded-lg bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)]">
                          <strong>Reviewer Notes:</strong> {rec.notes}
                        </div>
                      )}
                      {rec.actual_outcome && (
                        <div className="px-3 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-emerald-300">
                          <strong>Actual Outcome:</strong> {rec.actual_outcome}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Edit / Track Modal */}
      <Modal open={Boolean(editingRec)} onClose={() => setEditingRec(null)} title="Edit & Track Recommendation">
        <form onSubmit={saveEditModal} className="space-y-3 text-xs">
          <div>
            <label className="mm-label">Recommended Action</label>
            <textarea
              required
              rows={3}
              className="mm-input"
              value={editForm.recommended_action}
              onChange={(e) => setEditForm((p) => ({ ...p, recommended_action: e.target.value }))}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mm-label">Priority</label>
              <select className="mm-input" value={editForm.priority} onChange={(e) => setEditForm((p) => ({ ...p, priority: e.target.value }))}>
                <option>High</option><option>Medium</option><option>Low</option>
              </select>
            </div>
            <div>
              <label className="mm-label">Implementation Status</label>
              <select className="mm-input" value={editForm.implementation_status} onChange={(e) => setEditForm((p) => ({ ...p, implementation_status: e.target.value }))}>
                <option>Not Started</option><option>In Progress</option><option>Implemented</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mm-label">Expected Impact</label>
            <input className="mm-input" value={editForm.expected_impact} onChange={(e) => setEditForm((p) => ({ ...p, expected_impact: e.target.value }))} />
          </div>
          <div>
            <label className="mm-label">Reviewer Notes</label>
            <textarea rows={2} className="mm-input" value={editForm.notes} onChange={(e) => setEditForm((p) => ({ ...p, notes: e.target.value }))} />
          </div>
          <div>
            <label className="mm-label">Actual Observed Outcome</label>
            <textarea rows={2} className="mm-input" placeholder="Record measured result after manual ad change..." value={editForm.actual_outcome} onChange={(e) => setEditForm((p) => ({ ...p, actual_outcome: e.target.value }))} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditingRec(null)} className="px-4 py-2 rounded-lg border border-[var(--border-subtle)] cursor-pointer">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Save Changes</button>
          </div>
        </form>
      </Modal>

      {/* Report Comparison Modal */}
      <Modal open={Boolean(compareData)} onClose={() => setCompareData(null)} title="Imported Report Comparison" size="xl">
        {compareData && (
          <div className="overflow-x-auto text-xs">
            <table className="w-full">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                  <th className="text-left py-2 pr-3">Report</th>
                  <th className="text-left py-2 px-2">Platform</th>
                  <th className="text-left py-2 px-2">Period</th>
                  <th className="text-right py-2 px-2">Spend</th>
                  <th className="text-right py-2 px-2">Clicks</th>
                  <th className="text-right py-2 px-2">CTR%</th>
                  <th className="text-right py-2 px-2">CPC</th>
                  <th className="text-right py-2 px-2">Conv.</th>
                  <th className="text-right py-2 px-2">ROAS</th>
                  <th className="text-right py-2 px-2">ROI%</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {compareData.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 pr-3 font-medium">{r.filename}</td>
                    <td className="py-2 px-2">{r.platform}</td>
                    <td className="py-2 px-2">{r.period || '—'}</td>
                    <td className="text-right py-2 px-2">{fmt(r.totals?.spend)}</td>
                    <td className="text-right py-2 px-2">{fmt(r.totals?.clicks)}</td>
                    <td className="text-right py-2 px-2">{fmt(r.totals?.ctr)}</td>
                    <td className="text-right py-2 px-2">{fmt(r.totals?.cpc)}</td>
                    <td className="text-right py-2 px-2">{fmt(r.totals?.conversions)}</td>
                    <td className="text-right py-2 px-2">{fmt(r.totals?.roas)}</td>
                    <td className="text-right py-2 px-2">{fmt(r.totals?.roi)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Modal>
    </div>
  );
}
