import React, { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Bot, Copy, Send, Sparkles, Trash2, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { apiRequest } from '../../lib/api';

interface ChatMsg {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  metadata?: { suggestions?: string[]; generation_mode?: string };
}

const QUICK_PROMPTS = [
  'Analyze my latest campaign',
  'Suggest ways to improve my ROAS',
  'Create a 7-day Instagram marketing campaign',
  'Generate five Reel ideas for my product',
  'Why is my engagement decreasing?',
  'Compare my campaigns',
];

const ACTION_ROUTES: Record<string, string> = {
  'Open AI Content Studio': '/content',
  'Add to Content Calendar': '/calendar',
  'Open Content Calendar': '/calendar',
  'Open Optimization Engine': '/optimization',
  'Compare Campaigns': '/campaigns',
  'Run Multi-Agent Review': '/agents',
  'Open Audience Intelligence': '/audience',
  'Open Marketing Analytics': '/analytics',
  'Open Campaign Manager': '/campaigns',
  'Go to Campaign Manager': '/campaigns',
  'Open AI Marketing Studio': '/studio',
  'Open Settings': '/settings',
};

export function GlobalAssistant() {
  const { activeWorkspace } = useAuth();
  const { showToast } = useToast();
  const location = useLocation();
  const navigate = useNavigate();

  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open || !activeWorkspace) return;
    apiRequest<ChatMsg[]>(`/api/assistant/history?workspace_id=${activeWorkspace.id}`)
      .then(setMessages)
      .catch(() => {});
  }, [open, activeWorkspace]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, open]);

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || !activeWorkspace || sending) return;
    setInput('');
    const tempUser: ChatMsg = { id: Date.now(), role: 'user', content: text };
    setMessages((prev) => [...prev, tempUser]);
    setSending(true);
    try {
      const reply = await apiRequest<ChatMsg>(
        `/api/assistant/chat?workspace_id=${activeWorkspace.id}`,
        {
          method: 'POST',
          body: JSON.stringify({
            message: text,
            current_page: location.pathname,
          }),
        }
      );
      setMessages((prev) => [...prev, reply]);
    } catch (err: any) {
      showToast(err.message || 'Assistant failed to respond', 'error');
    } finally {
      setSending(false);
    }
  };

  const clearHistory = async () => {
    if (!activeWorkspace) return;
    await apiRequest(`/api/assistant/history?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    setMessages([]);
    showToast('Assistant conversation cleared', 'info');
  };

  const copyText = (txt: string) => {
    navigator.clipboard.writeText(txt);
    showToast('Copied response to clipboard', 'success');
  };

  return (
    <>
      {!open && (
        <button
          onClick={() => setOpen(true)}
          className="fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-full bg-[#101827] dark:bg-[#14d9c5] text-white dark:text-[#0b111c] shadow-2xl border border-[#14d9c5]/40 hover:scale-[1.03] transition-transform cursor-pointer"
        >
          <Sparkles className="w-4 h-4" />
          <span className="text-xs font-semibold">AI Assistant</span>
        </button>
      )}

      {open && (
        <div className="fixed bottom-5 right-5 z-50 w-[94vw] max-w-[400px] h-[560px] max-h-[82vh] mm-card shadow-2xl flex flex-col overflow-hidden border-[#14d9c5]/35">
          {/* Header */}
          <div className="px-4 py-3 bg-[#101827] text-white border-b border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-[#8b5cf6]/25 border border-[#8b5cf6]/40 flex items-center justify-center text-[#c4b5fd]">
                <Bot className="w-4 h-4" />
              </div>
              <div>
                <div className="text-xs font-semibold">MARKETMIND Copilot</div>
                <div className="text-[10px] text-[#14d9c5] truncate max-w-[200px]">
                  Synced: {activeWorkspace?.business_name || 'Workspace'}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button onClick={clearHistory} title="Clear history" className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-white cursor-pointer">
                <Trash2 className="w-3.5 h-3.5" />
              </button>
              <button onClick={() => setOpen(false)} className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-white cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-3 bg-[var(--bg-canvas)]/50">
            {messages.length === 0 && (
              <div className="space-y-3">
                <div className="mm-card-elevated p-3.5 text-xs text-[var(--text-secondary)] leading-relaxed">
                  Ask me anything about <strong>{activeWorkspace?.business_name}</strong> — I read your stored campaigns, KPIs, and performance trends in real time.
                </div>
                <div className="grid grid-cols-1 gap-1.5">
                  {QUICK_PROMPTS.map((qp) => (
                    <button
                      key={qp}
                      onClick={() => sendMessage(qp)}
                      className="text-left px-3 py-2 rounded-lg text-[11px] bg-[var(--bg-surface)] border border-[var(--border-subtle)] hover:border-[#14d9c5]/50 text-[var(--text-secondary)] hover:text-[#14d9c5] transition-colors cursor-pointer"
                    >
                      {qp}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div key={m.id} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
                <div
                  className={`max-w-[90%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-wrap ${
                    m.role === 'user'
                      ? 'bg-[#14d9c5] text-[#0b111c] font-medium'
                      : 'bg-[var(--bg-surface)] border border-[var(--border-subtle)] text-[var(--text-primary)]'
                  }`}
                >
                  {m.content}
                </div>
                {m.role === 'assistant' && (
                  <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                    <button
                      onClick={() => copyText(m.content)}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] text-[var(--text-muted)] hover:text-[#14d9c5] border border-[var(--border-subtle)] cursor-pointer"
                    >
                      <Copy className="w-2.5 h-2.5" /> Copy
                    </button>
                    {m.metadata?.suggestions?.map((s) => (
                      <button
                        key={s}
                        onClick={() => {
                          if (ACTION_ROUTES[s]) {
                            navigate(ACTION_ROUTES[s]);
                            setOpen(false);
                          } else {
                            sendMessage(s);
                          }
                        }}
                        className="px-2 py-0.5 rounded text-[10px] bg-[#8b5cf6]/12 text-[#a78bfa] border border-[#8b5cf6]/25 hover:bg-[#8b5cf6]/25 cursor-pointer"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {sending && (
              <div className="text-[11px] text-[var(--text-muted)] px-2 animate-pulse">
                Analyzing workspace data...
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="p-3 border-t border-[var(--border-subtle)] bg-[var(--bg-surface)] flex items-center gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about ROAS, campaigns, content..."
              className="mm-input py-2 text-xs"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              className="p-2.5 rounded-lg bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] disabled:opacity-40 cursor-pointer shrink-0"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      )}
    </>
  );
}
