import React, { useCallback, useEffect, useState } from 'react';
import {
  CalendarPlus,
  Copy,
  Download,
  Loader2,
  PenTool,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { GeneratedContent } from '../types';
import { DataBadge } from '../components/ui/DataBadge';
import { Modal } from '../components/ui/Modal';

const DEFAULT_PLATFORMS = ['Search Ads', 'Instagram', 'Facebook', 'YouTube', 'LinkedIn', 'TikTok', 'Email', 'Blog / Web'];
const DEFAULT_TYPES: Record<string, string[]> = {
  Instagram: ['Reels Script', 'Single Image Post', 'Carousel Content', 'Caption', 'Hashtags', 'Story Content'],
  Facebook: ['Facebook Post', 'Ad Copy', 'Promotional Caption', 'Carousel Content', 'Video Script', 'Hashtags'],
  YouTube: ['Video Script', 'Shorts Script', 'Video Title', 'Video Description', 'Thumbnail Text', 'Tags', 'Community Post'],
  LinkedIn: ['Professional Post', 'Carousel Content', 'Thought Leadership Article', 'Company Announcement', 'Promotional Post', 'Hashtags'],
  TikTok: ['Short Video Script', 'Hook Ideas', 'Caption', 'Trending-Style Content Ideas', 'Hashtags'],
  'Search Ads': ['Ad Headlines', 'Ad Descriptions', 'Keyword Suggestions', 'Call-to-Action Variations', 'Responsive Search Ad Copy'],
  Email: ['Subject Line', 'Email Body', 'Promotional Email', 'Welcome Email', 'Follow-up Email', 'Newsletter'],
  'Blog / Web': ['SEO Blog Article', 'Website Landing Page Copy', 'Product Description', 'SEO Meta Title', 'Meta Description', 'FAQ Content'],
};
const DEFAULT_TONES = [
  'Professional', 'Friendly', 'Conversational', 'Persuasive', 'Creative',
  'Informative', 'Educational', 'Humorous', 'Inspirational', 'Luxury / Premium',
  'Bold', 'Emotional', 'Corporate', 'Minimalist', 'Storytelling',
];
const LANGUAGES = ['English', 'Tanglish', 'Tamil'];
const LENGTHS = ['Short', 'Medium', 'Long'];
const VARIATION_COUNTS = [1, 2, 3, 5];

export function ContentStudioPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [catalog, setCatalog] = useState<any>(null);
  const [saved, setSaved] = useState<GeneratedContent[]>([]);
  const [generating, setGenerating] = useState(false);

  const [platform, setPlatform] = useState('Instagram');
  const [contentType, setContentType] = useState(DEFAULT_TYPES['Instagram'][0]);
  const [productService, setProductService] = useState('');
  const [targetAudience, setTargetAudience] = useState('Startup founders & growth marketers');
  const [tone, setTone] = useState('Professional');
  const [secondaryTones, setSecondaryTones] = useState<string[]>([]);
  const [language, setLanguage] = useState('English');
  const [length, setLength] = useState('Medium');
  const [objective, setObjective] = useState('Engagement');
  const [keywords, setKeywords] = useState('');
  const [variationsCount, setVariationsCount] = useState(3);
  const [extraFields, setExtraFields] = useState<Record<string, string>>({});

  const [draftTitle, setDraftTitle] = useState('');
  const [draftBody, setDraftBody] = useState('');
  const [variations, setVariations] = useState<string[]>([]);
  const [structuredVars, setStructuredVars] = useState<any[]>([]);
  const [hashtags, setHashtags] = useState<string[]>([]);
  const [genMode, setGenMode] = useState('local_engine');
  const [activeVarIdx, setActiveVarIdx] = useState(0);

  const [calModalOpen, setCalModalOpen] = useState(false);
  const [calDate, setCalDate] = useState(new Date(Date.now() + 86400000).toISOString().slice(0, 10));
  const [calTime, setCalTime] = useState('10:00');

  useEffect(() => {
    apiRequest('/api/content/catalog').then(setCatalog).catch(() => {});
  }, []);

  useEffect(() => {
    if (activeWorkspace && !productService) {
      setProductService(activeWorkspace.business_name);
    }
  }, [activeWorkspace, productService]);

  const platforms: string[] = catalog?.platforms || DEFAULT_PLATFORMS;
  const contentTypesByPlatform: Record<string, string[]> = catalog?.content_types_by_platform || DEFAULT_TYPES;
  const availableContentTypes = contentTypesByPlatform[platform] || ['Caption'];
  const tones: string[] = catalog?.tones || DEFAULT_TONES;
  const dynamicFields: any[] = catalog?.dynamic_fields?.[platform]?.[contentType] || [];

  const handlePlatformChange = (nextPlat: string) => {
    setPlatform(nextPlat);
    const nextTypes = contentTypesByPlatform[nextPlat] || ['Caption'];
    setContentType(nextTypes[0]);
    setExtraFields({});
  };

  const handleContentTypeChange = (nextType: string) => {
    setContentType(nextType);
    setExtraFields({});
  };

  const toggleSecondaryTone = (t: string) => {
    if (t === tone) return;
    setSecondaryTones((prev) =>
      prev.includes(t) ? prev.filter((x) => x !== t) : prev.length < 3 ? [...prev, t] : prev
    );
  };

  const loadSaved = useCallback(async () => {
    if (!activeWorkspace) return;
    try {
      const list = await apiRequest<GeneratedContent[]>(`/api/content?workspace_id=${activeWorkspace.id}`);
      setSaved(list);
    } catch {
      // handled gracefully
    }
  }, [activeWorkspace]);

  useEffect(() => {
    loadSaved();
  }, [loadSaved]);

  const handleGenerate = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!activeWorkspace || !productService.trim()) return;
    setGenerating(true);
    try {
      const res = await apiRequest<any>(`/api/content/generate?workspace_id=${activeWorkspace.id}`, {
        method: 'POST',
        body: JSON.stringify({
          product_service: productService.trim(),
          content_type: contentType,
          target_audience: targetAudience.trim() || 'Target audience',
          platform,
          brand_tone: tone,
          secondary_tones: secondaryTones,
          language,
          content_length: length,
          marketing_objective: objective,
          keywords,
          variations_count: variationsCount,
          extra_fields: extraFields,
        }),
      });
      setDraftTitle(res.title || `${platform} ${contentType}`);
      setDraftBody(res.primary || '');
      setVariations(res.variations || [res.primary]);
      setStructuredVars(res.structured_variations || []);
      setHashtags(res.hashtags || []);
      setGenMode(res.generation_mode || 'local_engine');
      setActiveVarIdx(0);
      showToast(`Generated ${res.variations?.length || 1} ${language} variation(s) for ${platform}`, 'success');
    } catch (err: any) {
      showToast(err.message || 'Content generation failed', 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleSave = async (status: 'Draft' | 'Ready' = 'Ready') => {
    if (!activeWorkspace || !draftBody.trim()) return;
    try {
      await apiRequest(`/api/content?workspace_id=${activeWorkspace.id}`, {
        method: 'POST',
        body: JSON.stringify({
          title: draftTitle.trim() || `${platform} ${contentType}`,
          content_type: contentType,
          platform,
          product_service: productService,
          target_audience: targetAudience,
          brand_tone: tone,
          language,
          objective,
          keywords,
          body: draftBody,
          variations,
          hashtags,
          extra_fields: extraFields,
          structured_variations: structuredVars,
          status,
          generation_mode: genMode,
        }),
      });
      showToast(`Saved to library as ${status}`, 'success');
      loadSaved();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const handleDeleteSaved = async (id: number) => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Delete Content Asset',
      message: 'Remove this saved content item from your library?',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/content/${id}?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    showToast('Content deleted', 'info');
    loadSaved();
  };

  const handleExportLocal = (ext: 'md' | 'txt') => {
    if (!draftBody.trim()) return;
    const content = `# ${draftTitle || `${platform} ${contentType}`}\n\nPlatform: ${platform} | Type: ${contentType} | Language: ${language} | Tone: ${tone}\n\n${draftBody}\n\n${hashtags.join(' ')}\n`;
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(draftTitle || 'content').replace(/[^A-Za-z0-9_-]+/g, '_').slice(0, 45)}.${ext}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`Exported as .${ext}`, 'success');
  };

  const handleSendToCalendar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !draftBody.trim()) return;
    await apiRequest(`/api/calendar?workspace_id=${activeWorkspace.id}`, {
      method: 'POST',
      body: JSON.stringify({
        title: draftTitle.trim() || `${platform} ${contentType}`,
        platform,
        content_type: contentType,
        description: draftBody.slice(0, 400),
        scheduled_at: `${calDate}T${calTime}`,
        status: 'Scheduled',
      }),
    });
    setCalModalOpen(false);
    showToast('Added to Content Calendar (local schedule)', 'success');
  };

  const copyContent = (txt: string) => {
    navigator.clipboard.writeText(txt);
    showToast('Copied to clipboard', 'success');
  };

  const activeStruct = structuredVars[activeVarIdx];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2.5">
          <PenTool className="w-6 h-6 text-[#8b5cf6]" /> AI Content Studio
        </h1>
        <p className="text-xs text-[var(--text-muted)] mt-1">
          Platform-aware, dynamic brief, multilingual content creation in English, Tanglish, and Tamil across 15 tones.
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Dynamic Form */}
        <form onSubmit={handleGenerate} className="xl:col-span-4 mm-card p-5 space-y-3.5 h-fit">
          <h2 className="text-sm font-semibold">1. Platform & Format</h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mm-label">Platform</label>
              <select
                aria-label="Platform"
                className="mm-input text-xs"
                value={platform}
                onChange={(e) => handlePlatformChange(e.target.value)}
              >
                {platforms.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
            <div>
              <label className="mm-label">Content Type</label>
              <select
                aria-label="Content Type"
                className="mm-input text-xs"
                value={contentType}
                onChange={(e) => handleContentTypeChange(e.target.value)}
              >
                {availableContentTypes.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
          </div>

          <h2 className="text-sm font-semibold pt-1">2. Campaign Brief</h2>
          <div>
            <label className="mm-label">Product / Service</label>
            <input required className="mm-input text-xs" value={productService} onChange={(e) => setProductService(e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mm-label">Campaign Objective</label>
              <select className="mm-input text-xs" value={objective} onChange={(e) => setObjective(e.target.value)}>
                {['Awareness', 'Traffic', 'Engagement', 'Leads', 'Conversions', 'Sales'].map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mm-label">Target Audience</label>
              <input className="mm-input text-xs" value={targetAudience} onChange={(e) => setTargetAudience(e.target.value)} />
            </div>
          </div>

          {/* Dynamic Context-Aware Fields */}
          {dynamicFields.length > 0 && (
            <div className="mm-card-elevated p-3 space-y-2.5">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-[#14d9c5]">
                {platform} · {contentType} Details
              </div>
              {dynamicFields.map((f: any) => (
                <div key={f.name}>
                  <label className="block text-[11px] text-[var(--text-secondary)] mb-1">{f.label}</label>
                  {f.type === 'select' ? (
                    <select
                      className="mm-input py-1.5 text-xs"
                      value={extraFields[f.name] ?? f.default ?? ''}
                      onChange={(e) => setExtraFields((p) => ({ ...p, [f.name]: e.target.value }))}
                    >
                      {(f.options || []).map((opt: string) => <option key={opt}>{opt}</option>)}
                    </select>
                  ) : (
                    <input
                      className="mm-input py-1.5 text-xs"
                      placeholder={f.placeholder || ''}
                      value={extraFields[f.name] ?? ''}
                      onChange={(e) => setExtraFields((p) => ({ ...p, [f.name]: e.target.value }))}
                    />
                  )}
                </div>
              ))}
            </div>
          )}

          <h2 className="text-sm font-semibold pt-1">3. Tone, Language & Output</h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mm-label">Primary Tone</label>
              <select aria-label="Primary Tone" className="mm-input text-xs" value={tone} onChange={(e) => setTone(e.target.value)}>
                {tones.map((t) => <option key={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="mm-label">Language</label>
              <select aria-label="Language" className="mm-input text-xs" value={language} onChange={(e) => setLanguage(e.target.value)}>
                {LANGUAGES.map((l) => <option key={l} value={l}>{l}</option>)}
              </select>
            </div>
          </div>

          <div>
            <label className="mm-label">Optional Secondary Tones (multi-variation blend)</label>
            <div className="flex flex-wrap gap-1">
              {tones.slice(0, 8).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => toggleSecondaryTone(t)}
                  className={`px-2 py-0.5 rounded text-[10px] border cursor-pointer ${
                    secondaryTones.includes(t)
                      ? 'bg-[#8b5cf6]/20 border-[#8b5cf6]/40 text-[#c4b5fd]'
                      : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="mm-label">Length</label>
              <select aria-label="Content Length" className="mm-input text-xs" value={length} onChange={(e) => setLength(e.target.value)}>
                {LENGTHS.map((l) => <option key={l}>{l}</option>)}
              </select>
            </div>
            <div>
              <label className="mm-label">Variations</label>
              <select aria-label="Variations" className="mm-input text-xs" value={variationsCount} onChange={(e) => setVariationsCount(Number(e.target.value))}>
                {VARIATION_COUNTS.map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </div>
            <div>
              <label className="mm-label">Keywords</label>
              <input className="mm-input text-xs" placeholder="ROAS, AI" value={keywords} onChange={(e) => setKeywords(e.target.value)} />
            </div>
          </div>

          <button
            type="submit"
            disabled={generating}
            className="w-full py-2.5 rounded-xl bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] text-sm font-semibold flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {generating ? 'Generating...' : 'Generate Content'}
          </button>
        </form>

        {/* Output Workspace + Library */}
        <div className="xl:col-span-8 space-y-5">
          <div className="mm-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold">Generated Output & Structured Preview</h2>
                {draftBody && <DataBadge type={genMode.startsWith('live_llm') ? 'live_llm' : 'local_engine'} />}
                {draftBody && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] bg-sky-500/10 text-sky-400 border border-sky-500/25">
                    {language} · {tone}
                  </span>
                )}
              </div>
              {draftBody && (
                <div className="flex flex-wrap gap-1.5">
                  <button onClick={() => handleGenerate()} className="px-2.5 py-1.5 rounded-lg text-[11px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                    <RefreshCw className="w-3 h-3" /> Regenerate
                  </button>
                  <button onClick={() => copyContent(`${draftBody}\n\n${hashtags.join(' ')}`)} className="px-2.5 py-1.5 rounded-lg text-[11px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                    <Copy className="w-3 h-3" /> Copy
                  </button>
                  <button onClick={() => handleExportLocal('md')} className="px-2.5 py-1.5 rounded-lg text-[11px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                    <Download className="w-3 h-3" /> Export .md
                  </button>
                  <button onClick={() => handleSave('Draft')} className="px-2.5 py-1.5 rounded-lg text-[11px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                    <Save className="w-3 h-3" /> Save Draft
                  </button>
                  <button onClick={() => handleSave('Ready')} className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-[#14d9c5] text-[#0b111c] flex items-center gap-1 cursor-pointer">
                    <Save className="w-3 h-3" /> Save Asset
                  </button>
                  <button onClick={() => setCalModalOpen(true)} className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-[#8b5cf6] text-white flex items-center gap-1 cursor-pointer">
                    <CalendarPlus className="w-3 h-3" /> Schedule
                  </button>
                </div>
              )}
            </div>

            {variations.length > 1 && (
              <div className="flex flex-wrap gap-1.5">
                {variations.map((v, idx) => (
                  <button
                    key={idx}
                    onClick={() => {
                      setActiveVarIdx(idx);
                      setDraftBody(v);
                    }}
                    className={`px-3 py-1 rounded-lg text-[11px] font-medium border cursor-pointer ${
                      activeVarIdx === idx
                        ? 'bg-[#8b5cf6]/20 text-[#c4b5fd] border-[#8b5cf6]/40'
                        : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
                    }`}
                  >
                    Variation {idx + 1}{structuredVars[idx]?.tone ? ` (${structuredVars[idx].tone})` : ''}
                  </button>
                ))}
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {/* Editable Raw Output */}
              <div className="space-y-3">
                <input
                  value={draftTitle}
                  onChange={(e) => setDraftTitle(e.target.value)}
                  placeholder="Asset title..."
                  className="mm-input text-xs font-medium"
                />
                <textarea
                  rows={12}
                  value={draftBody}
                  onChange={(e) => setDraftBody(e.target.value)}
                  placeholder="Select platform, content type, language, and tone, then click Generate Content."
                  className="mm-input text-xs leading-relaxed font-sans"
                />
                {hashtags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {hashtags.map((h) => (
                      <span key={h} className="px-2 py-0.5 rounded-md bg-[#14d9c5]/10 text-[#14d9c5] text-[11px]">
                        {h}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {/* Format-Aware Structured Card */}
              <div className="mm-card-elevated p-4 space-y-3 text-xs overflow-y-auto max-h-[380px]">
                <div className="flex items-center justify-between pb-2 border-b border-[var(--border-subtle)]">
                  <div>
                    <div className="font-semibold">{activeWorkspace?.business_name}</div>
                    <div className="text-[10px] text-[var(--text-muted)]">{platform} • {contentType} • {language}</div>
                  </div>
                  <span className="text-[10px] text-[#14d9c5] font-medium">Structured Card</span>
                </div>

                {!activeStruct ? (
                  <div className="text-[var(--text-muted)] min-h-[160px] flex items-center justify-center text-center">
                    Structured slides, script scenes, ad limits, or separated CTA/hashtags will render here after generation.
                  </div>
                ) : activeStruct.format === 'carousel' ? (
                  <div className="space-y-2">
                    {(activeStruct.slides || []).map((s: any) => (
                      <div key={s.slide_number} className="p-2.5 rounded-lg bg-[var(--bg-surface)] border border-[var(--border-subtle)]">
                        <div className="font-semibold text-[#14d9c5]">Slide {s.slide_number}: {s.title}</div>
                        <div className="text-[var(--text-primary)] mt-0.5">{s.body}</div>
                        <div className="text-[10px] text-[var(--text-muted)] mt-1">Visual Cue: {s.visual_cue}</div>
                      </div>
                    ))}
                  </div>
                ) : activeStruct.format === 'script' ? (
                  <div className="space-y-2.5">
                    <div className="p-2.5 rounded-lg bg-[#8b5cf6]/10 border border-[#8b5cf6]/30">
                      <div className="text-[10px] uppercase font-semibold text-[#c4b5fd]">Opening Hook ({activeStruct.duration})</div>
                      <div className="mt-0.5 font-medium">{activeStruct.opening_hook}</div>
                    </div>
                    {(activeStruct.scenes || []).map((sc: any, i: number) => (
                      <div key={i} className="p-2.5 rounded-lg bg-[var(--bg-surface)] border border-[var(--border-subtle)] space-y-1">
                        <div className="font-semibold text-[#14d9c5]">{sc.scene}</div>
                        <div><span className="text-[var(--text-muted)]">Visual:</span> {sc.visual_direction}</div>
                        <div><span className="text-[var(--text-muted)]">Voiceover:</span> {sc.dialogue_voiceover}</div>
                        <div><span className="text-[var(--text-muted)]">On-Screen:</span> <strong>{sc.on_screen_text}</strong></div>
                      </div>
                    ))}
                    <div className="p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-emerald-300">
                      <strong>CTA:</strong> {activeStruct.cta}
                    </div>
                  </div>
                ) : activeStruct.format === 'search_ads' ? (
                  <div className="space-y-2.5">
                    <div>
                      <div className="text-[10px] uppercase font-semibold text-[#14d9c5] mb-1">Headlines (30-char limit)</div>
                      {(activeStruct.headlines || []).map((h: any, i: number) => (
                        <div key={i} className="flex justify-between py-1 border-b border-[var(--border-subtle)]">
                          <span>{h.text}</span>
                          <span className="text-[10px] text-emerald-400">{h.chars}/{h.limit}</span>
                        </div>
                      ))}
                    </div>
                    <div>
                      <div className="text-[10px] uppercase font-semibold text-[#a78bfa] mb-1">Descriptions (90-char limit)</div>
                      {(activeStruct.descriptions || []).map((d: any, i: number) => (
                        <div key={i} className="flex justify-between gap-2 py-1 border-b border-[var(--border-subtle)]">
                          <span>{d.text}</span>
                          <span className="text-[10px] text-emerald-400 shrink-0">{d.chars}/{d.limit}</span>
                        </div>
                      ))}
                    </div>
                    <div><strong>Keywords:</strong> {(activeStruct.keywords || []).join(', ')}</div>
                    <div><strong>CTAs:</strong> {(activeStruct.ctas || []).join(' | ')}</div>
                  </div>
                ) : activeStruct.format === 'social' ? (
                  <div className="space-y-2.5">
                    <div className="p-2.5 rounded-lg bg-[var(--bg-surface)] border border-[var(--border-subtle)] whitespace-pre-wrap">
                      <div className="text-[10px] uppercase text-[#14d9c5] font-semibold mb-1">Main Caption</div>
                      {activeStruct.main_caption}
                    </div>
                    <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-emerald-300">
                      <div className="text-[10px] uppercase font-semibold">CTA</div>
                      {activeStruct.cta}
                    </div>
                    <div className="text-sky-400">{(activeStruct.hashtags || []).join(' ')}</div>
                  </div>
                ) : (
                  <div className="whitespace-pre-wrap leading-relaxed">{draftBody}</div>
                )}
              </div>
            </div>
          </div>

          {/* Saved Library */}
          <div className="mm-card p-5 space-y-3">
            <h2 className="text-sm font-semibold">Saved Content Library ({saved.length})</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {saved.map((item) => (
                <div key={item.id} className="mm-card-elevated p-3.5 text-xs space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-semibold truncate">{item.title}</div>
                      <div className="text-[10px] text-[var(--text-muted)]">
                        {item.platform} • {item.content_type} • {item.language} • {item.brand_tone} • {item.status} {item.is_demo ? '• Demo' : ''}
                      </div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        onClick={() => {
                          setDraftTitle(item.title);
                          setDraftBody(item.body);
                          setPlatform(item.platform);
                          setContentType(item.content_type);
                          setLanguage(item.language || 'English');
                          setTone(item.brand_tone || 'Professional');
                          setHashtags(item.hashtags || []);
                          setVariations(item.variations?.length ? item.variations : [item.body]);
                          setStructuredVars((item as any).structured_variations || []);
                          setActiveVarIdx(0);
                        }}
                        className="px-2 py-1 rounded text-[10px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 cursor-pointer"
                      >
                        Load
                      </button>
                      <button onClick={() => copyContent(item.body)} className="p-1 text-[var(--text-muted)] hover:text-[#14d9c5] cursor-pointer" title="Copy">
                        <Copy className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => handleDeleteSaved(item.id)} className="p-1 text-[var(--text-muted)] hover:text-rose-400 cursor-pointer" title="Delete">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <p className="text-[var(--text-secondary)] line-clamp-3 whitespace-pre-wrap">{item.body}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Schedule Modal */}
      <Modal open={calModalOpen} onClose={() => setCalModalOpen(false)} title="Schedule on Content Calendar">
        <form onSubmit={handleSendToCalendar} className="space-y-3 text-xs">
          <p className="text-[var(--text-muted)]">Creates a local scheduled item — no external social account will be published automatically.</p>
          <div>
            <label className="mm-label">Title</label>
            <input required className="mm-input" value={draftTitle} onChange={(e) => setDraftTitle(e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mm-label">Date</label>
              <input type="date" required className="mm-input" value={calDate} onChange={(e) => setCalDate(e.target.value)} />
            </div>
            <div>
              <label className="mm-label">Time</label>
              <input type="time" required className="mm-input" value={calTime} onChange={(e) => setCalTime(e.target.value)} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCalModalOpen(false)} className="px-4 py-2 rounded-lg border border-[var(--border-subtle)] cursor-pointer">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Schedule</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
