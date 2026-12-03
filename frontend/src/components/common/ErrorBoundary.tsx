import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    errorMessage: '',
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, errorMessage: error.message || 'Unexpected rendering error' };
  }

  public componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('[ErrorBoundary] Uncaught UI error:', error, info);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="p-8 rounded-xl border border-rose-800/60 bg-rose-950/20 text-center space-y-4 max-w-lg mx-auto my-12">
          <AlertTriangle size={36} className="text-rose-400 mx-auto" />
          <h2 className="text-base font-bold text-slate-100">Workstation Rendering Error</h2>
          <p className="text-xs text-rose-300 font-mono break-words">{this.state.errorMessage}</p>
          <button
            onClick={() => this.setState({ hasError: false, errorMessage: '' })}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-100"
          >
            <RefreshCw size={14} />
            Retry Workstation
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

