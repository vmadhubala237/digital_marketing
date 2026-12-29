import React, { useCallback, useEffect, useState } from 'react';
import {
  CalendarPlus,
  Copy,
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
import { PLATFORMS } from '../lib/format';
import { GeneratedContent } from '../types';
import { DataBadge } from '../components/ui/DataBadge';
import { Modal } from '../components/ui/Modal';

const CONTENT_CATEGORIES = [
  'Instagram Captions',
  'Facebook Post Content',
  'Instagram Reel Scripts',
  'YouTube Video Scripts',
  'Google-Style Advertisement Copy',
  'Headlines and Descriptions',
  'Blog Articles',
  'Email Marketing Content',
  'Product Descriptions',
  'Social Media Post Ideas',
  'Hashtag Suggestions',
  'Content Calendars',
  'Creative Image Prompts',
];

export function ContentStudioPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [saved, setSaved] = useState<GeneratedContent[]>([]);
  const [generating, setGenerating] = useState(false);

  const [productService, setProductService] = useState('');
  const [contentType, setContentType] = useState(CONTENT_CATEGORIES[0]);
  const [targetAudience, setTargetAudience] = useState('Startup founders & growth marketers');
  const [platform, setPlatform] = useState('Instagram');
  const [tone, setTone] = useState('Professional');
  const [language, setLanguage] = useState('English');
  const [length, setLength] = useState('Medium');
  const [objective, setObjective] = useState('Engagement');
  const [keywords, setKeywords] = useState('');
  const [variationsCount, setVariationsCount] = useState(3);

  const [draftTitle, setDraftTitle] = useState('');
  const [draftBody, setDraftBody] = useState('');
  const [variations, setVariations] = useState<string[]>([]);
  const [hashtags, setHashtags] = useState<string[]>([]);
  const [genMode, setGenMode] = useState('local_engine');
  const [activeVarIdx, setActiveVarIdx] = useState(0);

  const [calModalOpen, setCalModalOpen] = useState(false);
  const [calDate, setCalDate] = useState(new Date(Date.now() + 86400000).toISOString().slice(0, 10));
  const [calTime, setCalTime] = useState('10:00');

  useEffect(() => {
    if (activeWorkspace && !productService) {
      setProductService(activeWorkspace.business_name);
    }
  }, [activeWorkspace, productService]);

  const loadSaved = useCallback(async () => {
    if (!activeWorkspace) return;
    const list = await apiRequest<GeneratedContent[]>(`/api/content?workspace_id=${activeWorkspace.id}`);
    setSaved(list);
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
          target_audience: targetAudience.trim(),
          platform,
          brand_tone: tone,
          language,
          content_length: length,
          marketing_objective: objective,
          keywords,
          variations_count: variationsCount,
        }),
      });
      setDraftTitle(res.title || `${platform} ${contentType}`);
      setDraftBody(res.primary || '');
      setVariations(res.variations || [res.primary]);
      setHashtags(res.hashtags || []);
      setGenMode(res.generation_mode || 'local_engine');
      setActiveVarIdx(0);
      showToast(language.trim().toLowerCase() !== 'english' ? 'Generated (check language: the template engine writes English only)' : 'Content variations generated!', 'success');
    } catch (err: any) {
      showToast(err.message, 'error');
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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2.5">
          <PenTool className="w-6 h-6 text-[#8b5cf6]" /> AI Content Studio
        </h1>
        <p className="text-xs text-[var(--text-muted)] mt-1">
          Create multi-variation ad copy, scripts, captions, emails, blogs, hashtags, and creative prompts tailored to each platform.
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Form */}
        <form onSubmit={handleGenerate} className="xl:col-span-4 mm-card p-5 space-y-3.5 h-fit">
          <h2 className="text-sm font-semibold">Content Brief</h2>
          <div>
            <label className="mm-label">Content Category (13 Types)</label>
            <select className="mm-input" value={contentType} onChange={(e) => setContentType(e.target.value)}>
              {CONTENT_CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="mm-label">Product or Service</label>
            <input required className="mm-input" value={productService} onChange={(e) => setProductService(e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mm-label">Platform</label>
              <select className="mm-input" value={platform} onChange={(e) => setPlatform(e.target.value)}>
                {PLATFORMS.map((p) => <option key={p}>{p}</option>)}
                <option>Blog / Web</option>
              </select>
            </div>
            <div>
              <label className="mm-label">Objective</label>
              <select className="mm-input" value={objective} onChange={(e) => setObjective(e.target.value)}>
                <option>Engagement</option>
                <option>Awareness</option>
                <option>Traffic</option>
                <option>Leads</option>
                <option>Conversions</option>
                <option>Sales</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mm-label">Target Audience</label>
            <input className="mm-input" value={targetAudience} onChange={(e) => setTargetAudience(e.target.value)} />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="mm-label">Tone</label>
              <input className="mm-input text-xs" value={tone} onChange={(e) => setTone(e.target.value)} />
            </div>
            <div>
              <label className="mm-label">Language</label>
              <input className="mm-input text-xs" value={language} onChange={(e) => setLanguage(e.target.value)} />
            </div>
            <div>
              <label className="mm-label">Length</label>
              <select className="mm-input text-xs" value={length} onChange={(e) => setLength(e.target.value)}>
                <option>Short</option>
                <option>Medium</option>
                <option>Long</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div className="col-span-2">
              <label className="mm-label">Keywords (comma-separated)</label>
              <input className="mm-input" placeholder="ROAS, automation, growth" value={keywords} onChange={(e) => setKeywords(e.target.value)} />
            </div>
            <div>
              <label className="mm-label">Variations</label>
              <select className="mm-input" value={variationsCount} onChange={(e) => setVariationsCount(Number(e.target.value))}>
                {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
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

        {/* Workspace Output + Library */}
        <div className="xl:col-span-8 space-y-5">
          <div className="mm-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-semibold">Editor & Platform Preview</h2>
                {draftBody && <DataBadge type={genMode.startsWith('live_llm') ? 'live_llm' : 'local_engine'} />}
              </div>
              {draftBody && (
                <div className="flex flex-wrap gap-1.5">
                  <button onClick={() => handleGenerate()} className="px-2.5 py-1.5 rounded-lg text-[11px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                    <RefreshCw className="w-3 h-3" /> Regenerate
                  </button>
                  <button onClick={() => copyContent(`${draftBody}\n\n${hashtags.join(' ')}`)} className="px-2.5 py-1.5 rounded-lg text-[11px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                    <Copy className="w-3 h-3" /> Copy
                  </button>
                  <button onClick={() => handleSave('Draft')} className="px-2.5 py-1.5 rounded-lg text-[11px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 flex items-center gap-1 cursor-pointer">
                    <Save className="w-3 h-3" /> Save Draft
                  </button>
                  <button onClick={() => handleSave('Ready')} className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-[#14d9c5] text-[#0b111c] flex items-center gap-1 cursor-pointer">
                    <Save className="w-3 h-3" /> Save Asset
                  </button>
                  <button onClick={() => setCalModalOpen(true)} className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-[#8b5cf6] text-white flex items-center gap-1 cursor-pointer">
                    <CalendarPlus className="w-3 h-3" /> Add to Calendar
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
                    Variation {idx + 1}
                  </button>
                ))}
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="space-y-3">
                <input
                  value={draftTitle}
                  onChange={(e) => setDraftTitle(e.target.value)}
                  placeholder="Asset title..."
                  className="mm-input text-xs font-medium"
                />
                <textarea
                  rows={10}
                  value={draftBody}
                  onChange={(e) => setDraftBody(e.target.value)}
                  placeholder="Generated marketing copy will appear here. You can edit freely before saving or scheduling."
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

              {/* Platform Preview Card */}
              <div className="mm-card-elevated p-4 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between pb-3 mb-3 border-b border-[var(--border-subtle)]">
                    <div className="flex items-center gap-2">
                      <div className="w-7 h-7 rounded-full bg-gradient-to-br from-[#14d9c5] to-[#8b5cf6] flex items-center justify-center text-[#0b111c] font-bold text-xs">
                        {activeWorkspace?.business_name?.charAt(0) || 'M'}
                      </div>
                      <div>
                        <div className="text-xs font-semibold">{activeWorkspace?.business_name}</div>
                        <div className="text-[10px] text-[var(--text-muted)]">{platform} • {contentType}</div>
                      </div>
                    </div>
                    <span className="text-[10px] text-[#14d9c5] font-medium">Preview</span>
                  </div>
                  <div className="text-xs whitespace-pre-wrap leading-relaxed text-[var(--text-primary)] min-h-[160px]">
                    {draftBody || 'Your platform-specific post/ad preview will render here.'}
                  </div>
                </div>
                {hashtags.length > 0 && (
                  <div className="text-[11px] text-sky-400 mt-3 pt-2 border-t border-[var(--border-subtle)]">
                    {hashtags.join(' ')}
                  </div>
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
                        {item.platform} • {item.content_type} • {item.status} {item.is_demo ? '• Demo' : ''}
                      </div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        onClick={() => {
                          setDraftTitle(item.title);
                          setDraftBody(item.body);
                          setPlatform(item.platform);
                          setContentType(item.content_type);
                          setHashtags(item.hashtags || []);
                          setVariations(item.variations?.length ? item.variations : [item.body]);
                          setActiveVarIdx(0);
                        }}
                        className="px-2 py-1 rounded text-[10px] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 cursor-pointer"
                      >
                        Load
                      </button>
                      <button onClick={() => copyContent(item.body)} className="p-1 text-[var(--text-muted)] hover:text-[#14d9c5] cursor-pointer">
                        <Copy className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => handleDeleteSaved(item.id)} className="p-1 text-[var(--text-muted)] hover:text-rose-400 cursor-pointer">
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

      {/* Add to Calendar Modal */}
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
