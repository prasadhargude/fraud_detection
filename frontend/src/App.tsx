import { lazy, Suspense } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Shell } from './components/layout/Shell';
import { ToastProvider } from './components/common/ToastProvider';
import { CardSkeleton } from './components/common/Skeleton';

// Route-level code splitting for all 11 workstations
const OverviewPage = lazy(() => import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage })));
const LiveMonitorPage = lazy(() => import('./pages/LiveMonitorPage').then((m) => ({ default: m.LiveMonitorPage })));
const TransactionsPage = lazy(() => import('./pages/TransactionsPage').then((m) => ({ default: m.TransactionsPage })));
const AlertsCasesPage = lazy(() => import('./pages/AlertsCasesPage').then((m) => ({ default: m.AlertsCasesPage })));
const DatasetUploadPage = lazy(() => import('./pages/DatasetUploadPage').then((m) => ({ default: m.DatasetUploadPage })));
const BatchJobsPage = lazy(() => import('./pages/BatchJobsPage').then((m) => ({ default: m.BatchJobsPage })));
const EvaluationPage = lazy(() => import('./pages/EvaluationPage').then((m) => ({ default: m.EvaluationPage })));
const ExplainabilityPage = lazy(() => import('./pages/ExplainabilityPage').then((m) => ({ default: m.ExplainabilityPage })));
const GraphExplorerPage = lazy(() => import('./pages/GraphExplorerPage').then((m) => ({ default: m.GraphExplorerPage })));
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const SystemHealthPage = lazy(() => import('./pages/SystemHealthPage').then((m) => ({ default: m.SystemHealthPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 5000,
    },
  },
});

function PageLoadingFallback() {
  return (
    <div className="space-y-6">
      <CardSkeleton count={4} />
    </div>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <Shell>
            <Suspense fallback={<PageLoadingFallback />}>
              <Routes>
                <Route path="/" element={<OverviewPage />} />
                <Route path="/overview" element={<Navigate to="/" replace />} />
                <Route path="/monitor" element={<LiveMonitorPage />} />
                <Route path="/transactions" element={<TransactionsPage />} />
                <Route path="/alerts" element={<AlertsCasesPage />} />
                <Route path="/datasets" element={<DatasetUploadPage />} />
                <Route path="/jobs" element={<BatchJobsPage />} />
                <Route path="/evaluation" element={<EvaluationPage />} />
                <Route path="/explain" element={<ExplainabilityPage />} />
                <Route path="/graph" element={<GraphExplorerPage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/health" element={<SystemHealthPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          </Shell>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
}

export default App;
