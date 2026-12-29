import React, { useCallback, useEffect, useState } from 'react';
import { Download, Eye, FileSpreadsheet, FileText, Plus, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest, downloadFile } from '../lib/api';
import { fmtDateTime } from '../lib/format';
import { Campaign, ReportItem } from '../types';
import { DataBadge } from '../components/ui/DataBadge';
import { Modal } from '../components/ui/Modal';
import { EmptyState, LoadingState } from '../components/ui/States';

const REPORT_TYPES = [
  'Campaign Performance Report',
  'Weekly Marketing Report',
  'Monthly Marketing Report',
  'AI Marketing Strategy Report',
  'Competitor Analysis Report',
  'Audience Analysis Report',
  'Content Performance Report',
  'Optimization Report',
];

export function ReportsPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [reports, setReports] = useState<ReportItem[]>([]);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const [title, setTitle] = useState('');
  const [reportType, setReportType] = useState(REPORT_TYPES[0]);
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [selectedCampIds, setSelectedCampIds] = useState<number[]>([]);
  const [preview, setPreview] = useState<ReportItem | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const [reps, camps] = await Promise.all([
        apiRequest<ReportItem[]>(`/api/reports?workspace_id=${activeWorkspace.id}`),
        apiRequest<Campaign[]>(`/api/campaigns?workspace_id=${activeWorkspace.id}`),
      ]);
      setReports(reps);
      setCampaigns(camps);
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    setGenerating(true);
    try {
      const res = await apiRequest<ReportItem>(
        `/api/reports/generate?workspace_id=${activeWorkspace.id}`,
        {
          method: 'POST',
          body: JSON.stringify({
            title: title.trim() || `${reportType} – ${new Date().toISOString().slice(0, 10)}`,
            report_type: reportType,
            date_from: dateFrom,
            date_to: dateTo,
            campaign_ids: selectedCampIds,
          }),
        }
      );
      setReports((prev) => [res, ...prev]);
      setTitle('');
      showToast('Report generated successfully', 'success');
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleDelete = async (r: ReportItem) => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Delete Report',
      message: `Delete "${r.title}" permanently?`,
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/reports/${r.id}?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    setReports((prev) => prev.filter((x) => x.id !== r.id));
    showToast('Report deleted', 'info');
  };

  const dlPdf = async (r: ReportItem) => {
    if (!activeWorkspace) return;
    await downloadFile(
      `/api/reports/${r.id}/download/pdf?workspace_id=${activeWorkspace.id}`,
      `${r.title.replace(/\s+/g, '_')}.pdf`
    );
    showToast('PDF downloaded', 'success');
  };

  const dlCsv = async (r: ReportItem) => {
    if (!activeWorkspace) return;
    await downloadFile(
      `/api/reports/${r.id}/download/csv?workspace_id=${activeWorkspace.id}`,
      `${r.title.replace(/\s+/g, '_')}.csv`
    );
    showToast('CSV exported', 'success');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <FileText className="w-6 h-6 text-[#14d9c5]" /> Reports
        </h1>
        <p className="text-xs text-[var(--text-muted)] mt-1">
          Generate executive-ready PDF & CSV reports from stored campaign, strategy, audience, competitor, and optimization data.
        </p>
      </div>

      {/* Generator */}
      <form onSubmit={handleGenerate} className="mm-card p-5 space-y-4">
        <h2 className="text-sm font-semibold">Generate New Report</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="mm-label">Report Category</label>
            <select className="mm-input" value={reportType} onChange={(e) => setReportType(e.target.value)}>
              {REPORT_TYPES.map((t) => <option key={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="mm-label">Custom Title (optional)</label>
            <input className="mm-input" placeholder="Q4 Executive Review" value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div>
            <label className="mm-label">From Date</label>
            <input type="date" className="mm-input" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div>
            <label className="mm-label">To Date</label>
            <input type="date" className="mm-input" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>
        </div>
        {campaigns.length > 0 && (
          <div>
            <div className="text-[11px] font-medium text-[var(--text-muted)] mb-1.5">Filter Specific Campaigns (optional)</div>
            <div className="flex flex-wrap gap-1.5">
              {campaigns.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() =>
                    setSelectedCampIds((prev) =>
                      prev.includes(c.id) ? prev.filter((x) => x !== c.id) : [...prev, c.id]
                    )
                  }
                  className={`px-2.5 py-1 rounded-lg text-[11px] border cursor-pointer ${
                    selectedCampIds.includes(c.id)
                      ? 'bg-[#14d9c5]/15 border-[#14d9c5]/40 text-[#14d9c5]'
                      : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
                  }`}
                >
                  {c.name}
                </button>
              ))}
            </div>
          </div>
        )}
        <button
          type="submit"
          disabled={generating}
          className="px-5 py-2.5 rounded-xl bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] text-xs font-semibold flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
        >
          <Plus className="w-4 h-4" /> {generating ? 'Generating...' : 'Generate Report'}
        </button>
      </form>

      {/* Report History */}
      {loading ? (
        <LoadingState message="Loading report history..." />
      ) : reports.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No reports generated yet"
          description="Select a category above and click Generate Report to build your first downloadable PDF/CSV snapshot."
        />
      ) : (
        <div className="space-y-3">
          {reports.map((r) => (
            <div key={r.id} className="mm-card p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-sm">{r.title}</span>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-[#8b5cf6]/15 text-[#c4b5fd]">{r.report_type}</span>
                  {r.is_demo && <DataBadge type="demo" label="Includes Demo Data" />}
                </div>
                <p className="text-xs text-[var(--text-muted)] mt-1">{r.summary}</p>
                <div className="text-[10px] text-[var(--text-muted)] mt-1">Generated {fmtDateTime(r.created_at)}</div>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <button onClick={() => setPreview(r)} className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                  <Eye className="w-3.5 h-3.5" /> Preview
                </button>
                <button onClick={() => dlPdf(r)} className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#14d9c5] text-[#0b111c] flex items-center gap-1 cursor-pointer">
                  <Download className="w-3.5 h-3.5" /> PDF
                </button>
                <button onClick={() => dlCsv(r)} className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                  <FileSpreadsheet className="w-3.5 h-3.5" /> CSV
                </button>
                <button onClick={() => handleDelete(r)} className="p-2 rounded-lg text-[var(--text-muted)] hover:text-rose-400 cursor-pointer">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={!!preview} onClose={() => setPreview(null)} title={preview?.title || 'Report Preview'} subtitle={preview?.report_type} size="xl">
        {preview && (
          <div className="space-y-4 text-xs">
            <p className="text-[var(--text-secondary)] leading-relaxed">{preview.summary}</p>
            {preview.data_snapshot?.kpis && (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                {Object.entries(preview.data_snapshot.kpis).slice(0, 12).map(([k, v]: any) => (
                  <div key={k} className="mm-card-elevated p-2.5">
                    <div className="text-[10px] uppercase text-[var(--text-muted)]">{k.replace(/_/g, ' ')}</div>
                    <div className="font-bold text-sm mt-0.5">{String(v)}</div>
                  </div>
                ))}
              </div>
            )}
            {preview.data_snapshot?.items && (
              <div className="space-y-2">
                {preview.data_snapshot.items.map((it: any, idx: number) => (
                  <div key={idx} className="mm-card-elevated p-3">
                    <div className="font-semibold">{it.title || it.name}</div>
                    <p className="text-[var(--text-muted)] mt-0.5">{it.summary || it.description || it.suggested_improvement || it.content_strategy || it.ai_insights}</p>
                  </div>
                ))}
              </div>
            )}
            <div className="flex justify-end gap-2 pt-3 border-t border-[var(--border-subtle)]">
              <button onClick={() => dlPdf(preview)} className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Download PDF</button>
              <button onClick={() => dlCsv(preview)} className="px-4 py-2 rounded-lg border border-[var(--border-subtle)] cursor-pointer">Export CSV</button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
