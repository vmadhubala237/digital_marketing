import React, { useCallback, useEffect, useState } from 'react';
import {
  Bell,
  Building2,
  CreditCard,
  Database,
  Plug,
  Save,
  Settings as SettingsIcon,
  Shield,
  Trash2,
  User as UserIcon,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest, setRefreshToken, setToken } from '../lib/api';
import { DataBadge } from '../components/ui/DataBadge';
import { LoadingState } from '../components/ui/States';

const TABS = [
  { id: 'profile', label: 'Profile', icon: UserIcon },
  { id: 'workspace', label: 'Workspace', icon: Building2 },
  { id: 'team', label: 'Team', icon: Users },
  { id: 'integrations', label: 'Integrations', icon: Plug },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'security', label: 'Security', icon: Shield },
  { id: 'subscription', label: 'Subscription', icon: CreditCard },
  { id: 'data', label: 'Demo Data', icon: Database },
];

export function SettingsPage() {
  const { user, activeWorkspace, refreshSession, selectWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [tab, setTab] = useState('profile');
  const [settingsData, setSettingsData] = useState<any>(null);
  const [team, setTeam] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Profile
  const [fullName, setFullName] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [jobTitle, setJobTitle] = useState('');

  // Password
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');

  // Workspace
  const [wsForm, setWsForm] = useState({
    name: '', business_name: '', industry: '', description: '', website: '', currency: 'USD', timezone: 'UTC',
  });
  const [newWsName, setNewWsName] = useState('');

  // AI provider settings
  const [aiProvider, setAiProvider] = useState('none');
  const [aiModel, setAiModel] = useState('');
  const [aiApiKey, setAiApiKey] = useState('');
  const [aiBaseUrl, setAiBaseUrl] = useState('');

  // Team invite
  const [inviteName, setInviteName] = useState('');
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('Marketer');

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setCompanyName(user.company_name);
      setJobTitle(user.job_title);
    }
  }, [user]);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const [s, t] = await Promise.all([
        apiRequest(`/api/workspace/settings?workspace_id=${activeWorkspace.id}`),
        apiRequest(`/api/workspace/team?workspace_id=${activeWorkspace.id}`),
      ]);
      setSettingsData(s);
      setTeam(t);
      setWsForm({
        name: s.workspace.name,
        business_name: s.workspace.business_name,
        industry: s.workspace.industry,
        description: s.workspace.description,
        website: s.workspace.website,
        currency: s.workspace.currency,
        timezone: s.workspace.timezone,
      });
      setAiProvider(s.ai_provider || 'none');
      setAiModel(s.ai_model || '');
      setAiBaseUrl(s.ai_base_url || '');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/auth/profile', {
      method: 'PUT',
      body: JSON.stringify({ full_name: fullName, company_name: companyName, job_title: jobTitle }),
    });
    await refreshSession();
    showToast('Profile saved', 'success');
  };

  const savePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      showToast('Password must be at least 8 characters with a letter and a number.', 'error');
      return;
    }
    try {
      const res = await apiRequest<{ message: string; access_token?: string; refresh_token?: string }>('/api/auth/password', {
        method: 'PUT',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      if (res.access_token) setToken(res.access_token);
      if (res.refresh_token) setRefreshToken(res.refresh_token);
      setCurrentPassword('');
      setNewPassword('');
      showToast('Password updated and previous sessions revoked', 'success');
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const revokeAllSessions = async () => {
    try {
      await apiRequest('/api/auth/logout-all', { method: 'POST' });
      showToast('All active sessions revoked — please sign in again.', 'info');
      await refreshSession();
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const saveWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    await apiRequest(`/api/workspace/${activeWorkspace.id}`, {
      method: 'PUT',
      body: JSON.stringify(wsForm),
    });
    await refreshSession();
    showToast('Workspace updated', 'success');
  };

  const createWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    const ws = await apiRequest<any>('/api/workspace', {
      method: 'POST',
      body: JSON.stringify({
        name: newWsName.trim(),
        business_name: newWsName.trim(),
        industry: wsForm.industry || 'SaaS & Technology',
        load_demo_data: false,
      }),
    });
    setNewWsName('');
    await refreshSession();
    selectWorkspace(ws.id);
    showToast(`Created workspace "${ws.name}"`, 'success');
  };

  const saveSettings = async (patch: Record<string, any>, msg = 'Settings saved') => {
    if (!activeWorkspace) return;
    const res = await apiRequest(`/api/workspace/settings?workspace_id=${activeWorkspace.id}`, {
      method: 'PUT',
      body: JSON.stringify(patch),
    });
    setSettingsData(res);
    setAiApiKey('');
    showToast(msg, 'success');
  };

  const inviteMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    await apiRequest(`/api/workspace/team?workspace_id=${activeWorkspace.id}`, {
      method: 'POST',
      body: JSON.stringify({ name: inviteName, email: inviteEmail, role: inviteRole }),
    });
    setInviteName('');
    setInviteEmail('');
    showToast('Member added to team list (no invitation email is sent)', 'success');
    load();
  };

  const removeMember = async (id: number) => {
    if (!activeWorkspace) return;
    await apiRequest(`/api/workspace/team/${id}?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    showToast('Team member removed', 'info');
    load();
  };

  const handleLoadDemo = async () => {
    if (!activeWorkspace) return;
    await apiRequest(`/api/workspace/demo-data/load?workspace_id=${activeWorkspace.id}`, { method: 'POST' });
    await refreshSession();
    load();
    showToast('Simulated demo data loaded into workspace', 'success');
  };

  const handleClearDemo = async () => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Clear Simulated Demo Data',
      message: 'This will remove all records flagged as simulated demo data while keeping your own created records intact.',
      confirmLabel: 'Clear Demo Data',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/workspace/demo-data/clear?workspace_id=${activeWorkspace.id}`, { method: 'POST' });
    await refreshSession();
    load();
    showToast('Simulated demo data cleared', 'info');
  };

  if (loading && !settingsData) return <LoadingState message="Loading settings..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <SettingsIcon className="w-6 h-6 text-[#14d9c5]" /> Settings
        </h1>
        <p className="text-xs text-[var(--text-muted)] mt-1">Manage your profile, workspaces, team access, AI provider keys, notifications, and demo dataset controls.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-3 mm-card p-2 space-y-1 h-fit">
          {TABS.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-xs font-medium cursor-pointer transition-colors ${
                  tab === t.id
                    ? 'bg-[#14d9c5]/15 text-[#14d9c5] border border-[#14d9c5]/30'
                    : 'text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] border border-transparent'
                }`}
              >
                <Icon className="w-4 h-4" /> {t.label}
              </button>
            );
          })}
        </div>

        <div className="lg:col-span-9 space-y-4">
          {tab === 'profile' && (
            <form onSubmit={saveProfile} className="mm-card p-5 space-y-4 text-xs">
              <h2 className="text-sm font-semibold">Profile Management</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div><label className="mm-label">Full Name</label><input className="mm-input" value={fullName} onChange={(e) => setFullName(e.target.value)} /></div>
                <div><label className="mm-label">Email (login ID)</label><input className="mm-input opacity-70" disabled value={user?.email || ''} /></div>
                <div><label className="mm-label">Company Name</label><input className="mm-input" value={companyName} onChange={(e) => setCompanyName(e.target.value)} /></div>
                <div><label className="mm-label">Job Title</label><input className="mm-input" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} /></div>
              </div>
              <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold flex items-center gap-1.5 cursor-pointer">
                <Save className="w-3.5 h-3.5" /> Save Profile
              </button>
            </form>
          )}

          {tab === 'workspace' && (
            <div className="space-y-4">
              <form onSubmit={saveWorkspace} className="mm-card p-5 space-y-4 text-xs">
                <h2 className="text-sm font-semibold">Workspace Details</h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div><label className="mm-label">Workspace Name</label><input className="mm-input" value={wsForm.name} onChange={(e) => setWsForm({ ...wsForm, name: e.target.value })} /></div>
                  <div><label className="mm-label">Business Name</label><input className="mm-input" value={wsForm.business_name} onChange={(e) => setWsForm({ ...wsForm, business_name: e.target.value })} /></div>
                  <div><label className="mm-label">Industry</label><input className="mm-input" value={wsForm.industry} onChange={(e) => setWsForm({ ...wsForm, industry: e.target.value })} /></div>
                  <div><label className="mm-label">Website</label><input className="mm-input" value={wsForm.website} onChange={(e) => setWsForm({ ...wsForm, website: e.target.value })} /></div>
                  <div>
                    <label className="mm-label">Default Currency</label>
                    <select className="mm-input" value={wsForm.currency} onChange={(e) => setWsForm({ ...wsForm, currency: e.target.value })}>
                      <option>USD</option><option>EUR</option><option>GBP</option><option>INR</option><option>CAD</option><option>AUD</option>
                    </select>
                  </div>
                  <div><label className="mm-label">Time Zone</label><input className="mm-input" value={wsForm.timezone} onChange={(e) => setWsForm({ ...wsForm, timezone: e.target.value })} /></div>
                  <div className="sm:col-span-2"><label className="mm-label">Business Description</label><textarea rows={2} className="mm-input" value={wsForm.description} onChange={(e) => setWsForm({ ...wsForm, description: e.target.value })} /></div>
                </div>
                <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Save Workspace</button>
              </form>

              <form onSubmit={createWorkspace} className="mm-card p-5 flex flex-wrap items-end gap-3 text-xs">
                <div className="flex-1 min-w-[200px]">
                  <label className="mm-label">Create Additional Business Workspace</label>
                  <input className="mm-input" placeholder="e.g., Europe Launch Brand" value={newWsName} onChange={(e) => setNewWsName(e.target.value)} />
                </div>
                <button type="submit" className="px-4 py-2 rounded-lg bg-[#8b5cf6] text-white font-semibold cursor-pointer">Create Workspace</button>
              </form>
            </div>
          )}

          {tab === 'team' && (
            <div className="space-y-4">
              <form onSubmit={inviteMember} className="mm-card p-5 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end text-xs">
                <div><label className="mm-label">Name</label><input required className="mm-input" value={inviteName} onChange={(e) => setInviteName(e.target.value)} /></div>
                <div><label className="mm-label">Email</label><input required type="email" className="mm-input" value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} /></div>
                <div>
                  <label className="mm-label">Role</label>
                  <select className="mm-input" value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
                    <option>Admin</option><option>Manager</option><option>Marketer</option><option>Analyst</option><option>Viewer</option>
                  </select>
                </div>
                <button type="submit" className="py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Invite Member</button>
              </form>
              <div className="mm-card divide-y divide-[var(--border-subtle)] text-xs">
                {team.map((m) => (
                  <div key={m.id} className="p-4 flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold">{m.name} <span className="text-[10px] text-[#14d9c5] ml-1">{m.role}</span></div>
                      <div className="text-[var(--text-muted)]">{m.email} • {m.status}</div>
                    </div>
                    {m.email !== user?.email && (
                      <button onClick={() => removeMember(m.id)} className="text-rose-400 hover:bg-rose-500/10 p-1.5 rounded cursor-pointer"><Trash2 className="w-3.5 h-3.5" /></button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === 'integrations' && (
            <div className="space-y-4">
              <div className="mm-card p-5 space-y-4 text-xs">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold">AI Provider Configuration</h2>
                  <DataBadge type={settingsData?.effective_mode?.startsWith('live_llm') ? 'live_llm' : 'local_engine'} />
                </div>
                <p className="text-[var(--text-muted)]">
                  Keys are stored locally in your backend database and never returned in plaintext. Leave as <strong>Local Intelligence Engine</strong> to operate with zero paid API keys.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="mm-label">Provider</label>
                    <select className="mm-input" value={aiProvider} onChange={(e) => setAiProvider(e.target.value)}>
                      <option value="none">None (Local Intelligence Engine)</option>
                      <option value="openai">OpenAI</option>
                      <option value="gemini">Google Gemini</option>
                      <option value="openai_compatible">OpenAI-Compatible Endpoint</option>
                    </select>
                  </div>
                  <div><label className="mm-label">Model Name</label><input className="mm-input" placeholder="gpt-4o-mini or gemini-2.0-flash" value={aiModel} onChange={(e) => setAiModel(e.target.value)} /></div>
                  <div><label className="mm-label">API Key {settingsData?.ai_key_configured ? `(Configured ${settingsData?.ai_key_hint || ''} • leave blank to keep)` : ''}</label><input type="password" className="mm-input" placeholder="sk-..." value={aiApiKey} onChange={(e) => setAiApiKey(e.target.value)} /></div>
                  <div><label className="mm-label">Base URL (optional)</label><input className="mm-input" placeholder="https://api.openai.com/v1" value={aiBaseUrl} onChange={(e) => setAiBaseUrl(e.target.value)} /></div>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => saveSettings({ ai_provider: aiProvider, ai_model: aiModel, ai_api_key: aiApiKey, ai_base_url: aiBaseUrl }, 'AI provider settings updated')}
                    className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer"
                  >
                    Save AI Configuration
                  </button>
                  {settingsData?.ai_key_configured && (
                    <button
                      onClick={() => saveSettings({ ai_provider: 'none', clear_api_key: true }, 'API key cleared; reverted to Local Engine')}
                      className="px-4 py-2 rounded-lg border border-rose-500/30 text-rose-400 cursor-pointer"
                    >
                      Clear Key
                    </button>
                  )}
                </div>
              </div>

              <div className="mm-card p-5 space-y-3 text-xs">
                <h2 className="text-sm font-semibold">Connection Status (Honest Live Status)</h2>
                {(settingsData?.integrations || []).map((ig: any) => (
                  <div key={ig.id} className="mm-card-elevated p-3.5 flex items-center justify-between gap-3">
                    <div>
                      <div className="font-semibold">{ig.name}</div>
                      <div className="text-[var(--text-muted)]">{ig.category}</div>
                    </div>
                    <span className={`px-2.5 py-1 rounded-full text-[10px] font-medium border ${ig.connected ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30' : 'bg-slate-500/15 text-slate-400 border-slate-500/30'}`}>
                      {ig.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === 'notifications' && (
            <div className="mm-card p-5 space-y-3 text-xs">
              <h2 className="text-sm font-semibold">Notification Preferences</h2>
              {[
                ['notify_campaigns', 'Campaign lifecycle notifications'],
                ['notify_ai_tasks', 'AI agent & strategy task completions'],
                ['notify_performance', 'Performance threshold alerts (CTR / ROAS)'],
                ['notify_account', 'Account & security notifications'],
              ].map(([key, label]) => (
                <label key={key} className="flex items-center justify-between p-3 mm-card-elevated cursor-pointer">
                  <span>{label}</span>
                  <input
                    type="checkbox"
                    checked={Boolean(settingsData?.[key])}
                    onChange={(e) => saveSettings({ [key]: e.target.checked })}
                    className="accent-[#14d9c5] w-4 h-4"
                  />
                </label>
              ))}
            </div>
          )}

          {tab === 'security' && (
            <div className="space-y-4">
              <form onSubmit={savePassword} className="mm-card p-5 space-y-4 text-xs">
                <h2 className="text-sm font-semibold">Security & Password Management</h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-xl">
                  <div><label className="mm-label">Current Password</label><input type="password" required className="mm-input" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} /></div>
                  <div><label className="mm-label">New Password (min 8 chars, letter + number)</label><input type="password" required className="mm-input" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} /></div>
                </div>
                <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Update Password</button>
              </form>
              <div className="mm-card p-5 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div>
                  <h3 className="text-sm font-semibold">Active Session Revocation</h3>
                  <p className="text-[var(--text-muted)] mt-0.5">Immediately revoke all active JWT and refresh-token sessions across devices.</p>
                </div>
                <button type="button" onClick={revokeAllSessions} className="px-4 py-2 rounded-lg border border-rose-500/40 text-rose-400 hover:bg-rose-500/10 font-semibold cursor-pointer">
                  Revoke All Sessions
                </button>
              </div>
            </div>
          )}

          {tab === 'subscription' && (
            <div className="mm-card p-5 space-y-4 text-xs">
              <h2 className="text-sm font-semibold">Plan & AI Usage</h2>
              <div className="mm-card-elevated p-4 flex items-center justify-between">
                <div>
                  <div className="text-base font-bold text-[#14d9c5]">{activeWorkspace?.plan || 'Growth Pro'}</div>
                  <div className="text-[var(--text-muted)]">Local development edition — no billing connected</div>
                </div>
                <span className="px-3 py-1 rounded-full bg-[#8b5cf6]/15 text-[#c4b5fd] border border-[#8b5cf6]/30">Active</span>
              </div>
              <div>
                <div className="flex justify-between mb-1">
                  <span>Workspace AI Operation Credits</span>
                  <span className="font-semibold">{settingsData?.ai_credits_used ?? 0} / {settingsData?.ai_credits_limit ?? 5000}</span>
                </div>
                <div className="h-2 rounded-full bg-slate-700/40 overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-[#14d9c5] to-[#8b5cf6]"
                    style={{ width: `${Math.min(100, ((settingsData?.ai_credits_used ?? 0) / (settingsData?.ai_credits_limit || 5000)) * 100)}%` }}
                  />
                </div>
              </div>
            </div>
          )}

          {tab === 'data' && (
            <div className="mm-card p-5 space-y-4 text-xs">
              <h2 className="text-sm font-semibold">Simulated Demo Data Controls</h2>
              <p className="text-[var(--text-secondary)] leading-relaxed">
                Load realistic simulated demo campaigns, audiences, competitors, strategies, content, and calendar items to explore every feature — or clear all demo records cleanly with one click. Records you create manually are preserved.
              </p>
              <div className="flex flex-wrap gap-3">
                <button onClick={handleLoadDemo} className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">
                  Load Simulated Demo Data
                </button>
                <button onClick={handleClearDemo} className="px-4 py-2 rounded-lg border border-rose-500/40 text-rose-400 hover:bg-rose-500/10 font-semibold cursor-pointer">
                  Clear Demo Data
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
