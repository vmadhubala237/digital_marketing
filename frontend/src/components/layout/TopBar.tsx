import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bell,
  Building2,
  ChevronDown,
  HelpCircle,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  Sun,
  User as UserIcon,
  CheckCheck,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { apiRequest } from '../../lib/api';
import { Modal } from '../ui/Modal';
import { fmtDateTime } from '../../lib/format';

interface SearchResult {
  type: string;
  id: number;
  title: string;
  subtitle: string;
  route: string;
}

export function TopBar({ onOpenMobileMenu }: { onOpenMobileMenu: () => void }) {
  const {
    user,
    workspaces,
    activeWorkspace,
    selectWorkspace,
    notifications,
    markAllNotificationsRead,
    logout,
  } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [wsOpen, setWsOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);

  const searchRef = useRef<HTMLDivElement>(null);
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setSearchOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  useEffect(() => {
    if (!query.trim() || !activeWorkspace) {
      setResults([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await apiRequest<SearchResult[]>(
          `/api/workspace/search?workspace_id=${activeWorkspace.id}&q=${encodeURIComponent(query.trim())}`
        );
        setResults(res);
        setSearchOpen(true);
      } catch {
        setResults([]);
      }
    }, 220);
    return () => clearTimeout(timer);
  }, [query, activeWorkspace]);

  return (
    <header className="sticky top-0 z-30 h-16 px-4 lg:px-6 flex items-center justify-between gap-3 bg-[var(--bg-surface)]/95 backdrop-blur border-b border-[var(--border-subtle)]">
      {/* Left: mobile menu + workspace switcher */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="lg:hidden p-2 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
        >
          <Menu className="w-5 h-5" />
        </button>

        {/* Workspace Switcher */}
        <div className="relative">
          <button
            onClick={() => {
              setWsOpen((v) => !v);
              setNotifOpen(false);
              setProfileOpen(false);
            }}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] hover:border-[#14d9c5]/50 text-xs font-medium cursor-pointer max-w-[220px]"
          >
            <Building2 className="w-3.5 h-3.5 text-[#14d9c5] shrink-0" />
            <span className="truncate">{activeWorkspace?.name || 'Workspace'}</span>
            <ChevronDown className="w-3.5 h-3.5 text-[var(--text-muted)] shrink-0" />
          </button>
          {wsOpen && (
            <div className="absolute left-0 mt-2 w-64 mm-card shadow-2xl p-1.5 z-50">
              <div className="px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Switch Workspace
              </div>
              {workspaces.map((ws) => (
                <button
                  key={ws.id}
                  onClick={() => {
                    selectWorkspace(ws.id);
                    setWsOpen(false);
                  }}
                  className={`w-full text-left px-2.5 py-2 rounded-lg text-xs cursor-pointer flex items-center justify-between ${
                    ws.id === activeWorkspace?.id
                      ? 'bg-[#14d9c5]/12 text-[#14d9c5]'
                      : 'hover:bg-[var(--bg-surface-elevated)]'
                  }`}
                >
                  <div className="truncate">
                    <div className="font-semibold truncate">{ws.name}</div>
                    <div className="text-[11px] text-[var(--text-muted)] truncate">{ws.industry}</div>
                  </div>
                </button>
              ))}
              <div className="border-t border-[var(--border-subtle)] mt-1 pt-1">
                <button
                  onClick={() => {
                    setWsOpen(false);
                    navigate('/settings');
                  }}
                  className="w-full text-left px-2.5 py-1.5 rounded-lg text-xs text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
                >
                  Manage workspaces...
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Center: Global search */}
      <div ref={searchRef} className="relative flex-1 max-w-md hidden sm:block">
        <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => query.trim() && setSearchOpen(true)}
          placeholder="Search campaigns, strategies, content, reports..."
          className="mm-input pl-9 py-1.5 text-xs"
        />
        {searchOpen && query.trim() && (
          <div className="absolute left-0 right-0 mt-2 mm-card shadow-2xl p-1.5 z-50 max-h-72 overflow-y-auto">
            {results.length === 0 ? (
              <div className="px-3 py-4 text-xs text-[var(--text-muted)] text-center">
                No matches found for &ldquo;{query}&rdquo;
              </div>
            ) : (
              results.map((r) => (
                <button
                  key={`${r.type}-${r.id}`}
                  onClick={() => {
                    navigate(r.route);
                    setSearchOpen(false);
                    setQuery('');
                  }}
                  className="w-full text-left px-3 py-2 rounded-lg hover:bg-[var(--bg-surface-elevated)] flex items-center justify-between gap-2 cursor-pointer"
                >
                  <div className="truncate">
                    <div className="text-xs font-medium truncate">{r.title}</div>
                    <div className="text-[11px] text-[var(--text-muted)] truncate">{r.subtitle}</div>
                  </div>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-[var(--bg-surface-elevated)] text-[#14d9c5] shrink-0">
                    {r.type}
                  </span>
                </button>
              ))
            )}
          </div>
        )}
      </div>

      {/* Right actions */}
      <div className="flex items-center gap-1.5">
        <button
          onClick={toggleTheme}
          aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
          title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
          className="p-2 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>

        <button
          onClick={() => setHelpOpen(true)}
          aria-label="Open Help Center"
          title="Help Center"
          className="p-2 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
        >
          <HelpCircle className="w-4 h-4" />
        </button>

        {/* Notifications */}
        <div className="relative">
          <button
            aria-label="Open notifications"
            onClick={() => {
              setNotifOpen((v) => !v);
              setWsOpen(false);
              setProfileOpen(false);
            }}
            className="relative p-2 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
          >
            <Bell className="w-4 h-4" />
            {unreadCount > 0 && (
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-[#14d9c5]" />
            )}
          </button>
          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 mm-card shadow-2xl z-50 overflow-hidden">
              <div className="px-4 py-3 border-b border-[var(--border-subtle)] flex items-center justify-between">
                <span className="text-xs font-semibold">Notifications ({unreadCount} unread)</span>
                {unreadCount > 0 && (
                  <button
                    onClick={markAllNotificationsRead}
                    className="text-[11px] text-[#14d9c5] hover:underline flex items-center gap-1 cursor-pointer"
                  >
                    <CheckCheck className="w-3.5 h-3.5" /> Mark read
                  </button>
                )}
              </div>
              <div className="max-h-80 overflow-y-auto divide-y divide-[var(--border-subtle)]">
                {notifications.length === 0 ? (
                  <div className="p-6 text-center text-xs text-[var(--text-muted)]">No notifications yet.</div>
                ) : (
                  notifications.slice(0, 12).map((n) => (
                    <div
                      key={n.id}
                      className={`px-4 py-3 text-xs ${n.is_read ? 'opacity-70' : 'bg-[#14d9c5]/[0.03]'}`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-0.5">
                        <span className="font-semibold text-[var(--text-primary)]">{n.title}</span>
                        <span className="text-[10px] text-[#8b5cf6] shrink-0">{n.category}</span>
                      </div>
                      <p className="text-[var(--text-muted)] leading-relaxed">{n.message}</p>
                      <div className="text-[10px] text-[var(--text-muted)] mt-1">{fmtDateTime(n.created_at)}</div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* Profile menu */}
        <div className="relative ml-1">
          <button
            onClick={() => {
              setProfileOpen((v) => !v);
              setWsOpen(false);
              setNotifOpen(false);
            }}
            className="flex items-center gap-2 pl-1 pr-2.5 py-1 rounded-full border border-[var(--border-subtle)] hover:border-[#14d9c5]/40 cursor-pointer"
          >
            <div className="w-7 h-7 rounded-full bg-gradient-to-br from-[#14d9c5] to-[#8b5cf6] flex items-center justify-center text-[#0b111c] font-bold text-xs">
              {user?.full_name?.charAt(0)?.toUpperCase() || 'M'}
            </div>
            <span className="hidden md:inline text-xs font-medium max-w-[120px] truncate">
              {user?.full_name}
            </span>
          </button>
          {profileOpen && (
            <div className="absolute right-0 mt-2 w-56 mm-card shadow-2xl p-1.5 z-50">
              <div className="px-3 py-2 border-b border-[var(--border-subtle)] mb-1">
                <div className="text-xs font-semibold truncate">{user?.full_name}</div>
                <div className="text-[11px] text-[var(--text-muted)] truncate">{user?.email}</div>
                <div className="text-[10px] text-[#14d9c5] mt-0.5">{user?.company_name} • {user?.role}</div>
              </div>
              <button
                onClick={() => {
                  setProfileOpen(false);
                  navigate('/settings');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
              >
                <UserIcon className="w-3.5 h-3.5" /> Account & Profile
              </button>
              <button
                onClick={() => {
                  setProfileOpen(false);
                  navigate('/settings');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
              >
                <Settings className="w-3.5 h-3.5" /> Workspace Settings
              </button>
              <button
                onClick={() => {
                  setProfileOpen(false);
                  logout();
                  navigate('/login');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-rose-400 hover:bg-rose-500/10 cursor-pointer mt-1"
              >
                <LogOut className="w-3.5 h-3.5" /> Sign Out
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Help Modal */}
      <Modal open={helpOpen} onClose={() => setHelpOpen(false)} title="MARKETMIND AI Help Center" subtitle="Quick guide to modules, AI engine modes, and data transparency">
        <div className="space-y-4 text-sm text-[var(--text-secondary)]">
          <div className="mm-card-elevated p-4">
            <h4 className="font-semibold text-[var(--text-primary)] mb-1">Data Transparency</h4>
            <p className="text-xs leading-relaxed">
              Simulated demo records are always labeled with an amber badge. No external Google Ads, Meta, or paid advertising accounts are connected.
              You can load or clear demo data anytime in <strong>Settings → Demo Data</strong>.
            </p>
          </div>
          <div className="mm-card-elevated p-4">
            <h4 className="font-semibold text-[var(--text-primary)] mb-1">AI Generation Modes</h4>
            <p className="text-xs leading-relaxed">
              Out of the box, MARKETMIND AI uses its input-driven <strong>Local Intelligence Engine</strong> so every strategy, copy asset, and multi-agent run works immediately without paid API keys.
              Connect an OpenAI, Gemini, or OpenAI-compatible API key inside <strong>Settings → Integrations</strong> to switch to Live LLM generation.
            </p>
          </div>
          <div className="mm-card-elevated p-4">
            <h4 className="font-semibold text-[var(--text-primary)] mb-1">Human-in-the-Loop Safety</h4>
            <p className="text-xs leading-relaxed">
              The AI Optimization Engine and Optimization Agent never modify ad budgets automatically. All proposals require explicit user approval.
            </p>
          </div>
        </div>
      </Modal>
    </header>
  );
}
