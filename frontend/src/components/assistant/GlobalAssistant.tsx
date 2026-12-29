import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Bot, Copy, MessageSquarePlus, Send, Sparkles, Trash2, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { apiRequest } from '../../lib/api';

interface ChatMsg {
  id: number;
  session_id?: string;
  role: 'user' | 'assistant';
  content: string;
  metadata?: {
    suggestions?: string[];
    generation_mode?: string;
    sources?: Array<{ id: string; title: string; category: string }>;
  };
}

interface ChatSession {
  session_id: string;
  title: string;
  message_count: number;
}

const DEFAULT_SUGGESTIONS = [
  'Explain MARKETMIND AI architecture.',
  'How does the eight-agent system work?',
  'Analyze my latest campaign.',
  'How can I improve my ROAS?',
  'How do I generate Instagram Reels content?',
  'Explain all platform modules.',
  'How do I upload a campaign report?',
  'Explain the campaign optimization workflow.',
];

const DEFAULT_GREETING =
  "Hello! I'm MARKETMIND Copilot. I can help you understand the platform, analyze your marketing activities, explain campaign performance and guide you through every feature of MARKETMIND AI.";

const ACTION_ROUTES: Record<string, string> = {
  'Overview Dashboard': '/',
  'Open AI Marketing Studio': '/studio',
  'Open Campaign Manager': '/campaigns',
  'Open Ad Report Analyzer': '/campaign-optimization',
  'Open AI Content Studio': '/content',
  'Add to Content Calendar': '/calendar',
  'Open Content Calendar': '/calendar',
  'Open Audience Intelligence': '/audience',
  'Open Competitor Research': '/competitors',
  'Open Marketing Analytics': '/analytics',
  'Open Optimization Engine': '/optimization',
  'Open Agent Command Center': '/agents',
  'Run Multi-Agent Review': '/agents',
  'Open Reports': '/reports',
  'Open Settings': '/settings',
};

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={i} className="font-semibold text-white">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code key={i} className="px-1 py-0.5 rounded bg-slate-800/80 text-[#14d9c5] font-mono text-[10px]">
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

