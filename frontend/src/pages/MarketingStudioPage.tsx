import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Download,
  Edit3,
  Loader2,
  RefreshCw,
  Rocket,
  Save,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { PLATFORMS } from '../lib/format';
import { MarketingStrategy } from '../types';
import { DataBadge } from '../components/ui/DataBadge';
import { EmptyState, LoadingState } from '../components/ui/States';

export function MarketingStudioPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();
  const navigate = useNavigate();

  const [strategies, setStrategies] = useState<MarketingStrategy[]>([]);
  const [selected, setSelected] = useState<MarketingStrategy | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editSummary, setEditSummary] = useState('');
  const [editStrategy, setEditStrategy] = useState('');

  // Form inputs
  const [businessName, setBusinessName] = useState('');
  const [industry, setIndustry] = useState('SaaS & Technology');
  const [productName, setProductName] = useState('');
  const [productDescription, setProductDescription] = useState('');
  const [targetAudience, setTargetAudience] = useState('');
  const [targetLocation, setTargetLocation] = useState('United States & Global');
  const [objective, setObjective] = useState('Lead Generation & Conversions');
  const [budget, setBudget] = useState('10000');
  const [duration, setDuration] = useState('30 Days');
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>(['Search Ads', 'Instagram', 'LinkedIn']);
  const [tone, setTone] = useState('Confident & Analytical');
  const [language, setLanguage] = useState('English');
  const [competitorInfo, setCompetitorInfo] = useState('');

  useEffect(() => {
    if (activeWorkspace) {
      setBusinessName(activeWorkspace.business_name);
      setIndustry(activeWorkspace.industry || 'SaaS & Technology');
    }
  }, [activeWorkspace]);

  const loadStrategies = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const list = await apiRequest<MarketingStrategy[]>(
        `/api/studio/strategies?workspace_id=${activeWorkspace.id}`
      );
      setStrategies(list);
      if (list.length > 0 && !selected) setSelected(list[0]);
    } catch (err: any) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    loadStrategies();
  }, [loadStrategies]);

  const togglePlatform = (p: string) => {
    setSelectedPlatforms((prev) =>
      prev.includes(p) ? (prev.length > 1 ? prev.filter((x) => x !== p) : prev) : [...prev, p]
    );
  };

  const handleGenerate = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!activeWorkspace) return;
    if (!productName.trim() || !productDescription.trim() || !targetAudience.trim()) {
      showToast('Please fill in Product Name, Description, and Target Audience.', 'error');
      return;
    }
    setGenerating(true);
    try {
      const res = await apiRequest<MarketingStrategy>(
        `/api/studio/generate?workspace_id=${activeWorkspace.id}`,
        {
          method: 'POST',
          body: JSON.stringify({
            business_name: businessName.trim(),
            industry,
            product_name: productName.trim(),
            product_description: productDescription.trim(),
            target_audience: targetAudience.trim(),
            target_location: targetLocation.trim(),
            marketing_objective: objective,
            campaign_budget: Number(budget) || 5000,
            campaign_duration: duration,
            preferred_platforms: selectedPlatforms,
            brand_tone: tone,
            content_language: language,
            competitor_info: competitorInfo.trim(),
          }),
        }
      );
      setStrategies((prev) => [res, ...prev]);
      setSelected(res);
      setEditing(false);
      showToast('Marketing strategy generated and saved!', 'success');
    } catch (err: any) {
      showToast(err.message || 'Strategy generation failed', 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveEdit = async () => {
    if (!selected || !activeWorkspace) return;
    const updatedOut = {
      ...selected.output,
      market_research_summary: editSummary,
      marketing_strategy: editStrategy,
    };
    const res = await apiRequest<MarketingStrategy>(
      `/api/studio/strategies/${selected.id}?workspace_id=${activeWorkspace.id}`,
      {
        method: 'PUT',
        body: JSON.stringify({ output: updatedOut }),
      }
    );
    setSelected(res);
    setStrategies((prev) => prev.map((s) => (s.id === res.id ? res : s)));
    setEditing(false);
    showToast('Strategy changes saved', 'success');
  };

  const handleDelete = async (id: number) => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Delete Strategy',
      message: 'Remove this saved strategy permanently?',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/studio/strategies/${id}?workspace_id=${activeWorkspace.id}`, {
      method: 'DELETE',
    });
    const next = strategies.filter((s) => s.id !== id);
    setStrategies(next);
    if (selected?.id === id) setSelected(next[0] || null);
    showToast('Strategy deleted', 'info');
  };

  const handleConvert = async () => {
    if (!selected || !activeWorkspace) return;
    const res = await apiRequest<{ campaign_id: number; name: string }>(
      `/api/studio/strategies/${selected.id}/convert-to-campaign?workspace_id=${activeWorkspace.id}`,
      { method: 'POST' }
    );
    showToast(`Created draft campaign "${res.name}"`, 'success');
    navigate(`/campaigns/${res.campaign_id}`);
  };

  const handleExport = () => {
    if (!selected) return;
    const blob = new Blob([JSON.stringify(selected, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${selected.title.replace(/\s+/g, '_')}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Strategy exported as JSON', 'success');
  };

  const out = selected?.output || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2.5">
          <Sparkles className="w-6 h-6 text-[#14d9c5]" /> AI Marketing Studio
        </h1>
        <p className="text-xs text-[var(--text-muted)] mt-1">
          Generate a tailored 14-section marketing strategy driven by your exact product, audience, budget, and channel inputs.
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Left: Input Form & Saved List */}
        <div className="xl:col-span-4 space-y-4">
          <form onSubmit={handleGenerate} className="mm-card p-5 space-y-3.5">
            <h2 className="text-sm font-semibold">Strategy Brief</h2>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mm-label">Business Name</label>
                <input required className="mm-input" value={businessName} onChange={(e) => setBusinessName(e.target.value)} />
              </div>
              <div>
                <label className="mm-label">Industry</label>
                <input required className="mm-input" value={industry} onChange={(e) => setIndustry(e.target.value)} />
              </div>
            </div>
            <div>
              <label className="mm-label">Product or Service Name</label>
              <input required className="mm-input" placeholder="e.g., Workflow Automation Pro" value={productName} onChange={(e) => setProductName(e.target.value)} />
            </div>
            <div>
              <label className="mm-label">Product Description</label>
              <textarea required rows={3} className="mm-input" placeholder="What problem does it solve and what makes it unique?" value={productDescription} onChange={(e) => setProductDescription(e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mm-label">Target Audience</label>
                <input required className="mm-input" placeholder="B2B ops managers" value={targetAudience} onChange={(e) => setTargetAudience(e.target.value)} />
              </div>
              <div>
                <label className="mm-label">Target Location</label>
                <input className="mm-input" value={targetLocation} onChange={(e) => setTargetLocation(e.target.value)} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mm-label">Objective</label>
                <select className="mm-input" value={objective} onChange={(e) => setObjective(e.target.value)}>
                  <option>Lead Generation & Conversions</option>
                  <option>Brand Awareness</option>
                  <option>Website Traffic</option>
                  <option>Engagement & Community</option>
                  <option>Direct Sales</option>
                </select>
              </div>
              <div>
                <label className="mm-label">Budget ({activeWorkspace?.currency || 'USD'})</label>
                <input type="number" min={100} className="mm-input" value={budget} onChange={(e) => setBudget(e.target.value)} />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mm-label">Duration</label>
                <select className="mm-input text-xs" value={duration} onChange={(e) => setDuration(e.target.value)}>
                  <option>14 Days</option>
                  <option>30 Days</option>
                  <option>60 Days</option>
                  <option>90 Days</option>
                </select>
              </div>
              <div>
                <label className="mm-label">Brand Tone</label>
                <input className="mm-input text-xs" value={tone} onChange={(e) => setTone(e.target.value)} />
              </div>
              <div>
                <label className="mm-label">Language</label>
                <input className="mm-input text-xs" value={language} onChange={(e) => setLanguage(e.target.value)} />
              </div>
            </div>
            <div>
              <label className="mm-label">Preferred Platforms</label>
              <div className="flex flex-wrap gap-1.5">
                {PLATFORMS.map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => togglePlatform(p)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border cursor-pointer transition-colors ${
                      selectedPlatforms.includes(p)
                        ? 'bg-[#14d9c5]/15 border-[#14d9c5]/40 text-[#14d9c5]'
                        : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
                    }`}
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="mm-label">Competitor Info (Optional)</label>
              <input className="mm-input" placeholder="e.g., HubSpot, PulseMetric" value={competitorInfo} onChange={(e) => setCompetitorInfo(e.target.value)} />
            </div>

            <button
              type="submit"
              disabled={generating}
              className="w-full py-2.5 rounded-xl bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] text-sm font-semibold flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              {generating ? 'Generating Strategy...' : 'Generate Strategy'}
            </button>
          </form>

          {/* Saved Strategies */}
          <div className="mm-card p-4 space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Saved Strategies ({strategies.length})
            </h3>
            {loading ? (
              <LoadingState message="Loading saved strategies..." />
            ) : strategies.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">No saved strategies yet.</p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {strategies.map((s) => (
                  <div
                    key={s.id}
                    onClick={() => {
                      setSelected(s);
                      setEditing(false);
                    }}
                    className={`p-3 rounded-xl border cursor-pointer transition-colors flex items-start justify-between gap-2 ${
                      selected?.id === s.id
                        ? 'border-[#14d9c5]/50 bg-[#14d9c5]/[0.06]'
                        : 'border-[var(--border-subtle)] hover:bg-[var(--bg-surface-elevated)]'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-semibold truncate">{s.title}</div>
                      <div className="text-[10px] text-[var(--text-muted)] mt-0.5">
                        {s.is_demo ? 'Simulated Demo' : 'Generated'} • {s.generation_mode.startsWith('live_llm') ? 'Live LLM' : 'Local Engine'}
                      </div>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(s.id);
                      }}
                      className="text-[var(--text-muted)] hover:text-rose-400 cursor-pointer shrink-0"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right: 14-Section Output */}
        <div className="xl:col-span-8">
          {!selected ? (
            <EmptyState
              icon={Sparkles}
              title="Ready to craft your strategy"
              description="Complete the Strategy Brief on the left and click Generate Strategy to create a tailored 14-section marketing plan."
            />
          ) : (
            <div className="space-y-4">
              {/* Action bar */}
              <div className="mm-card p-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold">{selected.title}</h2>
                  <div className="flex items-center gap-2 mt-1">
                    {selected.is_demo && <DataBadge type="demo" />}
                    <DataBadge
                      type={selected.generation_mode.startsWith('live_llm') ? 'live_llm' : 'local_engine'}
                    />
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button onClick={() => handleGenerate()} className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1.5 cursor-pointer">
                    <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                  </button>
                  <button
                    onClick={() => {
                      setEditSummary(out.market_research_summary || '');
                      setEditStrategy(out.marketing_strategy || '');
                      setEditing((v) => !v);
                    }}
                    className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1.5 cursor-pointer"
                  >
                    <Edit3 className="w-3.5 h-3.5" /> {editing ? 'Cancel Edit' : 'Edit'}
                  </button>
                  <button onClick={handleExport} className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1.5 cursor-pointer">
                    <Download className="w-3.5 h-3.5" /> Export
                  </button>
                  <button onClick={handleConvert} className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#8b5cf6] hover:bg-[#7c3aed] text-white flex items-center gap-1.5 cursor-pointer">
                    <Rocket className="w-3.5 h-3.5" /> Convert to Campaign
                  </button>
                </div>
              </div>

              {editing && (
                <div className="mm-card p-5 space-y-3 border-[#14d9c5]/40">
                  <div>
                    <label className="mm-label">Market Research Summary</label>
                    <textarea rows={3} className="mm-input" value={editSummary} onChange={(e) => setEditSummary(e.target.value)} />
                  </div>
                  <div>
                    <label className="mm-label">Core Marketing Strategy</label>
                    <textarea rows={4} className="mm-input" value={editStrategy} onChange={(e) => setEditStrategy(e.target.value)} />
                  </div>
                  <button onClick={handleSaveEdit} className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#14d9c5] text-[#0b111c] flex items-center gap-1.5 cursor-pointer">
                    <Save className="w-3.5 h-3.5" /> Save Changes
                  </button>
                </div>
              )}

              {/* 1. Market Research & 5. Strategy */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-2">1. Market Research Summary</h3>
                  <p className="text-xs text-[var(--text-secondary)] leading-relaxed">{out.market_research_summary}</p>
                </div>
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#8b5cf6] mb-2">5. Core Marketing Strategy</h3>
                  <p className="text-xs text-[var(--text-secondary)] leading-relaxed">{out.marketing_strategy}</p>
                </div>
              </div>

              {/* 2. Target Audience Profile & 4. Marketing Objectives */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="mm-card p-4 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5]">2. Target Audience Profile</h3>
                  <p className="text-xs text-[var(--text-secondary)]">{out.target_audience_profile?.demographics}</p>
                  <div className="text-[11px] font-semibold mt-2">Pain Points</div>
                  <ul className="list-disc pl-4 text-xs text-[var(--text-muted)] space-y-1">
                    {(out.target_audience_profile?.pain_points || []).map((p: string, i: number) => <li key={i}>{p}</li>)}
                  </ul>
                </div>
                <div className="mm-card p-4 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5]">4. Marketing Objectives</h3>
                  <ul className="list-disc pl-4 text-xs text-[var(--text-secondary)] space-y-1.5">
                    {(out.marketing_objectives || []).map((m: string, i: number) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
              </div>

              {/* 3. Customer Personas */}
              <div className="mm-card p-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">3. Customer Personas</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {(out.customer_personas || []).map((p: any, idx: number) => (
                    <div key={idx} className="mm-card-elevated p-3.5 text-xs space-y-1.5">
                      <div className="font-semibold text-[var(--text-primary)]">{p.name}</div>
                      <div className="text-[11px] text-[#8b5cf6]">{p.role} • Age {p.age}</div>
                      <p className="text-[var(--text-secondary)]"><strong>Goals:</strong> {p.goals}</p>
                      <p className="text-[var(--text-muted)]"><strong>Challenges:</strong> {p.challenges}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* 6. Campaign Objectives & 12. Expected KPI Targets */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">6. Campaign Objectives</h3>
                  <div className="space-y-2">
                    {(out.campaign_objectives || []).map((co: any, i: number) => (
                      <div key={i} className="mm-card-elevated p-2.5 text-xs flex justify-between gap-2">
                        <div>
                          <div className="font-medium">{co.objective}</div>
                          <div className="text-[10px] text-[var(--text-muted)]">{co.kpi}</div>
                        </div>
                        <span className="text-[#14d9c5] font-semibold shrink-0">{co.target}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#8b5cf6] mb-3">12. Expected KPI Targets (Estimated)</h3>
                  <div className="grid grid-cols-3 gap-2 text-xs">
                    {[
                      ['Impressions', out.expected_kpi_targets?.impressions],
                      ['Reach', out.expected_kpi_targets?.reach],
                      ['CTR', out.expected_kpi_targets?.ctr_pct],
                      ['CPC', out.expected_kpi_targets?.cpc],
                      ['Conversions', out.expected_kpi_targets?.conversions],
                      ['Est. ROAS', out.expected_kpi_targets?.estimated_roas],
                    ].map(([lbl, val]) => (
                      <div key={String(lbl)} className="mm-card-elevated p-2.5">
                        <div className="text-[10px] text-[var(--text-muted)]">{lbl}</div>
                        <div className="font-bold text-sm mt-0.5">{val || '—'}</div>
                      </div>
                    ))}
                  </div>
                  <p className="text-[10px] text-amber-400/90 mt-2">{out.expected_kpi_targets?.uncertainty_note}</p>
                </div>
              </div>

              {/* 7. Content Pillars & 8. Marketing Funnel */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">7. Content Pillars</h3>
                  <div className="space-y-2">
                    {(out.content_pillars || []).map((cp: any, i: number) => (
                      <div key={i} className="mm-card-elevated p-2.5 text-xs">
                        <div className="flex justify-between font-semibold">
                          <span>{cp.pillar}</span>
                          <span className="text-[#14d9c5]">{cp.share_pct}%</span>
                        </div>
                        <p className="text-[var(--text-muted)] mt-0.5">{cp.angle}</p>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">8. Marketing Funnel</h3>
                  <div className="space-y-2">
                    {(out.marketing_funnel || []).map((f: any, i: number) => (
                      <div key={i} className="mm-card-elevated p-2.5 text-xs">
                        <div className="font-semibold text-[#a78bfa]">{f.stage}</div>
                        <p className="text-[var(--text-secondary)] mt-0.5">{f.tactic}</p>
                        <div className="text-[10px] text-[var(--text-muted)] mt-0.5">Goal: {f.conversion_goal}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* 9. Platform Recommendations & 10. Budget Allocation */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">9. Platform Recommendations</h3>
                  <div className="space-y-2">
                    {(out.platform_recommendations || []).map((pr: any, i: number) => (
                      <div key={i} className="mm-card-elevated p-2.5 text-xs">
                        <div className="flex justify-between">
                          <span className="font-semibold">{pr.platform} — {pr.role}</span>
                          <span className="text-[10px] text-[#14d9c5]">{pr.priority}</span>
                        </div>
                        <p className="text-[var(--text-muted)] mt-0.5">{pr.format_focus}</p>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">10. Campaign Budget Allocation</h3>
                  <div className="space-y-2.5">
                    {(out.budget_allocation || []).map((ba: any, i: number) => (
                      <div key={i} className="text-xs">
                        <div className="flex justify-between mb-1">
                          <span className="font-medium">{ba.platform}</span>
                          <span className="font-semibold text-[#14d9c5]">{ba.percentage}% (${Number(ba.amount).toLocaleString()})</span>
                        </div>
                        <div className="h-1.5 rounded-full bg-slate-700/40 overflow-hidden">
                          <div className="h-full bg-gradient-to-r from-[#14d9c5] to-[#8b5cf6]" style={{ width: `${ba.percentage}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* 11. Suggested Advertising Strategy & 13. Timeline & 14. Recommendations */}
              <div className="mm-card p-4 space-y-2 text-xs">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5]">11. Suggested Advertising Strategy</h3>
                <p className="text-[var(--text-secondary)]"><strong>Bidding:</strong> {out.advertising_strategy?.bidding_approach}</p>
                <p className="text-[var(--text-secondary)]"><strong>Retargeting:</strong> {out.advertising_strategy?.retargeting_plan}</p>
                <p className="text-[var(--text-muted)]"><strong>Testing Cadence:</strong> {out.advertising_strategy?.testing_cadence}</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">13. Campaign Timeline</h3>
                  <div className="space-y-2">
                    {(out.campaign_timeline || []).map((tl: any, i: number) => (
                      <div key={i} className="mm-card-elevated p-2.5 text-xs">
                        <div className="font-semibold">{tl.phase} <span className="text-[#8b5cf6]">({tl.window})</span></div>
                        <p className="text-[var(--text-muted)] mt-0.5">{tl.focus}</p>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="mm-card p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#14d9c5] mb-3">14. Actionable Recommendations</h3>
                  <ul className="list-disc pl-4 text-xs text-[var(--text-secondary)] space-y-1.5">
                    {(out.actionable_recommendations || []).map((rec: string, i: number) => (
                      <li key={i}>{rec}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
