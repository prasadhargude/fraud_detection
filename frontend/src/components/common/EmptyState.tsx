import React from 'react';
import { Inbox } from 'lucide-react';

interface EmptyStateProps {
  title?: string;
  description?: string;
  icon?: React.ReactNode;
  action?: {
    label: string;
    onClick: () => void;
  };
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
}

export function EmptyState({
  title = 'No records found',
  description = 'Try adjusting your filters or triggering a new simulation replay.',
  icon = <Inbox size={40} className="text-slate-600" />,
  action,
  actionLabel,
  onAction,
  className = '',
}: EmptyStateProps) {
  const btnLabel = action?.label || actionLabel;
  const btnClick = action?.onClick || onAction;

  return (
    <div className={`flex flex-col items-center justify-center p-12 text-center border border-dashed border-slate-800 rounded-xl bg-slate-900/30 ${className}`}>
      <div className="mb-4">{icon}</div>
      <h3 className="text-base font-semibold text-slate-200">{title}</h3>
      <p className="mt-1 text-sm text-slate-400 max-w-sm">{description}</p>
      {btnLabel && btnClick && (
        <button
          onClick={btnClick}
          className="mt-5 inline-flex items-center gap-2 px-4 py-2 text-xs font-semibold uppercase tracking-wider text-white bg-blue-600 rounded-lg hover:bg-blue-500 transition-colors shadow-md"
        >
          {btnLabel}
        </button>
      )}
    </div>
  );
}
