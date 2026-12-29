import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Sparkles,
  Megaphone,
  PenTool,
  CalendarDays,
  Users,
  Swords,
  BarChart3,
  Zap,
  Bot,
  FileText,
  FileSpreadsheet,
  Settings,
  ChevronLeft,
  ChevronRight,
  X,
} from 'lucide-react';

export const NAV_ITEMS = [
  { to: '/', label: 'Overview Dashboard', short: 'Overview', icon: LayoutDashboard, group: 'Main' },
  { to: '/studio', label: 'AI Marketing Studio', short: 'Strategy AI', icon: Sparkles, group: 'Workspace' },
  { to: '/campaigns', label: 'Campaign Manager', short: 'Campaigns', icon: Megaphone, group: 'Workspace' },
  { to: '/campaign-optimization', label: 'Ad Report Analyzer', short: 'Report CSV', icon: FileSpreadsheet, group: 'Workspace' },
  { to: '/content', label: 'AI Content Studio', short: 'Content AI', icon: PenTool, group: 'Workspace' },
  { to: '/calendar', label: 'Content Calendar', short: 'Calendar', icon: CalendarDays, group: 'Workspace' },
  { to: '/audience', label: 'Audience Intelligence', short: 'Audience', icon: Users, group: 'Intelligence' },
  { to: '/competitors', label: 'Competitor Research', short: 'Competitors', icon: Swords, group: 'Intelligence' },
  { to: '/analytics', label: 'Marketing Analytics', short: 'Analytics', icon: BarChart3, group: 'Intelligence' },
  { to: '/optimization', label: 'AI Optimization Engine', short: 'Optimization', icon: Zap, group: 'AI Command' },
  { to: '/agents', label: 'AI Agent Command Center', short: 'Agent Center', icon: Bot, group: 'AI Command' },
  { to: '/reports', label: 'Reports', short: 'Reports', icon: FileText, group: 'System' },
  { to: '/settings', label: 'Settings', short: 'Settings', icon: Settings, group: 'System' },
];

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({ collapsed, onToggleCollapse, mobileOpen, onCloseMobile }: SidebarProps) {
  const groups = ['Main', 'Workspace', 'Intelligence', 'AI Command', 'System'];

  const content = (
    <div className="flex flex-col h-full bg-[var(--sidebar-bg)] border-r border-[var(--sidebar-border)] text-slate-300">
      <div className="h-16 px-4 flex items-center justify-between border-b border-[var(--sidebar-border)] shrink-0">
        {!collapsed && (
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-8 h-8 rounded-lg bg-[#14d9c5]/15 border border-[#14d9c5]/40 flex items-center justify-center text-[#14d9c5] shrink-0">
              <Sparkles className="w-4 h-4" />
            </div>
            <div className="truncate">
              <div className="text-sm font-bold tracking-tight text-white leading-tight">MARKETMIND AI</div>
              <div className="text-[10px] text-[#14d9c5] truncate">Autonomous Intelligence</div>
            </div>
          </div>
        )}
        {collapsed && (
          <div className="mx-auto w-8 h-8 rounded-lg bg-[#14d9c5]/15 border border-[#14d9c5]/40 flex items-center justify-center text-[#14d9c5]">
            <Sparkles className="w-4 h-4" />
          </div>
        )}
        <button
          onClick={onCloseMobile}
          className="lg:hidden p-1 text-slate-400 hover:text-white cursor-pointer"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
        {groups.map((group) => {
          const items = NAV_ITEMS.filter((n) => n.group === group);
          return (
            <div key={group}>
              {!collapsed && (
                <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  {group}
                </div>
              )}
              <div className="space-y-0.5">
                {items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      onClick={onCloseMobile}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) =>
                        `flex items-center gap-3 px-2.5 py-2 rounded-lg text-[13px] font-medium transition-colors ${
                          isActive
                            ? 'bg-[#14d9c5]/15 text-[#14d9c5] border border-[#14d9c5]/25'
                            : 'text-slate-400 hover:text-white hover:bg-slate-800/70 border border-transparent'
                        } ${collapsed ? 'justify-center' : ''}`
                      }
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="hidden lg:flex p-3 border-t border-[var(--sidebar-border)] justify-end">
        <button
          onClick={onToggleCollapse}
          className="w-full flex items-center justify-center gap-2 py-1.5 px-2 rounded-lg text-xs text-slate-400 hover:text-white hover:bg-slate-800/70 cursor-pointer"
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <><ChevronLeft className="w-4 h-4" /><span>Collapse</span></>}
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        className={`hidden lg:block fixed top-0 left-0 h-screen z-40 transition-all duration-200 ${
          collapsed ? 'w-[68px]' : 'w-[252px]'
        }`}
      >
        {content}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/60" onClick={onCloseMobile} />
          <div className="relative w-[264px] max-w-[82vw] h-full z-10">{content}</div>
        </div>
      )}
    </>
  );
}
