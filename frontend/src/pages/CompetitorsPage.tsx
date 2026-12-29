import React, { useCallback, useEffect, useState } from 'react';
import { Pencil, Plus, Swords, Trash2 } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { Competitor } from '../types';
import { DataBadge } from '../components/ui/DataBadge';
import { Modal } from '../components/ui/Modal';
import { EmptyState, LoadingState } from '../components/ui/States';

const EMPTY_COMP = {
  name: '',
  industry: '',
  website: '',
  posting_frequency: '4 posts/week',
  engagement_rate: 3.0,
  estimated_share_of_voice: 15,
  content_strategy: '',
  strengths: '',
  weaknesses: '',
  opportunities: '',
  threats: '',
};

export function CompetitorsPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [list, setList] = useState<Competitor[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<any>(EMPTY_COMP);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const res = await apiRequest<Competitor[]>(`/api/intelligence/competitors?workspace_id=${activeWorkspace.id}`);
      setList(res);
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const openCreate = () => {
    setEditingId(null);
    setForm({ ...EMPTY_COMP, industry: activeWorkspace?.industry || '' });
    setModalOpen(true);
  };

  const openEdit = (c: Competitor) => {
    setEditingId(c.id);
    setForm({
      name: c.name,
      industry: c.industry,
      website: c.website,
      posting_frequency: c.posting_frequency,
      engagement_rate: c.engagement_rate,
      estimated_share_of_voice: c.estimated_share_of_voice,
      content_strategy: c.content_strategy,
      strengths: c.strengths.join(', '),
      weaknesses: c.weaknesses.join(', '),
      opportunities: c.opportunities.join(', '),
      threats: c.threats.join(', '),
    });
    setModalOpen(true);
  };

  const toList = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    const payload = {
      name: form.name,
      industry: form.industry,
      website: form.website,
      posting_frequency: form.posting_frequency,
      engagement_rate: Number(form.engagement_rate),
      estimated_share_of_voice: Number(form.estimated_share_of_voice),
      content_strategy: form.content_strategy,
      strengths: toList(form.strengths),
      weaknesses: toList(form.weaknesses),
      opportunities: toList(form.opportunities),
      threats: toList(form.threats),
    };
    if (editingId) {
      await apiRequest(`/api/intelligence/competitors/${editingId}?workspace_id=${activeWorkspace.id}`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      showToast('Competitor updated', 'success');
    } else {
      await apiRequest(`/api/intelligence/competitors?workspace_id=${activeWorkspace.id}`, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      showToast('Competitor added', 'success');
    }
    setModalOpen(false);
    load();
  };

  const handleDelete = async (c: Competitor) => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Remove Competitor',
      message: `Remove "${c.name}" from competitor tracking?`,
      confirmLabel: 'Remove',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/intelligence/competitors/${c.id}?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    showToast('Competitor removed', 'info');
    load();
  };

  if (loading) return <LoadingState message="Loading competitor intelligence..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
              <Swords className="w-6 h-6 text-[#8b5cf6]" /> Competitor Research
            </h1>
            {list.some((c) => c.is_demo) && <DataBadge type="demo" label="Includes Simulated Benchmarks" />}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Track competitor profiles, content cadence, engagement benchmarks, SWOT matrices, and AI positioning insights.
          </p>
        </div>
        <button onClick={openCreate} className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#14d9c5] text-[#0b111c] flex items-center gap-1.5 cursor-pointer">
          <Plus className="w-4 h-4" /> Add Competitor
        </button>
      </div>

      {list.length === 0 ? (
        <EmptyState
          icon={Swords}
          title="No competitors tracked yet"
          description="Add a competitor to generate side-by-side SWOT matrices and competitive insights."
          actionLabel="Add Competitor"
          onAction={openCreate}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="mm-card p-5">
              <h3 className="text-sm font-semibold mb-3">Engagement Rate Comparison (%)</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={list}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Bar dataKey="engagement_rate" name="Engagement %" fill="#14D9C5" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mm-card p-5">
              <h3 className="text-sm font-semibold mb-3">Estimated Share of Voice (%)</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={list}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                    <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    <Bar dataKey="estimated_share_of_voice" name="Share of Voice %" fill="#8B5CF6" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="space-y-4">
            {list.map((c) => (
              <div key={c.id} className="mm-card p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-bold">{c.name}</h3>
                      {c.is_demo && <DataBadge type="demo" label="Simulated Demo" />}
                    </div>
                    <div className="text-xs text-[var(--text-muted)] mt-0.5">
                      {c.industry} • Posting: {c.posting_frequency} • Eng: {c.engagement_rate}% • SoV: {c.estimated_share_of_voice}%
                    </div>
                  </div>
                  <div className="flex gap-1.5">
                    <button onClick={() => openEdit(c)} className="p-2 rounded-lg border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 cursor-pointer"><Pencil className="w-3.5 h-3.5" /></button>
                    <button onClick={() => handleDelete(c)} className="p-2 rounded-lg border border-rose-500/30 text-rose-400 hover:bg-rose-500/10 cursor-pointer"><Trash2 className="w-3.5 h-3.5" /></button>
                  </div>
                </div>

                <p className="text-xs text-[var(--text-secondary)]"><strong>Content Strategy:</strong> {c.content_strategy || '—'}</p>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                  <div className="mm-card-elevated p-3 border-l-2 border-emerald-400">
                    <div className="font-semibold text-emerald-400 mb-1">Strengths</div>
                    <ul className="list-disc pl-4 space-y-1 text-[var(--text-secondary)]">{c.strengths.map((x, i) => <li key={i}>{x}</li>)}</ul>
                  </div>
                  <div className="mm-card-elevated p-3 border-l-2 border-rose-400">
                    <div className="font-semibold text-rose-400 mb-1">Weaknesses</div>
                    <ul className="list-disc pl-4 space-y-1 text-[var(--text-secondary)]">{c.weaknesses.map((x, i) => <li key={i}>{x}</li>)}</ul>
                  </div>
                  <div className="mm-card-elevated p-3 border-l-2 border-[#14d9c5]">
                    <div className="font-semibold text-[#14d9c5] mb-1">Opportunities</div>
                    <ul className="list-disc pl-4 space-y-1 text-[var(--text-secondary)]">{c.opportunities.map((x, i) => <li key={i}>{x}</li>)}</ul>
                  </div>
                  <div className="mm-card-elevated p-3 border-l-2 border-amber-400">
                    <div className="font-semibold text-amber-400 mb-1">Threats</div>
                    <ul className="list-disc pl-4 space-y-1 text-[var(--text-secondary)]">{c.threats.map((x, i) => <li key={i}>{x}</li>)}</ul>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-[#8b5cf6]/10 border border-[#8b5cf6]/25 text-xs text-[#ddd6fe]">
                  <strong>AI Competitive Insight:</strong> {c.ai_insights}
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editingId ? 'Edit Competitor' : 'Add Competitor'} size="lg">
        <form onSubmit={handleSave} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="mm-label">Competitor Name</label><input required className="mm-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
            <div><label className="mm-label">Industry</label><input className="mm-input" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} /></div>
            <div><label className="mm-label">Website</label><input className="mm-input" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} /></div>
            <div><label className="mm-label">Posting Frequency</label><input className="mm-input" value={form.posting_frequency} onChange={(e) => setForm({ ...form, posting_frequency: e.target.value })} /></div>
            <div><label className="mm-label">Engagement Rate (%)</label><input type="number" step="0.1" className="mm-input" value={form.engagement_rate} onChange={(e) => setForm({ ...form, engagement_rate: e.target.value })} /></div>
            <div><label className="mm-label">Est. Share of Voice (%)</label><input type="number" step="0.1" className="mm-input" value={form.estimated_share_of_voice} onChange={(e) => setForm({ ...form, estimated_share_of_voice: e.target.value })} /></div>
          </div>
          <div><label className="mm-label">Content Strategy</label><textarea rows={2} className="mm-input" value={form.content_strategy} onChange={(e) => setForm({ ...form, content_strategy: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="mm-label">Strengths (comma-separated)</label><input className="mm-input" value={form.strengths} onChange={(e) => setForm({ ...form, strengths: e.target.value })} /></div>
            <div><label className="mm-label">Weaknesses (comma-separated)</label><input className="mm-input" value={form.weaknesses} onChange={(e) => setForm({ ...form, weaknesses: e.target.value })} /></div>
            <div><label className="mm-label">Opportunities (comma-separated)</label><input className="mm-input" value={form.opportunities} onChange={(e) => setForm({ ...form, opportunities: e.target.value })} /></div>
            <div><label className="mm-label">Threats (comma-separated)</label><input className="mm-input" value={form.threats} onChange={(e) => setForm({ ...form, threats: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-3 border-t border-[var(--border-subtle)]">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-[var(--border-subtle)] cursor-pointer">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Save Competitor</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
