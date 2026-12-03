import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Activity,
  Layers,
  AlertTriangle,
  UploadCloud,
  Cpu,
  BarChart3,
  Lightbulb,
  Share2,
  FileText,
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const navItems = [
    { label: 'Overview', to: '/', icon: LayoutDashboard },
    { label: 'Live Monitor', to: '/monitor', icon: Activity },
    { label: 'Transactions', to: '/transactions', icon: Layers },
    { label: 'Alerts & Cases', to: '/alerts', icon: AlertTriangle },
    { label: 'Dataset Uploads', to: '/datasets', icon: UploadCloud },
    { label: 'Batch Jobs', to: '/jobs', icon: Cpu },
    { label: 'Model Evaluation', to: '/evaluation', icon: BarChart3 },
    { label: 'Explainability', to: '/explain', icon: Lightbulb },
    { label: 'Graph Explorer', to: '/graph', icon: Share2 },
    { label: 'Reports', to: '/reports', icon: FileText },
    { label: 'System Health', to: '/health', icon: ShieldCheck },
  ];

  return (
    <aside
      className={`fixed top-0 left-0 h-screen z-40 bg-slate-950/95 border-r border-slate-800/80 backdrop-blur-xl flex flex-col transition-all duration-300 ${
        collapsed ? 'w-20' : 'w-64'
      }`}
    >
      {/* Brand Header */}
      <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800/80">
        {!collapsed && (
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-cyan-600 to-blue-500 flex items-center justify-center shadow-lg shadow-cyan-500/20 text-white font-black text-sm">
              🛡️
            </div>
            <div className="truncate">
              <h1 className="text-sm font-bold text-slate-100 tracking-tight leading-none">FRAUD PLATFORM</h1>
              <span className="text-[10px] text-cyan-400 font-mono tracking-wider">ENTERPRISE v1.0</span>
            </div>
          </div>
        )}
        {collapsed && (
          <div className="w-10 h-10 rounded-lg bg-gradient-to-tr from-cyan-600 to-blue-500 flex items-center justify-center shadow-lg mx-auto text-lg">
            🛡️
          </div>
        )}
        <button
          onClick={onToggle}
          className="hidden md:flex p-1.5 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 transition-colors"
          title={collapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
        >
          {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
        </button>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1 custom-scrollbar">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium tracking-wide transition-all duration-150 ${
                  isActive
                    ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 shadow-sm'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                } ${collapsed ? 'justify-center px-0' : ''}`
              }
              title={collapsed ? item.label : undefined}
            >
              <Icon size={18} className="shrink-0" />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </NavLink>
          );
        })}
      </nav>

      {/* Footer Info */}
      <div className="p-3 border-t border-slate-800/80 text-[11px] text-slate-500 font-mono">
        {!collapsed ? (
          <div className="flex flex-col gap-1">
            <div className="flex items-center justify-between">
              <span>ENVIRONMENT</span>
              <span className="text-amber-400 bg-amber-950/60 px-1.5 py-0.5 rounded border border-amber-800/60 text-[9px] uppercase font-bold">
                SIMULATION
              </span>
            </div>
            <div className="text-[10px] text-slate-500 truncate">Models: calibrated_model</div>
          </div>
        ) : (
          <div className="text-center font-bold text-amber-400" title="SIMULATION ENVIRONMENT">
            SIM
          </div>
        )}
      </div>
    </aside>
  );
}
