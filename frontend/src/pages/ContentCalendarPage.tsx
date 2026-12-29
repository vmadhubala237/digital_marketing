import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ChevronLeft, ChevronRight, Plus, Trash2, Info } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../lib/api';
import { PLATFORM_COLORS, PLATFORMS } from '../lib/format';
import { CalendarEvent, Campaign } from '../types';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';

type ViewMode = 'month' | 'week' | 'day';

export function ContentCalendarPage() {
  const { activeWorkspace } = useAuth();
  const { showToast, confirmAction } = useToast();

  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [view, setView] = useState<ViewMode>('month');
  const [cursor, setCursor] = useState(new Date());
  const [platformFilter, setPlatformFilter] = useState('All');
  const [campaignFilter, setCampaignFilter] = useState('');
  const [draggedId, setDraggedId] = useState<number | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<CalendarEvent | null>(null);
  const [form, setForm] = useState({
    title: '',
    platform: 'Instagram',
    content_type: 'Post',
    description: '',
    date: new Date().toISOString().slice(0, 10),
    time: '10:00',
    status: 'Scheduled',
    campaign_id: '',
  });

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const params = new URLSearchParams({ workspace_id: String(activeWorkspace.id) });
    if (platformFilter !== 'All') params.set('platform', platformFilter);
    if (campaignFilter) params.set('campaign_id', campaignFilter);
    const [evs, camps] = await Promise.all([
      apiRequest<CalendarEvent[]>(`/api/calendar?${params.toString()}`),
      apiRequest<Campaign[]>(`/api/campaigns?workspace_id=${activeWorkspace.id}`),
    ]);
    setEvents(evs);
    setCampaigns(camps);
  }, [activeWorkspace, platformFilter, campaignFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const monthDays = useMemo(() => {
    const year = cursor.getFullYear();
    const month = cursor.getMonth();
    const first = new Date(year, month, 1);
    const startOffset = first.getDay();
    const gridStart = new Date(year, month, 1 - startOffset);
    return Array.from({ length: 35 }, (_, i) => {
      const d = new Date(gridStart);
      d.setDate(gridStart.getDate() + i);
      return d;
    });
  }, [cursor]);

  const weekDays = useMemo(() => {
    const d = new Date(cursor);
    d.setDate(cursor.getDate() - cursor.getDay());
    return Array.from({ length: 7 }, (_, i) => {
      const x = new Date(d);
      x.setDate(d.getDate() + i);
      return x;
    });
  }, [cursor]);

  const isoDate = (d: Date) => d.toISOString().slice(0, 10);

  const openCreate = (dateStr?: string) => {
    setEditing(null);
    setForm({
      title: '',
      platform: 'Instagram',
      content_type: 'Post',
      description: '',
      date: dateStr || isoDate(cursor),
      time: '10:00',
      status: 'Scheduled',
      campaign_id: '',
    });
    setModalOpen(true);
  };

  const openEdit = (ev: CalendarEvent) => {
    const [dt, tm] = ev.scheduled_at.split('T');
    setEditing(ev);
    setForm({
      title: ev.title,
      platform: ev.platform,
      content_type: ev.content_type,
      description: ev.description,
      date: dt || isoDate(cursor),
      time: (tm || '10:00').slice(0, 5),
      status: ev.status,
      campaign_id: ev.campaign_id ? String(ev.campaign_id) : '',
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    const body = {
      title: form.title,
      platform: form.platform,
      content_type: form.content_type,
      description: form.description,
      scheduled_at: `${form.date}T${form.time}`,
      status: form.status,
      campaign_id: form.campaign_id ? Number(form.campaign_id) : null,
    };
    if (editing) {
      await apiRequest(`/api/calendar/${editing.id}?workspace_id=${activeWorkspace.id}`, {
        method: 'PUT',
        body: JSON.stringify(body),
      });
      showToast('Scheduled item updated', 'success');
    } else {
      await apiRequest(`/api/calendar?workspace_id=${activeWorkspace.id}`, {
        method: 'POST',
        body: JSON.stringify(body),
      });
      showToast('Scheduled item added', 'success');
    }
    setModalOpen(false);
    load();
  };

  const handleDelete = async (id: number) => {
    if (!activeWorkspace) return;
    const ok = await confirmAction({
      title: 'Delete Scheduled Item',
      message: 'Remove this item from the content calendar?',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    await apiRequest(`/api/calendar/${id}?workspace_id=${activeWorkspace.id}`, { method: 'DELETE' });
    setModalOpen(false);
    showToast('Deleted calendar item', 'info');
    load();
  };

  const handleDropOnDate = async (targetDate: string) => {
    if (!draggedId || !activeWorkspace) return;
    const ev = events.find((x) => x.id === draggedId);
    setDraggedId(null);
    if (!ev) return;
    const tm = ev.scheduled_at.split('T')[1] || '10:00';
    await apiRequest(`/api/calendar/${ev.id}?workspace_id=${activeWorkspace.id}`, {
      method: 'PUT',
      body: JSON.stringify({ scheduled_at: `${targetDate}T${tm}` }),
    });
    showToast(`Rescheduled "${ev.title}" to ${targetDate}`, 'success');
    load();
  };

  const moveCursor = (dir: number) => {
    const d = new Date(cursor);
    if (view === 'month') d.setMonth(d.getMonth() + dir);
    else if (view === 'week') d.setDate(d.getDate() + dir * 7);
    else d.setDate(d.getDate() + dir);
    setCursor(d);
  };

  const eventsOn = (dStr: string) => events.filter((e) => e.scheduled_at.startsWith(dStr));

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Content Calendar</h1>
          <p className="text-xs text-[var(--text-muted)] mt-1 flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            Local scheduling planner only — drag and drop posts to reschedule. No external social accounts are connected for auto-publishing.
          </p>
        </div>
        <button onClick={() => openCreate()} className="px-4 py-2 rounded-xl text-xs font-semibold bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] flex items-center gap-1.5 cursor-pointer">
          <Plus className="w-4 h-4" /> Schedule Content
        </button>
      </div>

      {/* Controls */}
      <div className="mm-card p-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button onClick={() => moveCursor(-1)} className="p-1.5 rounded-lg border border-[var(--border-subtle)] cursor-pointer"><ChevronLeft className="w-4 h-4" /></button>
          <span className="text-sm font-semibold min-w-[150px] text-center">
            {view === 'month'
              ? cursor.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
              : view === 'week'
              ? `Week of ${weekDays[0].toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}`
              : cursor.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })}
          </span>
          <button onClick={() => moveCursor(1)} className="p-1.5 rounded-lg border border-[var(--border-subtle)] cursor-pointer"><ChevronRight className="w-4 h-4" /></button>
          <button onClick={() => setCursor(new Date())} className="px-2.5 py-1 rounded-lg text-xs border border-[var(--border-subtle)] cursor-pointer">Today</button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)} className="mm-input py-1.5 text-xs w-auto">
            <option value="All">All Platforms</option>
            {PLATFORMS.map((p) => <option key={p}>{p}</option>)}
          </select>
          <select value={campaignFilter} onChange={(e) => setCampaignFilter(e.target.value)} className="mm-input py-1.5 text-xs w-auto max-w-[180px]">
            <option value="">All Campaigns</option>
            {campaigns.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <div className="flex rounded-lg border border-[var(--border-subtle)] overflow-hidden">
            {(['month', 'week', 'day'] as ViewMode[]).map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                className={`px-3 py-1.5 text-xs capitalize cursor-pointer ${
                  view === v ? 'bg-[#14d9c5] text-[#0b111c] font-semibold' : 'text-[var(--text-muted)]'
                }`}
              >
                {v}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Month View */}
      {view === 'month' && (
        <div className="mm-card overflow-hidden">
          <div className="grid grid-cols-7 bg-[var(--bg-surface-elevated)] border-b border-[var(--border-subtle)]">
            {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((d) => (
              <div key={d} className="p-2.5 text-center text-[11px] font-semibold text-[var(--text-muted)]">{d}</div>
            ))}
          </div>
          <div className="grid grid-cols-7 divide-x divide-y divide-[var(--border-subtle)]">
            {monthDays.map((d) => {
              const dStr = isoDate(d);
              const dayEvents = eventsOn(dStr);
              const inMonth = d.getMonth() === cursor.getMonth();
              const isToday = dStr === isoDate(new Date());
              return (
                <div
                  key={dStr}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => handleDropOnDate(dStr)}
                  onDoubleClick={() => openCreate(dStr)}
                  className={`min-h-[110px] p-1.5 space-y-1 transition-colors ${
                    inMonth ? '' : 'opacity-40 bg-[var(--bg-canvas)]/40'
                  } ${isToday ? 'ring-1 ring-inset ring-[#14d9c5]/50' : ''}`}
                >
                  <div className="flex items-center justify-between px-1">
                    <span className={`text-[11px] font-semibold ${isToday ? 'text-[#14d9c5]' : 'text-[var(--text-muted)]'}`}>
                      {d.getDate()}
                    </span>
                    <button onClick={() => openCreate(dStr)} className="text-[10px] text-[var(--text-muted)] hover:text-[#14d9c5] cursor-pointer">+</button>
                  </div>
                  {dayEvents.map((ev) => (
                    <div
                      key={ev.id}
                      draggable
                      onDragStart={() => setDraggedId(ev.id)}
                      onClick={() => openEdit(ev)}
                      style={{ borderLeftColor: PLATFORM_COLORS[ev.platform] || '#14D9C5' }}
                      className="px-1.5 py-1 rounded bg-[var(--bg-surface-elevated)] border border-[var(--border-subtle)] border-l-2 text-[10px] cursor-grab hover:border-[#14d9c5]/50 truncate"
                      title={`${ev.title} (${ev.platform} - ${ev.status})`}
                    >
                      <span className="font-medium">{ev.title}</span>
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Week View */}
      {view === 'week' && (
        <div className="grid grid-cols-1 md:grid-cols-7 gap-3">
          {weekDays.map((d) => {
            const dStr = isoDate(d);
            const list = eventsOn(dStr);
            return (
              <div
                key={dStr}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => handleDropOnDate(dStr)}
                className="mm-card p-3 space-y-2 min-h-[240px]"
              >
                <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-2">
                  <span className="text-xs font-semibold">
                    {d.toLocaleDateString('en-US', { weekday: 'short', day: 'numeric' })}
                  </span>
                  <button onClick={() => openCreate(dStr)} className="text-xs text-[#14d9c5] cursor-pointer">+</button>
                </div>
                {list.map((ev) => (
                  <div
                    key={ev.id}
                    draggable
                    onDragStart={() => setDraggedId(ev.id)}
                    onClick={() => openEdit(ev)}
                    className="mm-card-elevated p-2.5 text-xs space-y-1 cursor-grab"
                  >
                    <div className="font-semibold truncate">{ev.title}</div>
                    <div className="text-[10px] text-[var(--text-muted)]">{ev.platform} • {ev.scheduled_at.split('T')[1]?.slice(0, 5)}</div>
                    <StatusBadge label={ev.status} />
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      )}

      {/* Day View */}
      {view === 'day' && (
        <div className="mm-card p-5 space-y-3">
          <div className="flex justify-between items-center">
            <h3 className="text-sm font-semibold">Scheduled Items for {isoDate(cursor)}</h3>
            <button onClick={() => openCreate(isoDate(cursor))} className="px-3 py-1.5 rounded-lg text-xs bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">
              + Add Item
            </button>
          </div>
          {eventsOn(isoDate(cursor)).length === 0 ? (
            <p className="text-xs text-[var(--text-muted)] py-6 text-center">No content scheduled for this day.</p>
          ) : (
            eventsOn(isoDate(cursor)).map((ev) => (
              <div key={ev.id} onClick={() => openEdit(ev)} className="mm-card-elevated p-4 flex items-start justify-between gap-3 cursor-pointer hover:border-[#14d9c5]/50">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm">{ev.title}</span>
                    <StatusBadge label={ev.status} />
                  </div>
                  <div className="text-xs text-[var(--text-muted)] mt-1">{ev.platform} • {ev.content_type} • {ev.scheduled_at.split('T')[1]?.slice(0, 5)}</div>
                  <p className="text-xs text-[var(--text-secondary)] mt-2">{ev.description}</p>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Scheduled Content' : 'Schedule New Content'}>
        <form onSubmit={handleSave} className="space-y-3 text-xs">
          <div>
            <label className="mm-label">Title</label>
            <input required className="mm-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mm-label">Platform</label>
              <select className="mm-input" value={form.platform} onChange={(e) => setForm({ ...form, platform: e.target.value })}>
                {PLATFORMS.map((p) => <option key={p}>{p}</option>)}
              </select>
            </div>
            <div>
              <label className="mm-label">Content Type</label>
              <input className="mm-input" value={form.content_type} onChange={(e) => setForm({ ...form, content_type: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Date</label>
              <input type="date" required className="mm-input" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Time</label>
              <input type="time" required className="mm-input" value={form.time} onChange={(e) => setForm({ ...form, time: e.target.value })} />
            </div>
            <div>
              <label className="mm-label">Status</label>
              <select className="mm-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option>Draft</option>
                <option>Scheduled</option>
                <option>Failed</option>
              </select>
            </div>
            <div>
              <label className="mm-label">Linked Campaign (optional)</label>
              <select className="mm-input" value={form.campaign_id} onChange={(e) => setForm({ ...form, campaign_id: e.target.value })}>
                <option value="">None</option>
                {campaigns.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="mm-label">Description / Preview</label>
            <textarea rows={3} className="mm-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="flex justify-between pt-3 border-t border-[var(--border-subtle)]">
            {editing ? (
              <button type="button" onClick={() => handleDelete(editing.id)} className="px-3 py-2 rounded-lg text-rose-400 border border-rose-500/30 flex items-center gap-1 cursor-pointer">
                <Trash2 className="w-3.5 h-3.5" /> Delete
              </button>
            ) : <span />}
            <div className="flex gap-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-[var(--border-subtle)] cursor-pointer">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-[#14d9c5] text-[#0b111c] font-semibold cursor-pointer">Save</button>
            </div>
          </div>
        </form>
      </Modal>
    </div>
  );
}
