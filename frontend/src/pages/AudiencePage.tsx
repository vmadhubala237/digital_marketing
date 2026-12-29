import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Trash2, Users } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { fmtCompact, PLATFORMS } from '../lib/format';
import { AudienceSegment } from '../types';
import { DataBadge } from '../components/ui/DataBadge';
import { Modal } from '../components/ui/Modal';
import { LoadingState } from '../components/ui/States';

const COLORS = ['#14D9C5', '#8B5CF6', '#38BDF8', '#10B981', '#F59E0B'];

export function AudiencePage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [data, setData] = useState<any>(null);
  const [selectedSeg, setSelectedSeg] = useState<AudienceSegment | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    name: '',
    description: '',
    size_estimate: 50000,
    age_range: '25-44',
    interests: '',
    behaviors: '',
    preferred_platforms: ['Instagram', 'Search Ads'],
    engagement_rate: 3.8,
    conversion_propensity: 6.2,
  });

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const res = await apiRequest(`/api/intelligence/audience?workspace_id=${activeWorkspace.id}`);
      setData(res);
      if (res.segments?.length && !selectedSeg) setSelectedSeg(res.segments[0]);
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    await apiRequest(`/api/intelligence/audience?workspace_id=${activeWorkspace.id}`, {
      method: 'POST',
      body: JSON.stringify({
        ...form,
        size_estimate: Number(form.size_estimate),
        engagement_rate: Number(form.engagement_rate),
        conversion_propensity: Number(form.conversion_propensity),
        interests: form.interests.split(',').map((s) => s.trim()).filter(Boolean),
        behaviors: form.behaviors.split(',').map((s) => s.trim()).filter(Boolean),
      }),
    });
    setModalOpen(false);
    showToast('Audience segment created', 'success');
    load();
  };

  const handleDelete = async (id: number) => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Delete Segment',
      message: 'Remove this audience segment?',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/intelligence/audience/${id}?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    setSelectedSeg(null);
    load();
  };

  if (loading && !data) return <LoadingState message="Loading audience intelligence..." />;

  const segments: AudienceSegment[] = data?.segments || [];
  const active = selectedSeg || segments[0] || null;
  const genderData = active
    ? Object.entries(active.gender_split || {}).map(([name, value]) => ({ name, value }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
              <Users className="w-6 h-6 text-[#14d9c5]" /> Audience Intelligence
            </h1>
            <DataBadge type="demo" label={data?.is_simulated ? 'Estimated / Simulated Data' : 'Workspace Segments'} />
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Demographics, behavioral insights, active hours, customer personas, and AI targeting recommendations.
          </p>
        </div>
        <button onClick={() => setModalOpen(true)} className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#14d9c5] text-[#0b111c] flex items-center gap-1.5 cursor-pointer">
          <Plus className="w-4 h-4" /> Add Segment
        </button>
      </div>

      {/* Overview Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="mm-card p-5">
          <h3 className="text-sm font-semibold mb-1">Age Distribution (Estimated)</h3>
          <p className="text-[11px] text-[var(--text-muted)] mb-3">Total addressable: {fmtCompact(data?.total_estimated_reach)}</p>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.age_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis dataKey="group" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="share" name="Share (%)" fill="#14D9C5" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mm-card p-5">
          <h3 className="text-sm font-semibold mb-1">Geographic Distribution</h3>
          <p className="text-[11px] text-[var(--text-muted)] mb-3">Top regions across segments</p>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.geo_distribution || []} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis type="number" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <YAxis type="category" dataKey="region" width={85} tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="share" name="Share (%)" fill="#8B5CF6" radius={[0, 5, 5, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mm-card p-5">
          <h3 className="text-sm font-semibold mb-1">Segment Comparison</h3>
          <p className="text-[11px] text-[var(--text-muted)] mb-3">Engagement vs. Conversion Propensity</p>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={segments}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                <XAxis dataKey="name" tick={{ fontSize: 9, fill: '#94a3b8' }} tickFormatter={(v) => v.split(' ')[0]} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="engagement_rate" name="Eng. Rate %" fill="#14D9C5" radius={[4, 4, 0, 0]} />
                <Bar dataKey="conversion_propensity" name="Propensity" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Segment selector & deep dive */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-4 space-y-2.5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">Audience Segments ({segments.length})</h3>
          {segments.map((s) => (
            <div
              key={s.id}
              onClick={() => setSelectedSeg(s)}
              className={`mm-card p-4 cursor-pointer transition-colors ${
                active?.id === s.id ? 'border-[#14d9c5]/60 bg-[#14d9c5]/[0.05]' : 'hover:border-[#14d9c5]/30'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-sm">{s.name}</div>
                  <div className="text-[11px] text-[var(--text-muted)] mt-0.5">
                    Est. {fmtCompact(s.size_estimate)} • Age {s.age_range} {s.is_demo ? '• Simulated' : ''}
                  </div>
                </div>
                <button onClick={(e) => { e.stopPropagation(); handleDelete(s.id); }} className="text-[var(--text-muted)] hover:text-rose-400 cursor-pointer">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="flex gap-3 mt-2.5 text-[11px]">
                <span className="text-[#14d9c5]">Eng: {s.engagement_rate}%</span>
                <span className="text-[#a78bfa]">Propensity: {s.conversion_propensity}/10</span>
              </div>
            </div>
          ))}
        </div>

        {active && (
          <div className="xl:col-span-8 space-y-4">
            <div className="mm-card p-5 grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="space-y-3">
                <div>
                  <h3 className="text-base font-bold">{active.name}</h3>
                  <p className="text-xs text-[var(--text-muted)] mt-1">{active.description}</p>
                </div>
                <div className="mm-card-elevated p-3.5 text-xs space-y-1">
                  <div className="text-[10px] uppercase tracking-wider text-[#8b5cf6] font-semibold">Audience Persona</div>
                  <div className="font-semibold">{active.persona_summary?.name}</div>
                  <p className="text-[var(--text-secondary)]"><strong>Goal:</strong> {active.persona_summary?.goal}</p>
                  <p className="text-[var(--text-muted)]"><strong>Objection:</strong> {active.persona_summary?.objection}</p>
                </div>
                <div>
                  <div className="text-xs font-semibold mb-1.5">Customer Interests</div>
                  <div className="flex flex-wrap gap-1.5">
                    {active.interests.map((i) => (
                      <span key={i} className="px-2 py-0.5 rounded bg-[#14d9c5]/10 text-[#14d9c5] text-[11px]">{i}</span>
                    ))}
                  </div>
                </div>
              </div>

              <div className="space-y-3">
                <div className="text-xs font-semibold">Gender Distribution (Where Available)</div>
                <div className="h-44">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={genderData} dataKey="value" nameKey="name" innerRadius={40} outerRadius={68} paddingAngle={3}>
                        {genderData.map((_, idx) => <Cell key={idx} fill={COLORS[idx % COLORS.length]} />)}
                      </Pie>
                      <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="flex justify-center gap-4 text-[11px]">
                  {genderData.map((g, idx) => (
                    <span key={g.name} className="flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: COLORS[idx % COLORS.length] }} />
                      {g.name}: {g.value}%
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="mm-card p-5">
                <h3 className="text-sm font-semibold mb-3">Active Time Analysis</h3>
                <div className="h-44">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={active.best_active_hours || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.14)" />
                      <XAxis dataKey="hour" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                      <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
                      <Tooltip contentStyle={{ backgroundColor: '#101827', borderColor: '#273449', borderRadius: 10, fontSize: 12 }} />
                      <Bar dataKey="score" name="Activity Score" fill="#14D9C5" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="mm-card p-5 space-y-3 text-xs">
                <h3 className="text-sm font-semibold">AI Targeting Recommendations</h3>
                <ul className="list-disc pl-4 space-y-1.5 text-[var(--text-secondary)]">
                  {(active.targeting_recommendations || []).map((rec, i) => <li key={i}>{rec}</li>)}
                </ul>
                <div className="pt-2 border-t border-[var(--border-subtle)]">
                  <div className="font-semibold mb-1">Key Behaviors</div>
                  <ul className="list-disc pl-4 space-y-1 text-[var(--text-muted)]">
                    {(active.behaviors || []).map((b, i) => <li key={i}>{b}</li>)}
                  </ul>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Audience Segment">
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div>
            <label className="mm-label">Segment Name</label>
            <input required className="mm-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div>
            <label className="mm-label">Description</label>
            <textarea rows={2} className="mm-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="mm-label">Est. Size</label><input type="number" className="mm-input" value={form.size_estimate} onChange={(e) => setForm({ ...form, size_estimate: Number(e.target.value) })} /></div>
            <div><label className="mm-label">Age Range</label><input className="mm-input" value={form.age_range} onChange={(e) => setForm({ ...form, age_range: e.target.value })} /></div>
            <div><label className="mm-label">Est. Eng Rate (%)</label><input type="number" step="0.1" className="mm-input" value={form.engagement_rate} onChange={(e) => setForm({ ...form, engagement_rate: Number(e.target.value) })} /></div>
            <div><label className="mm-label">Propensity (0–10)</label><input type="number" step="0.1" max={10} className="mm-input" value={form.conversion_propensity} onChange={(e) => setForm({ ...form, conversion_propensity: Number(e.target.value) })} /></div>
          </div>
          <div><label className="mm-label">Interests (comma-separated)</label><input className="mm-input" placeholder="AI Tools, Growth, Analytics" value={form.interests} onChange={(e) => setForm({ ...form, interests: e.target.value })} /></div>
          <div><label className="mm-label">Behaviors (comma-separated)</label><input className="mm-input" placeholder="Reads comparisons, Downloads guides" value={form.behaviors} onChange={(e) => setForm({ ...form, behaviors: e.target.value })} /></div>
          <div className="flex flex-wrap gap-1.5">
            {PLATFORMS.slice(0, 5).map((p) => (
              <button
                key={p} type="button"
                onClick={() => setForm({ ...form, preferred_platforms: form.preferred_platforms.includes(p) ? form.preferred_platforms.filter((x) => x !== p) : [...form.preferred_platforms, p] })}
                className={`px-2.5 py-1 rounded border text-[11px] cursor-pointer ${form.preferred_platforms.includes(p) ? 'border-[#14d9c5] text-[#14d9c5] bg-[#14d9c5]/10' : 'border-[var(--border-subtle)] text-[var(--text-muted)]'}`}
              >
                {p}
              </button>
            ))}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-[var(--border-subtle)] cursor-pointer">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Create Segment</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
