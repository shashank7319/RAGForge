import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Database,
  FileText,
  MessageSquare,
  BarChart3,
  KeyRound,
  Users,
  Layers,
  Sparkles,
  ShieldCheck,
} from 'lucide-react';

export function Sidebar({ mobileOpen = false, setMobileOpen = () => {} }) {
  const navigation = [
    {
      name: 'Overview',
      to: '/dashboard',
      icon: LayoutDashboard,
      badge: null,
    },
    {
      name: 'Knowledge Bases',
      to: '/knowledge-bases',
      icon: Database,
      badge: 'Live',
    },
    {
      name: 'Documents',
      to: '/documents',
      icon: FileText,
      badge: 'Phase 4',
      badgeColor: 'bg-slate-100 text-slate-600',
    },
    {
      name: 'Chat & Query',
      to: '/chat',
      icon: MessageSquare,
      badge: 'Phase 5',
      badgeColor: 'bg-slate-100 text-slate-600',
    },
    {
      name: 'Analytics',
      to: '/analytics',
      icon: BarChart3,
      badge: 'Phase 8',
      badgeColor: 'bg-slate-100 text-slate-600',
    },
    {
      name: 'API Keys',
      to: '/api-keys',
      icon: KeyRound,
      badge: 'Phase 7',
      badgeColor: 'bg-slate-100 text-slate-600',
    },
    {
      name: 'TenderLens',
      to: '/tenderlens',
      icon: ShieldCheck,
      badge: 'Phase 9',
      badgeColor: 'bg-indigo-100 text-indigo-700',
    },
    {
      name: 'Team & Settings',
      to: '/settings',
      icon: Users,
      badge: null,
    },
  ];

  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar container */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col bg-slate-900 text-slate-300 transition-transform duration-200 ease-in-out lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-0 max-lg:-translate-x-full'
        }`}
      >
        {/* Brand */}
        <div className="flex h-16 items-center gap-3 border-b border-slate-800/80 px-6">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-md shadow-indigo-500/20">
            <Layers className="h-5 w-5" />
          </div>
          <div>
            <span className="text-base font-bold text-white tracking-tight">RAGForge</span>
            <span className="ml-1.5 rounded bg-indigo-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-400">
              v0.1
            </span>
          </div>
        </div>

        {/* Navigation list */}
        <nav className="flex-1 space-y-1.5 overflow-y-auto px-3 py-4">
          <div className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </div>
          {navigation.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.name}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
                  }`
                }
              >
                <div className="flex items-center gap-3">
                  <Icon className="h-4 w-4" />
                  <span>{item.name}</span>
                </div>
                {item.badge && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      item.badgeColor || 'bg-emerald-500/20 text-emerald-300'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* TenderLens Highlight Card */}
        <div className="p-4 border-t border-slate-800/80">
          <div className="rounded-lg bg-slate-800/70 p-3 border border-slate-700/50">
            <div className="flex items-center gap-2 mb-1 text-xs font-semibold text-amber-300">
              <Sparkles className="h-3.5 w-3.5" />
              <span>TenderLens Engine</span>
            </div>
            <p className="text-[11px] text-slate-300 leading-relaxed">
              Specialized tender intelligence & bid-readiness engine scheduled for Phase 9.
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}

export default Sidebar;

