import React from 'react';

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  trend?: {
    value: string;
    isPositive?: boolean;
  };
  variant?: 'default' | 'danger' | 'warning' | 'success' | 'info';
  className?: string;
}

export function MetricCard({
  title,
  value,
  subtitle,
  icon,
  trend,
  variant = 'default',
  className = '',
}: MetricCardProps) {
  const borderVariants = {
    default: 'border-slate-800/80 bg-slate-900/60',
    danger: 'border-rose-900/50 bg-rose-950/20',
    warning: 'border-amber-900/50 bg-amber-950/20',
    success: 'border-emerald-900/50 bg-emerald-950/20',
    info: 'border-cyan-900/50 bg-cyan-950/20',
  };

  const valueColors = {
    default: 'text-slate-100',
    danger: 'text-rose-400',
    warning: 'text-amber-400',
    success: 'text-emerald-400',
    info: 'text-cyan-400',
  };

  return (
    <div
      className={`rounded-xl border p-5 backdrop-blur-md shadow-lg transition-all duration-200 hover:border-slate-700 ${borderVariants[variant]} ${className}`}
    >
      <div className="flex items-center justify-between text-slate-400 text-xs font-semibold uppercase tracking-wider mb-2">
        <span>{title}</span>
        {icon && <div className="text-slate-400 opacity-80">{icon}</div>}
      </div>

      <div className={`text-2xl md:text-3xl font-bold tracking-tight font-mono ${valueColors[variant]}`}>
        {value}
      </div>

      {(subtitle || trend) && (
        <div className="mt-2 flex items-center gap-2 text-xs text-slate-400">
          {trend && (
            <span
              className={`font-medium ${
                trend.isPositive ? 'text-emerald-400' : 'text-rose-400'
              }`}
            >
              {trend.value}
            </span>
          )}
          {subtitle && <span>{subtitle}</span>}
        </div>
      )}
    </div>
  );
}
