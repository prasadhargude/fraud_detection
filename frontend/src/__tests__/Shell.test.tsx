import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { Shell } from '../components/layout/Shell';

vi.mock('../services/websocketService', () => ({
  wsClient: {
    connect: vi.fn((opts) => opts?.onStatusChange?.('connected')),
    subscribe: vi.fn((opts) => {
      opts?.onStatusChange?.('connected');
      return vi.fn();
    }),
    disconnect: vi.fn(),
    getStatus: vi.fn(() => 'connected'),
    send: vi.fn(),
  },
}));

describe('Shell Layout Component', () => {
  it('renders all core navigation items in sidebar', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <Shell>
          <div>Main Workspace Content</div>
        </Shell>
      </MemoryRouter>
    );

    expect(screen.getByText('FRAUD PLATFORM')).toBeInTheDocument();
    expect(screen.getByText('Overview')).toBeInTheDocument();
    expect(screen.getByText('Live Monitor')).toBeInTheDocument();
    expect(screen.getByText('Transactions')).toBeInTheDocument();
    expect(screen.getByText('Alerts & Cases')).toBeInTheDocument();
    expect(screen.getByText('Dataset Uploads')).toBeInTheDocument();
    expect(screen.getByText('Batch Jobs')).toBeInTheDocument();
    expect(screen.getByText('Model Evaluation')).toBeInTheDocument();
    expect(screen.getByText('Explainability')).toBeInTheDocument();
    expect(screen.getByText('Graph Explorer')).toBeInTheDocument();
    expect(screen.getByText('Reports')).toBeInTheDocument();
    expect(screen.getByText('System Health')).toBeInTheDocument();

    expect(screen.getByText('Main Workspace Content')).toBeInTheDocument();
  });
});