function MarkdownView({ text }: { text: string }) {
  const lines = text.split('\n');
  const nodes: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Fenced code block
    if (line.trim().startsWith('```')) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i++;
      }
      nodes.push(
        <pre key={`code-${i}`} className="my-1.5 p-2 rounded-lg bg-[#0b111c] border border-slate-800 font-mono text-[10px] overflow-x-auto text-slate-200">
          {codeLines.join('\n')}
        </pre>
      );
      i++;
      continue;
    }

    // Markdown table
    if (line.trim().startsWith('|') && i + 1 < lines.length && lines[i + 1].includes('---')) {
      const headers = line.split('|').map((c) => c.trim()).filter(Boolean);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        rows.push(lines[i].split('|').map((c) => c.trim()).filter(Boolean));
        i++;
      }
      nodes.push(
        <div key={`tbl-${i}`} className="my-1.5 overflow-x-auto border border-slate-700/60 rounded-lg">
          <table className="w-full text-[10px]">
            <thead className="bg-[#0b111c]/80">
              <tr>
                {headers.map((h, idx) => (
                  <th key={idx} className="text-left px-2 py-1 text-[#14d9c5] font-semibold">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {rows.map((r, rIdx) => (
                <tr key={rIdx}>
                  {headers.map((_, cIdx) => (
                    <td key={cIdx} className="px-2 py-1">{renderInline(r[cIdx] || '')}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (line.startsWith('### ')) {
      nodes.push(<div key={i} className="text-xs font-bold text-[#14d9c5] mt-2 mb-1">{renderInline(line.slice(4))}</div>);
    } else if (line.startsWith('## ')) {
      nodes.push(<div key={i} className="text-xs font-bold text-white mt-2 mb-1">{renderInline(line.slice(3))}</div>);
    } else if (line.trim().startsWith('- ') || /^\d+\.\s/.test(line.trim())) {
      nodes.push(<div key={i} className="pl-2.5 my-0.5 leading-relaxed">{renderInline(line)}</div>);
    } else if (line.trim() === '') {
      nodes.push(<div key={i} className="h-1.5" />);
    } else {
      nodes.push(<p key={i} className="leading-relaxed my-0.5">{renderInline(line)}</p>);
    }
    i++;
  }

  return <div className="space-y-0.5">{nodes}</div>;
}

export function GlobalAssistant() {
  const { activeWorkspace } = useAuth();
  const { showToast } = useToast();
  const location = useLocation();
  const navigate = useNavigate();

  const [open, setOpen] = useState(false);
  const [sessionId, setSessionId] = useState('default');
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [greeting, setGreeting] = useState(DEFAULT_GREETING);
  const [suggestions, setSuggestions] = useState<string[]>(DEFAULT_SUGGESTIONS);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    apiRequest<{ greeting: string; suggested_questions: string[] }>('/api/assistant/config')
      .then((cfg) => {
        if (cfg.greeting) setGreeting(cfg.greeting);
        if (cfg.suggested_questions?.length) setSuggestions(cfg.suggested_questions);
      })
      .catch(() => {});
  }, [open]);

  const loadConversation = useCallback(async (sid: string) => {
    if (!activeWorkspace) return;
    try {
      const [hist, sess] = await Promise.all([
        apiRequest<ChatMsg[]>(`/api/assistant/history?workspace_id=${activeWorkspace.id}&session_id=${encodeURIComponent(sid)}`),
        apiRequest<ChatSession[]>(`/api/assistant/sessions?workspace_id=${activeWorkspace.id}`),
      ]);
      setMessages(hist);
      setSessions(sess);
    } catch {
      // handled cleanly
    }
  }, [activeWorkspace]);

  useEffect(() => {
    if (open && activeWorkspace) {
      loadConversation(sessionId);
    }
  }, [open, activeWorkspace, sessionId, loadConversation]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, open]);

  const startNewConversation = () => {
    const newId = `chat-${Date.now()}`;
    setSessionId(newId);
    setMessages([]);
    setErrorMsg('');
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || !activeWorkspace || sending) return;
    setInput('');
    setErrorMsg('');
    const tempUser: ChatMsg = { id: Date.now(), session_id: sessionId, role: 'user', content: text };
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
            session_id: sessionId,
          }),
        }
      );
      setMessages((prev) => [...prev, reply]);
      apiRequest<ChatSession[]>(`/api/assistant/sessions?workspace_id=${activeWorkspace.id}`)
        .then(setSessions)
        .catch(() => {});
    } catch (err: any) {
      const msg = err.message || 'MARKETMIND Copilot could not respond.';
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setSending(false);
    }
  };

  const clearHistory = async () => {
    if (!activeWorkspace) return;
    await apiRequest(
      `/api/assistant/history?workspace_id=${activeWorkspace.id}&session_id=${encodeURIComponent(sessionId)}`,
      { method: 'DELETE' }
    );
    setMessages([]);
    showToast('Conversation cleared', 'info');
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
          aria-label="Open MARKETMIND Copilot"
          className="fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-full bg-[#101827] dark:bg-[#14d9c5] text-white dark:text-[#0b111c] shadow-2xl border border-[#14d9c5]/40 hover:scale-[1.03] transition-transform cursor-pointer"
        >
          <Sparkles className="w-4 h-4" />
          <span className="text-xs font-semibold">MARKETMIND Copilot</span>
        </button>
      )}

      {open && (
        <div className="fixed bottom-5 right-5 z-50 w-[95vw] max-w-[440px] h-[610px] max-h-[85vh] mm-card shadow-2xl flex flex-col overflow-hidden border-[#14d9c5]/35">
          {/* Header */}
          <div className="px-4 py-3 bg-[#101827] text-white border-b border-slate-800 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-lg bg-[#8b5cf6]/25 border border-[#8b5cf6]/40 flex items-center justify-center text-[#c4b5fd] shrink-0">
                <Bot className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                <div className="text-xs font-bold tracking-tight truncate">MARKETMIND Copilot</div>
                <div className="text-[10px] text-[#14d9c5] truncate">
                  Your AI Marketing &amp; Platform Intelligence Assistant
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1 shrink-0">
              <button onClick={startNewConversation} title="New conversation" aria-label="New conversation" className="p-1.5 rounded hover:bg-slate-800 text-slate-300 hover:text-[#14d9c5] cursor-pointer">
                <MessageSquarePlus className="w-3.5 h-3.5" />
              </button>
              <button onClick={clearHistory} title="Clear conversation" aria-label="Clear conversation" className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-white cursor-pointer">
                <Trash2 className="w-3.5 h-3.5" />
              </button>
              <button onClick={() => setOpen(false)} title="Close" aria-label="Close Copilot" className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-white cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Workspace context & Session switcher */}
          <div className="px-3.5 py-2 bg-[#0d1421] border-b border-slate-800 flex items-center justify-between gap-2 text-[10px] text-slate-400">
            <span className="truncate">
              Workspace: <strong className="text-slate-200">{activeWorkspace?.business_name || 'None'}</strong>
            </span>
            {sessions.length > 0 && (
              <select
                aria-label="Conversation History"
                value={sessionId}
                onChange={(e) => setSessionId(e.target.value)}
                className="bg-[#172133] border border-slate-700 rounded px-2 py-0.5 text-[10px] text-slate-200 max-w-[170px]"
              >
                {!sessions.some((s) => s.session_id === sessionId) && (
                  <option value={sessionId}>New conversation</option>
                )}
                {sessions.map((s) => (
                  <option key={s.session_id} value={s.session_id}>
                    {s.title} ({s.message_count})
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-3 bg-[var(--bg-canvas)]/60">
            {messages.length === 0 && (
              <div className="space-y-3">
                <div className="mm-card-elevated p-3.5 text-xs text-[var(--text-secondary)] leading-relaxed">
                  {greeting}
                </div>
                <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)] px-1">
                  Suggested Questions
                </div>
                <div className="grid grid-cols-1 gap-1.5">
                  {suggestions.map((qp) => (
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
                  className={`max-w-[92%] rounded-xl px-3.5 py-2.5 text-xs ${
                    m.role === 'user'
                      ? 'bg-[#14d9c5] text-[#0b111c] font-medium whitespace-pre-wrap'
                      : 'bg-[var(--bg-surface)] border border-[var(--border-subtle)] text-[var(--text-primary)]'
                  }`}
                >
                  {m.role === 'user' ? m.content : <MarkdownView text={m.content} />}
                </div>
                {m.role === 'assistant' && (
                  <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                    <button
                      onClick={() => copyText(m.content)}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] text-[var(--text-muted)] hover:text-[#14d9c5] border border-[var(--border-subtle)] cursor-pointer"
                    >
                      <Copy className="w-2.5 h-2.5" /> Copy
                    </button>
                    {m.metadata?.sources?.slice(0, 2).map((src) => (
                      <span key={src.id} className="px-2 py-0.5 rounded text-[9px] bg-slate-800/70 text-slate-400">
                        KB: {src.category}
                      </span>
                    ))}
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
              <div className="text-[11px] text-[#14d9c5] px-2 animate-pulse">
                Retrieving project knowledge &amp; workspace metrics...
              </div>
            )}
            {errorMsg && (
              <div role="alert" className="text-[11px] text-rose-400 bg-rose-500/10 border border-rose-500/25 rounded-lg px-3 py-2">
                {errorMsg}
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
              placeholder="Ask about architecture, agents, KPIs, or your campaigns..."
              className="mm-input py-2 text-xs"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              aria-label="Send message"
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
