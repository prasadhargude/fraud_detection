import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Layers,
  Search,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Eye,
  SlidersHorizontal,
  X,
  AlertTriangle,
} from 'lucide-react';
import { fraudApi } from '../services/endpoints';
import { DecisionBadge, RiskTierBadge, ReviewStatusBadge } from '../components/common/Badge';
import { TransactionDrawer } from '../components/investigation/TransactionDrawer';
import { EmptyState } from '../components/common/EmptyState';
import { TableSkeleton } from '../components/common/Skeleton';
import { useToast } from '../components/common/ToastProvider';
import type {
  TransactionFilterParams,
  TransactionDetailResponse,
  DecisionType,
  RiskTier,
} from '../types/api';

export function TransactionsPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [selectedTxn, setSelectedTxn] = useState<TransactionDetailResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(
    Boolean(searchParams.get('account_id') || searchParams.get('merchant_id') || searchParams.get('dataset_id'))
  );

  // Filter state initialized from URL query parameters for cross-page navigation
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [searchId, setSearchId] = useState(searchParams.get('txn_id') || '');
  const [debouncedSearch, setDebouncedSearch] = useState(searchParams.get('txn_id') || '');
  const [sourceFilter, setSourceFilter] = useState<'all' | 'batch' | 'stream'>('all');
  const [decisionFilter, setDecisionFilter] = useState<DecisionType | ''>('');
  const [riskTierFilter, setRiskTierFilter] = useState<RiskTier | ''>('');
  const [reviewStatusFilter, setReviewStatusFilter] = useState<string>('');
  const [minScore, setMinScore] = useState<string>('');
  const [maxScore, setMaxScore] = useState<string>('');
  const [minAmount, setMinAmount] = useState<string>('');
  const [maxAmount, setMaxAmount] = useState<string>('');
  const [accountId, setAccountId] = useState(searchParams.get('account_id') || '');
  const [merchantId, setMerchantId] = useState(searchParams.get('merchant_id') || '');
  const [datasetId, setDatasetId] = useState(searchParams.get('dataset_id') || '');

  // Sync URL params if navigated from Graph Explorer / Cases
  useEffect(() => {
    const acc = searchParams.get('account_id') || '';
    const mer = searchParams.get('merchant_id') || '';
    const ds = searchParams.get('dataset_id') || '';
    const tid = searchParams.get('txn_id') || '';
    if (acc) setAccountId(acc);
    if (mer) setMerchantId(mer);
    if (ds) setDatasetId(ds);
    if (tid) {
      setSearchId(tid);
      setDebouncedSearch(tid);
      fraudApi.getTransactionDetail(tid).then((d) => {
        setSelectedTxn(d);
        setDrawerOpen(true);
      }).catch(() => {});
    }
  }, [searchParams]);

  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(searchId);
      setPage(1);
    }, 350);
    return () => clearTimeout(handler);
  }, [searchId]);

  const queryParams: TransactionFilterParams = {
    page,
    page_size: pageSize,
    source: sourceFilter,
    transaction_id: debouncedSearch || undefined,
    decision: decisionFilter || undefined,
    risk_tier: riskTierFilter || undefined,
    review_status: reviewStatusFilter || undefined,
    min_score: minScore !== '' ? parseFloat(minScore) : undefined,
    max_score: maxScore !== '' ? parseFloat(maxScore) : undefined,
    min_amount: minAmount !== '' ? parseFloat(minAmount) : undefined,
    max_amount: maxAmount !== '' ? parseFloat(maxAmount) : undefined,
    account_id: accountId || undefined,
    merchant_id: merchantId || undefined,
    dataset_id: datasetId || undefined,
  };

  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ['investigation-transactions', queryParams],
    queryFn: () => fraudApi.queryTransactions(queryParams),
  });

  const handleOpenDetail = async (txnId: string) => {
    try {
      const detail = await fraudApi.getTransactionDetail(txnId);
      setSelectedTxn(detail);
      setDrawerOpen(true);
    } catch (e) {
      toast.error('Detail Load Failed', e instanceof Error ? e.message : 'Unable to load transaction');
    }
  };

  const clearFilters = () => {
    setSearchId('');
    setDebouncedSearch('');
    setSourceFilter('all');
    setDecisionFilter('');
    setRiskTierFilter('');
    setReviewStatusFilter('');
    setMinScore('');
    setMaxScore('');
    setMinAmount('');
    setMaxAmount('');
    setAccountId('');
    setMerchantId('');
    setDatasetId('');
    setPage(1);
  };

  const activeFilterCount = [
    debouncedSearch,
    sourceFilter !== 'all' ? sourceFilter : '',
    decisionFilter,
    riskTierFilter,
    reviewStatusFilter,
    minScore,
    maxScore,
    minAmount,
    maxAmount,
    accountId,
    merchantId,
    datasetId,
  ].filter(Boolean).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Layers className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Transaction Investigation Explorer</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Search, filter, and drill into stream events and batch-scored dataset rows with TreeSHAP, graph context, and linked cases.
          </p>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-white hover:bg-slate-800 transition"
        >
          <RefreshCw size={14} className={isFetching ? 'animate-spin text-cyan-400' : ''} />
          Refresh
        </button>
      </div>

      {/* Filter Bar */}
      <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
        <div className="flex flex-col md:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 text-slate-500" size={16} />
            <input
              type="text"
              placeholder="Search by Transaction ID or Event ID..."
              value={searchId}
              onChange={(e) => setSearchId(e.target.value)}
              className="w-full pl-9 pr-4 py-2 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500 font-mono"
            />
            {searchId && (
              <button
                onClick={() => setSearchId('')}
                className="absolute right-3 top-2.5 text-slate-500 hover:text-slate-300"
              >
                <X size={14} />
              </button>
            )}
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <select
              value={sourceFilter}
              onChange={(e) => {
                setSourceFilter(e.target.value as 'all' | 'batch' | 'stream');
                setPage(1);
              }}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-300"
            >
              <option value="all">All Sources</option>
              <option value="batch">Batch Datasets</option>
              <option value="stream">Live Stream</option>
            </select>

            <select
              value={decisionFilter}
              onChange={(e) => {
                setDecisionFilter(e.target.value as DecisionType | '');
                setPage(1);
              }}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-300"
            >
              <option value="">All Decisions</option>
              <option value="FRAUD">FRAUD</option>
              <option value="REAL">REAL</option>
              <option value="UNCERTAIN">UNCERTAIN</option>
            </select>

            <select
              value={riskTierFilter}
              onChange={(e) => {
                setRiskTierFilter(e.target.value as RiskTier | '');
                setPage(1);
              }}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-300"
            >
              <option value="">All Risk Tiers</option>
              <option value="very_high">Very High</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
              <option value="very_low">Very Low</option>
            </select>

            <select
              value={reviewStatusFilter}
              onChange={(e) => {
                setReviewStatusFilter(e.target.value);
                setPage(1);
              }}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-300"
            >
              <option value="">All Review Statuses</option>
              <option value="PENDING_REVIEW">Pending Review</option>
              <option value="INVESTIGATING">Investigating</option>
              <option value="ESCALATED">Escalated</option>
              <option value="CONFIRMED_FRAUD">Confirmed Fraud</option>
              <option value="CLEARED">Cleared</option>
            </select>

            <button
              onClick={() => setShowAdvancedFilters(!showAdvancedFilters)}
              className={`flex items-center gap-1.5 px-3 py-2 rounded-lg border text-xs font-semibold transition ${
                showAdvancedFilters || activeFilterCount > 0
                  ? 'border-cyan-500/40 bg-cyan-950/40 text-cyan-300'
                  : 'border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-200'
              }`}
            >
              <SlidersHorizontal size={14} />
              <span>Filters</span>
              {activeFilterCount > 0 && (
                <span className="w-4 h-4 rounded-full bg-cyan-500 text-slate-950 text-[10px] font-bold flex items-center justify-center">
                  {activeFilterCount}
                </span>
              )}
            </button>

            {activeFilterCount > 0 && (
              <button
                onClick={clearFilters}
                className="text-xs text-slate-500 hover:text-slate-300 underline underline-offset-4 px-1"
              >
                Clear all
              </button>
            )}
          </div>
        </div>

        {showAdvancedFilters && (
          <div className="pt-3 border-t border-slate-800/80 grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3 text-xs">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Min Score</label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="1"
                placeholder="0.00"
                value={minScore}
                onChange={(e) => {
                  setMinScore(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Max Score</label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="1"
                placeholder="1.00"
                value={maxScore}
                onChange={(e) => {
                  setMaxScore(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Min Amount ($)</label>
              <input
                type="number"
                placeholder="0"
                value={minAmount}
                onChange={(e) => {
                  setMinAmount(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Max Amount ($)</label>
              <input
                type="number"
                placeholder="50000"
                value={maxAmount}
                onChange={(e) => {
                  setMaxAmount(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Account ID</label>
              <input
                type="text"
                placeholder="ACC_..."
                value={accountId}
                onChange={(e) => {
                  setAccountId(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Merchant ID</label>
              <input
                type="text"
                placeholder="MER_..."
                value={merchantId}
                onChange={(e) => {
                  setMerchantId(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Dataset ID</label>
              <input
                type="text"
                placeholder="ds_..."
                value={datasetId}
                onChange={(e) => {
                  setDatasetId(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 font-mono"
              />
            </div>
          </div>
        )}
      </div>

      {/* Main Table */}
      <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                <th className="py-3 px-4">Txn / Event ID</th>
                <th className="py-3 px-4">Account / Merchant</th>
                <th className="py-3 px-4">Amount</th>
                <th className="py-3 px-4">Model Score</th>
                <th className="py-3 px-4">Decision</th>
                <th className="py-3 px-4">Risk Tier</th>
                <th className="py-3 px-4">Source</th>
                <th className="py-3 px-4">Review / Case</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
              {isLoading && <TableSkeleton rows={8} cols={9} />}

              {isError && (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-rose-400 font-sans">
                    <AlertTriangle className="inline-block mr-2 text-rose-400" size={16} />
                    Failed to query transactions: {error instanceof Error ? error.message : 'Network error'}
                  </td>
                </tr>
              )}

              {!isLoading && !isError && (!data?.items || data.items.length === 0) && (
                <tr>
                  <td colSpan={9} className="py-12">
                    <EmptyState
                      title="No transactions found"
                      description="No records matched your search filters. Run a replay session or batch score a dataset."
                      actionLabel="Reset Filters"
                      onAction={clearFilters}
                    />
                  </td>
                </tr>
              )}

              {!isLoading &&
                data?.items?.map((txn) => {
                  const scoreVal = txn.score ?? txn.fraud_score ?? 0;
                  return (
                    <tr
                      key={txn.transaction_id}
                      onClick={() => handleOpenDetail(txn.transaction_id)}
                      className="hover:bg-slate-800/40 transition cursor-pointer group"
                    >
                      <td className="py-3 px-4">
                        <div className="font-semibold text-slate-200 group-hover:text-cyan-400 transition">
                          {txn.source_txn_id || txn.transaction_id}
                        </div>
                        <div className="text-[10px] text-slate-500 font-sans">
                          {txn.timestamp ? new Date(txn.timestamp).toLocaleString() : 'N/A'}
                        </div>
                      </td>
                      <td className="py-3 px-4 text-slate-300">
                        <div>
                          Acc: <span className="text-cyan-400">{txn.account_id || 'N/A'}</span>
                        </div>
                        <div className="text-[11px] text-purple-300">Mer: {txn.merchant_id || 'N/A'}</div>
                      </td>
                      <td className="py-3 px-4 font-semibold text-slate-200">
                        ${txn.amount?.toFixed(2) ?? '0.00'}
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-slate-100">{scoreVal.toFixed(4)}</span>
                          <div className="w-12 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                            <div
                              className={`h-full ${
                                scoreVal >= 0.6 ? 'bg-rose-500' : scoreVal > 0.4 ? 'bg-amber-500' : 'bg-emerald-500'
                              }`}
                              style={{ width: `${Math.min(100, scoreVal * 100)}%` }}
                            />
                          </div>
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <DecisionBadge decision={txn.decision} />
                      </td>
                      <td className="py-3 px-4">
                        <RiskTierBadge tier={txn.risk_tier} />
                      </td>
                      <td className="py-3 px-4">
                        <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-slate-800/80 text-slate-300">
                          {txn.source_type}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex flex-col gap-1 items-start">
                          <ReviewStatusBadge status={txn.review_status || 'UNREVIEWED'} />
                          {txn.linked_case_id && (
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                navigate(`/alerts?case_id=${encodeURIComponent(txn.linked_case_id!)}`);
                              }}
                              className="text-[10px] text-cyan-400 hover:underline font-bold"
                            >
                              {txn.linked_case_reference || txn.linked_case_id}
                            </button>
                          )}
                        </div>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleOpenDetail(txn.transaction_id);
                          }}
                          className="px-2.5 py-1 rounded bg-slate-800 hover:bg-cyan-600 hover:text-white text-slate-300 text-xs font-sans transition flex items-center gap-1 ml-auto"
                        >
                          <Eye size={12} /> Drill Down
                        </button>
                      </td>
                    </tr>
                  );
                })}
            </tbody>
          </table>
        </div>

        {data && data.total_pages > 1 && (
          <div className="px-4 py-3 border-t border-slate-800 bg-slate-950/80 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-400">
            <div>
              Showing <span className="text-slate-200 font-semibold">{(page - 1) * pageSize + 1}</span> to{' '}
              <span className="text-slate-200 font-semibold">{Math.min(page * pageSize, data.total)}</span> of{' '}
              <span className="text-slate-200 font-semibold">{data.total.toLocaleString()}</span> transactions
            </div>
            <div className="flex items-center gap-3">
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setPage(1);
                }}
                className="bg-slate-900 border border-slate-800 rounded px-2 py-1 text-slate-300"
              >
                <option value={15}>15 / page</option>
                <option value={25}>25 / page</option>
                <option value={50}>50 / page</option>
                <option value={100}>100 / page</option>
              </select>

              <div className="flex items-center gap-1">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page <= 1}
                  className="p-1.5 rounded border border-slate-800 bg-slate-900 disabled:opacity-40 text-slate-200"
                >
                  <ChevronLeft size={16} />
                </button>
                <span className="px-2 font-mono text-slate-200">
                  Page {page} of {data.total_pages}
                </span>
                <button
                  onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                  disabled={page >= data.total_pages}
                  className="p-1.5 rounded border border-slate-800 bg-slate-900 disabled:opacity-40 text-slate-200"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      <TransactionDrawer
        transaction={selectedTxn}
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onNavigateToGraph={(nodeId) => navigate(`/graph?node=${encodeURIComponent(nodeId)}`)}
        onSelectRelatedTransaction={(id) => handleOpenDetail(id)}
      />
    </div>
  );
}
