import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import { NAV_ITEMS, Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { GlobalAssistant } from '../assistant/GlobalAssistant';

export function AppShell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const currentNav = NAV_ITEMS.find((n) =>
    n.to === '/' ? location.pathname === '/' : location.pathname.startsWith(n.to)
  );
  const isDetail = location.pathname.startsWith('/campaigns/') && location.pathname.length > 11;

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((v) => !v)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className={`transition-all duration-200 ${collapsed ? 'lg:pl-[68px]' : 'lg:pl-[252px]'}`}>
        <TopBar onOpenMobileMenu={() => setMobileOpen(true)} />

        <main className="p-4 sm:p-6 max-w-[1600px] mx-auto">
          {/* Breadcrumbs */}
          <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)] mb-4">
            <Link to="/" className="hover:text-[#14d9c5]">
              MARKETMIND AI
            </Link>
            {currentNav && (
              <>
                <ChevronRight className="w-3 h-3" />
                <Link
                  to={currentNav.to}
                  className={isDetail ? 'hover:text-[#14d9c5]' : 'text-[var(--text-primary)] font-medium'}
                >
                  {currentNav.label}
                </Link>
              </>
            )}
            {isDetail && (
              <>
                <ChevronRight className="w-3 h-3" />
                <span className="text-[var(--text-primary)] font-medium">Campaign Details</span>
              </>
            )}
          </div>

          {children}
        </main>
      </div>

      <GlobalAssistant />
    </div>
  );
}
