import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  GitCompare,
  Pause,
  Pencil,
  Play,
  Plus,
  Search,
  Trash2,
  Eye,
  Megaphone,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { fmtCompact, fmtCurrency, fmtPct, PLATFORMS } from '../lib/format';
import { Campaign } from '../types';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { DataBadge } from '../components/ui/DataBadge';
import { EmptyState, LoadingState } from '../components/ui/States';

const STATUS_TABS = ['All', 'Active', 'Draft', 'Paused', 'Completed'];

const EMPTY_FORM = {
  name: '',
  description: '',
  objective: 'Conversions',
  campaign_type: 'Paid Social',
  platform: 'Instagram',
  target_audience: '',
  target_location: 'United States',
  budget: 5000,
  daily_budget: 180,
  start_date: new Date().toISOString().slice(0, 10),
  end_date: new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10),
  status: 'Active',
  ad_headline: '',
  ad_content: '',
  call_to_action: 'Learn More',
  seed_simulated_metrics: true,
};

export function CampaignsPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusTab, setStatusTab] = useState('All');
  const [platformFilter, setPlatformFilter] = useState('All');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('created_desc');

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<any>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const params = new URLSearchParams({
        workspace_id: String(activeWorkspace.id),
        sort_by: sortBy,
      });
      if (statusTab !== 'All') params.set('status', statusTab);
      if (platformFilter !== 'All') params.set('platform', platformFilter);
      if (search.trim()) params.set('q', search.trim());
      const list = await apiRequest<Campaign[]>(`/api/campaigns?${params.toString()}`);
      setCampaigns(list);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, statusTab, platformFilter, search, sortBy, showToast]);

  useEffect(() => {
    load();
  }, [load]);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (c: Campaign) => {
    setEditingId(c.id);
    setForm({
      name: c.name,
      description: c.description,
      objective: c.objective,
      campaign_type: c.campaign_type,
      platform: c.platform,
      target_audience: c.target_audience,
      target_location: c.target_location,
      budget: c.budget,
      daily_budget: c.daily_budget,
      start_date: c.start_date,
      end_date: c.end_date,
      status: c.status,
      ad_headline: c.ad_headline,
      ad_content: c.ad_content,
      call_to_action: c.call_to_action,
      seed_simulated_metrics: false,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    setSaving(true);
    try {
      if (editingId) {
        await apiRequest(`/api/campaigns/${editingId}?workspace_id=${activeWorkspace.id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...form,
            budget: Number(form.budget),
            daily_budget: Number(form.daily_budget),
          }),
        });
        showToast('Campaign updated successfully', 'success');
      } else {
        await apiRequest(`/api/campaigns?workspace_id=${activeWorkspace.id}`, {
          method: 'POST',
          body: JSON.stringify({
            ...form,
            budget: Number(form.budget),
            daily_budget: Number(form.daily_budget),
          }),
        });
        showToast('Campaign created successfully', 'success');
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async (c: Campaign) => {
    if (!activeWorkspace) return;
    try {
      await apiRequest(`/api/campaigns/${c.id}/toggle-status?workspace_id=${activeWorkspace.id}`, {
        method: 'POST',
      });
      showToast(`Campaign ${c.status === 'Active' ? 'paused' : 'resumed'}`, 'info');
      load();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const handleDelete = async (c: Campaign) => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Delete Campaign',
      message: `Permanently delete "${c.name}" and its recorded metrics?`,
      confirmLabel: 'Delete Campaign',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/campaigns/${c.id}?workspace_id=${activeWorkspace.id}`, {
      method: 'DELETE',
    });
    setCompareIds((prev) => prev.filter((id) => id !== c.id));
    showToast('Campaign deleted', 'info');
    load();
  };

  const toggleCompare = (id: number) => {
    setCompareIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id].slice(-4)));
  };

  const compared = campaigns.filter((c) => compareIds.includes(c.id));
  const cur = activeWorkspace?.currency || 'USD';

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight">Campaign Manager</h1>
            <DataBadge type="workspace" label="Standalone Mode (No External Ads Connected)" />
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Original ad-operations console inspired by modern advertising suites — manage budgets, creatives, status, and KPIs locally.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {compareIds.length >= 2 && (
            <button
              onClick={() => setCompareOpen(true)}
              className="px-3.5 py-2 rounded-xl text-xs font-semibold border border-[#8b5cf6]/40 bg-[#8b5cf6]/15 text-[#c4b5fd] flex items-center gap-1.5 cursor-pointer"
            >
              <GitCompare className="w-3.5 h-3.5" /> Compare ({compareIds.length})
            </button>
          )}
          <button
            onClick={openCreate}
            className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] flex items-center gap-1.5 cursor-pointer"
          >
            <Plus className="w-4 h-4" /> Create Campaign
          </button>
        </div>
      </div>

      {/* Category tabs + search/filter */}
      <div className="mm-card p-3 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1">
          {STATUS_TABS.map((t) => (
            <button
              key={t}
              onClick={() => setStatusTab(t)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors ${
                statusTab === t
                  ? 'bg-[#14d9c5]/15 text-[#14d9c5] border border-[#14d9c5]/30'
                  : 'text-[var(--text-muted)] hover:bg-[var(--bg-surface-elevated)] border border-transparent'
              }`}
            >
              {t === 'All' ? 'All Campaigns' : `${t}`}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[var(--text-muted)] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search campaigns..."
              className="mm-input pl-8 py-1.5 text-xs w-48"
            />
          </div>
          <select value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)} className="mm-input py-1.5 text-xs w-auto">
            <option value="All">All Platforms</option>
            {PLATFORMS.map((p) => <option key={p}>{p}</option>)}
          </select>
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="mm-input py-1.5 text-xs w-auto">
            <option value="created_desc">Newest First</option>
            <option value="roas_desc">Highest ROAS</option>
            <option value="spend_desc">Highest Spend</option>
            <option value="budget_desc">Largest Budget</option>
            <option value="conversions_desc">Most Conversions</option>
            <option value="ctr_desc">Highest CTR</option>
            <option value="name_asc">Name A–Z</option>
          </select>
        </div>
      </div>

      {/* Table */}
      {loading ? (
        <LoadingState message="Loading campaigns..." />
      ) : campaigns.length === 0 ? (
        <EmptyState
          icon={Megaphone}
          title="No matching campaigns"
          description="Try adjusting your filters or create a new marketing campaign."
          actionLabel="Create Campaign"
          onAction={openCreate}
        />
      ) : (
        <div className="mm-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-[var(--bg-surface-elevated)] text-[var(--text-muted)] border-b border-[var(--border-subtle)]">
                <tr className="text-left">
                  <th className="py-3 px-3 w-8">Cmp</th>
                  <th className="py-3 px-3 font-medium">Campaign</th>
                  <th className="py-3 px-3 font-medium">Status</th>
                  <th className="py-3 px-3 font-medium">Platform</th>
                  <th className="py-3 px-3 font-medium">Budget Util.</th>
                  <th className="py-3 px-3 font-medium text-right">Impr.</th>
                  <th className="py-3 px-3 font-medium text-right">CTR</th>
                  <th className="py-3 px-3 font-medium text-right">Conv.</th>
                  <th className="py-3 px-3 font-medium text-right">Spend</th>
                  <th className="py-3 px-3 font-medium text-right">ROAS</th>
                  <th className="py-3 px-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {campaigns.map((c) => (
                  <tr key={c.id} className="hover:bg-[var(--bg-surface-elevated)]/60">
                    <td className="py-3 px-3">
                      <input
                        type="checkbox"
                        checked={compareIds.includes(c.id)}
                        onChange={() => toggleCompare(c.id)}
                        className="accent-[#8b5cf6] cursor-pointer"
                        title="Select to compare"
                      />
                    </td>
                    <td className="py-3 px-3 min-w-[200px]">
                      <Link to={`/campaigns/${c.id}`} className="font-semibold hover:text-[#14d9c5] block">
                        {c.name}
                      </Link>
                      <div className="text-[10px] text-[var(--text-muted)] flex items-center gap-1.5 mt-0.5">
                        <span>{c.objective}</span>
                        <span>•</span>
                        <span>{c.campaign_type}</span>
                        {c.is_demo && <span className="text-amber-400">• Demo</span>}
                      </div>
                    </td>
                    <td className="py-3 px-3"><StatusBadge label={c.status} /></td>
                    <td className="py-3 px-3 text-[var(--text-secondary)]">{c.platform}</td>
                    <td className="py-3 px-3 min-w-[130px]">
                      <div className="text-[10px] text-[var(--text-muted)] mb-1">
                        {fmtCurrency(c.metrics.spend, cur)} / {fmtCurrency(c.budget, cur)}
                      </div>
                      <div className="h-1.5 rounded-full bg-slate-700/40 overflow-hidden">
                        <div className="h-full bg-[#14d9c5]" style={{ width: `${Math.min(100, c.budget_utilization)}%` }} />
                      </div>
                    </td>
                    <td className="py-3 px-3 text-right">{fmtCompact(c.metrics.impressions)}</td>
                    <td className="py-3 px-3 text-right">{fmtPct(c.metrics.ctr)}</td>
                    <td className="py-3 px-3 text-right font-medium">{c.metrics.conversions}</td>
                    <td className="py-3 px-3 text-right">{fmtCurrency(c.metrics.spend, cur)}</td>
                    <td className="py-3 px-3 text-right font-bold text-[#14d9c5]">{c.metrics.roas}x</td>
                    <td className="py-3 px-3">
                      <div className="flex items-center justify-end gap-1">
                        <Link to={`/campaigns/${c.id}`} title="View details" className="p-1.5 rounded hover:bg-[var(--bg-surface-elevated)] text-[var(--text-muted)] hover:text-[#14d9c5]">
                          <Eye className="w-3.5 h-3.5" />
                        </Link>
                        {c.status !== 'Completed' && (
                          <button onClick={() => handleToggle(c)} title={c.status === 'Active' ? 'Pause' : 'Resume'} className="p-1.5 rounded hover:bg-[var(--bg-surface-elevated)] text-[var(--text-muted)] hover:text-amber-400 cursor-pointer">
                            {c.status === 'Active' ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                          </button>
                        )}
                        <button onClick={() => openEdit(c)} title="Edit" className="p-1.5 rounded hover:bg-[var(--bg-surface-elevated)] text-[var(--text-muted)] hover:text-white cursor-pointer">
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button onClick={() => handleDelete(c)} title="Delete" className="p-1.5 rounded hover:bg-rose-500/10 text-[var(--text-muted)] hover:text-rose-400 cursor-pointer">
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingId ? 'Edit Campaign' : 'Create New Campaign'}
        subtitle="Saved locally inside your workspace database — no external advertising accounts are charged."
        size="xl"
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div className="sm:col-span-2">
              <label className="mm-label">Campaign Name</label>
              <input required className="mm-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Q1 Product Launch Search Campaign" />
            </div>
            <div className="sm:col-span-2">
              <label className="mm-label">Description</label>
              <textarea rows={2} className="mm-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Objective</label>
              <select className="mm-input" value={form.objective} onChange={(e) => setForm({ ...form, objective: e.target.value })}>
                <option>Awareness</option>
                <option>Traffic</option>
                <option>Engagement</option>
                <option>Leads</option>
                <option>Conversions</option>
                <option>Sales</option>
              </select>
            </div>
            <div>
              <label className="mm-label">Campaign Type</label>
              <select className="mm-input" value={form.campaign_type} onChange={(e) => setForm({ ...form, campaign_type: e.target.value })}>
                <option>Search</option>
                <option>Display</option>
                <option>Paid Social</option>
                <option>Video</option>
                <option>Email</option>
                <option>Content</option>
              </select>
            </div>
            <div>
              <label className="mm-label">Platform</label>
              <select className="mm-input" value={form.platform} onChange={(e) => setForm({ ...form, platform: e.target.value })}>
                {PLATFORMS.map((p) => <option key={p}>{p}</option>)}
              </select>
            </div>
            <div>
              <label className="mm-label">Status</label>
              <select className="mm-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option>Active</option>
                <option>Draft</option>
                <option>Paused</option>
                <option>Completed</option>
              </select>
            </div>
            <div>
              <label className="mm-label">Total Budget ({cur})</label>
              <input type="number" min={0} className="mm-input" value={form.budget} onChange={(e) => setForm({ ...form, budget: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Daily Budget ({cur})</label>
              <input type="number" min={0} className="mm-input" value={form.daily_budget} onChange={(e) => setForm({ ...form, daily_budget: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Start Date</label>
              <input type="date" required className="mm-input" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">End Date</label>
              <input type="date" required className="mm-input" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Target Audience</label>
              <input className="mm-input" value={form.target_audience} onChange={(e) => setForm({ ...form, target_audience: e.target.value })} placeholder="B2B founders, growth leads" />
            </div>
            <div>
              <label className="mm-label">Target Location</label>
              <input className="mm-input" value={form.target_location} onChange={(e) => setForm({ ...form, target_location: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Ad Headline</label>
              <input className="mm-input" value={form.ad_headline} onChange={(e) => setForm({ ...form, ad_headline: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Call To Action</label>
              <input className="mm-input" value={form.call_to_action} onChange={(e) => setForm({ ...form, call_to_action: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <label className="mm-label">Advertisement Copy</label>
              <textarea rows={2} className="mm-input" value={form.ad_content} onChange={(e) => setForm({ ...form, ad_content: e.target.value })} />
            </div>
          </div>

          {!editingId && (
            <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer">
              <input
                type="checkbox"
                checked={form.seed_simulated_metrics}
                onChange={(e) => setForm({ ...form, seed_simulated_metrics: e.target.checked })}
                className="accent-[#14d9c5]"
              />
              Generate 21-day simulated demo metrics (clearly labeled as Demo) so charts update right away
            </label>
          )}

          <div className="flex justify-end gap-2 pt-3 border-t border-[var(--border-subtle)]">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg text-xs border border-[var(--border-subtle)] cursor-pointer">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] cursor-pointer">
              {saving ? 'Saving...' : editingId ? 'Update Campaign' : 'Create Campaign'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Compare Modal */}
      <Modal open={compareOpen} onClose={() => setCompareOpen(false)} title="Campaign Comparison" size="xl">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                <th className="py-2 pr-3">Metric</th>
                {compared.map((c) => <th key={c.id} className="py-2 px-3 font-semibold text-[var(--text-primary)]">{c.name}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {[
                ['Platform', (c: Campaign) => c.platform],
                ['Status', (c: Campaign) => c.status],
                ['Budget', (c: Campaign) => fmtCurrency(c.budget, cur)],
                ['Spend', (c: Campaign) => fmtCurrency(c.metrics.spend, cur)],
                ['Impressions', (c: Campaign) => fmtCompact(c.metrics.impressions)],
                ['Clicks', (c: Campaign) => fmtCompact(c.metrics.clicks)],
                ['CTR', (c: Campaign) => fmtPct(c.metrics.ctr)],
                ['CPC', (c: Campaign) => fmtCurrency(c.metrics.cpc, cur)],
                ['Conversions', (c: Campaign) => String(c.metrics.conversions)],
                ['CPA', (c: Campaign) => fmtCurrency(c.metrics.cpa, cur)],
                ['ROAS', (c: Campaign) => `${c.metrics.roas}x`],
                ['ROI', (c: Campaign) => fmtPct(c.metrics.roi)],
              ].map(([label, fn]: any) => (
                <tr key={label}>
                  <td className="py-2.5 pr-3 font-medium text-[var(--text-muted)]">{label}</td>
                  {compared.map((c) => <td key={c.id} className="py-2.5 px-3 font-medium">{fn(c)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Modal>
    </div>
  );
}
