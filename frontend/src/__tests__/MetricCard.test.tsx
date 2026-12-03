import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { MetricCard } from '../components/common/MetricCard';

describe('MetricCard Component', () => {
  it('renders title, value, and subtitle properly', () => {
    render(
      <MetricCard
        title="Fraud Catch Rate"
        value="98.4%"
        subtitle="Empirical TPR holdout"
      />
    );

    expect(screen.getByText('Fraud Catch Rate')).toBeInTheDocument();
    expect(screen.getByText('98.4%')).toBeInTheDocument();
    expect(screen.getByText('Empirical TPR holdout')).toBeInTheDocument();
  });

  it('renders positive trend indicator when specified', () => {
    render(
      <MetricCard
        title="Throughput"
        value="1,450 tx/s"
        trend={{ value: '+12.5%', isPositive: true }}
      />
    );

    expect(screen.getByText('+12.5%')).toBeInTheDocument();
  });
});
