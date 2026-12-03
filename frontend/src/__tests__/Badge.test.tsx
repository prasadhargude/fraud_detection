import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { DecisionBadge, RiskTierBadge, ReviewStatusBadge } from '../components/common/Badge';

describe('Badge Components', () => {
  it('renders DecisionBadge correctly for FRAUD, UNCERTAIN, and REAL', () => {
    const { rerender } = render(<DecisionBadge decision="FRAUD" />);
    expect(screen.getByText(/FRAUD/i)).toBeInTheDocument();

    rerender(<DecisionBadge decision="UNCERTAIN" />);
    expect(screen.getByText(/UNCERTAIN/i)).toBeInTheDocument();

    rerender(<DecisionBadge decision="REAL" />);
    expect(screen.getByText(/REAL/i)).toBeInTheDocument();
  });

  it('renders RiskTierBadge for all 5 tiers', () => {
    const { rerender } = render(<RiskTierBadge tier="very_high" />);
    expect(screen.getByText('VERY HIGH')).toBeInTheDocument();

    rerender(<RiskTierBadge tier="high" />);
    expect(screen.getByText('HIGH')).toBeInTheDocument();

    rerender(<RiskTierBadge tier="medium" />);
    expect(screen.getByText('MEDIUM')).toBeInTheDocument();

    rerender(<RiskTierBadge tier="low" />);
    expect(screen.getByText('LOW')).toBeInTheDocument();

    rerender(<RiskTierBadge tier="very_low" />);
    expect(screen.getByText('VERY LOW')).toBeInTheDocument();
  });

  it('renders ReviewStatusBadge for all workflow states', () => {
    const { rerender } = render(<ReviewStatusBadge status="PENDING_REVIEW" />);
    expect(screen.getByText('PENDING REVIEW')).toBeInTheDocument();

    rerender(<ReviewStatusBadge status="INVESTIGATING" />);
    expect(screen.getByText('INVESTIGATING')).toBeInTheDocument();

    rerender(<ReviewStatusBadge status="CONFIRMED_FRAUD" />);
    expect(screen.getByText('CONFIRMED FRAUD')).toBeInTheDocument();

    rerender(<ReviewStatusBadge status="CLEARED" />);
    expect(screen.getByText('CLEARED')).toBeInTheDocument();
  });
});
