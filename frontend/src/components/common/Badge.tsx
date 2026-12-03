import React from 'react';

interface BadgeProps {
  children: React.ReactNode;
  variant?: 'real' | 'uncertain' | 'fraud' | 'neutral' | 'info' | 'warning' | 'danger' | 'success';
  size?: 'sm' | 'md';
  className?: string;
}

export function Badge({ children, variant = 'neutral', size = 'md', className = '' }: BadgeProps) {
  const variantStyles = {
    real: 'bg-emerald-950/60 text-emerald-400 border-emerald-800/60',
    uncertain: 'bg-amber-950/60 text-amber-400 border-amber-800/60',
    fraud: 'bg-rose-950/60 text-rose-400 border-rose-800/60',
    neutral: 'bg-slate-800/70 text-slate-300 border-slate-700/60',
    info: 'bg-sky-950/60 text-sky-400 border-sky-800/60',
    warning: 'bg-amber-950/60 text-amber-300 border-amber-700/60',
    danger: 'bg-red-950/60 text-red-400 border-red-800/60',
    success: 'bg-emerald-950/60 text-emerald-300 border-emerald-700/60',
  };

  const sizeStyles = {
    sm: 'text-xs px-2 py-0.5',
    md: 'text-xs px-2.5 py-1',
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-medium rounded-full border tracking-wide uppercase font-mono ${variantStyles[variant]} ${sizeStyles[size]} ${className}`}
    >
      {children}
    </span>
  );
}

export function DecisionBadge({ decision }: { decision: string }) {
  switch (decision?.toUpperCase()) {
    case 'REAL':
      return <Badge variant="real"><span aria-hidden="true">●</span><span>REAL</span></Badge>;
    case 'UNCERTAIN':
      return <Badge variant="uncertain"><span aria-hidden="true">▲</span><span>UNCERTAIN</span></Badge>;
    case 'FRAUD':
      return <Badge variant="fraud"><span aria-hidden="true">✕</span><span>FRAUD</span></Badge>;
    case 'UNSCORED':
      return <Badge variant="neutral"><span aria-hidden="true">○</span><span>UNSCORED</span></Badge>;
    default:
      return <Badge variant="neutral">{decision || 'UNKNOWN'}</Badge>;
  }
}

export function RiskTierBadge({ tier }: { tier: string }) {
  switch (tier?.toLowerCase()) {
    case 'very_low':
      return <Badge variant="real">VERY LOW</Badge>;
    case 'low':
      return <Badge variant="real">LOW</Badge>;
    case 'medium':
      return <Badge variant="uncertain">MEDIUM</Badge>;
    case 'high':
      return <Badge variant="warning"><span aria-hidden="true">▲</span><span>HIGH</span></Badge>;
    case 'very_high':
      return <Badge variant="fraud"><span aria-hidden="true">‼</span><span>VERY HIGH</span></Badge>;
    case 'unscored':
      return <Badge variant="neutral">UNSCORED</Badge>;
    default:
      return <Badge variant="neutral">{tier || 'N/A'}</Badge>;
  }
}

export function ReviewStatusBadge({ status }: { status: string }) {
  switch (status?.toUpperCase()) {
    case 'NEW':
      return <Badge variant="info"><span aria-hidden="true">★</span><span>NEW</span></Badge>;
    case 'OPEN':
      return <Badge variant="info"><span aria-hidden="true">●</span><span>OPEN</span></Badge>;
    case 'PENDING_REVIEW':
      return <Badge variant="warning"><span aria-hidden="true">◷</span><span>PENDING REVIEW</span></Badge>;
    case 'INVESTIGATING':
    case 'UNDER_INVESTIGATION':
      return <Badge variant="info"><span aria-hidden="true">◈</span><span>{status.replace('_', ' ')}</span></Badge>;
    case 'ESCALATED':
      return <Badge variant="danger"><span aria-hidden="true">▲</span><span>ESCALATED</span></Badge>;
    case 'CONFIRMED_FRAUD':
      return <Badge variant="fraud"><span aria-hidden="true">✕</span><span>CONFIRMED FRAUD</span></Badge>;
    case 'CLEARED':
      return <Badge variant="success"><span aria-hidden="true">✓</span><span>CLEARED</span></Badge>;
    case 'CLOSED':
      return <Badge variant="neutral"><span aria-hidden="true">■</span><span>CLOSED</span></Badge>;
    case 'UNREVIEWED':
      return <Badge variant="neutral">UNREVIEWED</Badge>;
    default:
      return <Badge variant="neutral">{status || 'N/A'}</Badge>;
  }
}

export function PriorityBadge({ priority }: { priority: string }) {
  switch (priority?.toUpperCase()) {
    case 'CRITICAL':
      return <Badge variant="fraud" size="sm"><span aria-hidden="true">‼</span><span>CRITICAL</span></Badge>;
    case 'HIGH':
      return <Badge variant="warning" size="sm"><span aria-hidden="true">▲</span><span>HIGH</span></Badge>;
    case 'MEDIUM':
      return <Badge variant="info" size="sm"><span aria-hidden="true">●</span><span>MEDIUM</span></Badge>;
    case 'LOW':
      return <Badge variant="neutral" size="sm"><span aria-hidden="true">▽</span><span>LOW</span></Badge>;
    default:
      return <Badge variant="neutral" size="sm">{priority || 'MEDIUM'}</Badge>;
  }
}
