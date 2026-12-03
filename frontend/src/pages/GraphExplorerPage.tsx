import { useState, useEffect, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Share2,
  Search,
  RefreshCw,
  Info,
  GitBranch,
  ShieldAlert,
  ArrowRight,
  Building,
  User,
  Download,
  FolderPlus,
  Route,
  SlidersHorizontal,
  Database,
  Eye,
  AlertTriangle,
} from 'lucide-react';
import { fraudApi } from '../services/endpoints';
import { CytoscapeGraph } from '../components/graph/CytoscapeGraph';
import { EmptyState } from '../components/common/EmptyState';
import { Modal } from '../components/common/Modal';
import { DecisionBadge } from '../components/common/Badge';
import { TransactionDrawer } from '../components/investigation/TransactionDrawer';
import { useToast } from '../components/common/ToastProvider';
import type {
  GraphNode,
  GraphLink,
  SuspiciousClusterItem,
  GraphNeighborhoodResponse,
  TransactionDetailResponse,
} from '../types/api';

type ScopeType = 'dataset' | 'job' | 'stream' | 'case';

export function GraphExplorerPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();

  const initialNode = searchParams.get('node') || '';
  const initialDataset = searchParams.get('dataset_id') || '';

  // Scope & Build state
  const [scopeType, setScopeType] = useState<ScopeType>('dataset');
  const [scopeTargetId, setScopeTargetId] = useState(initialDataset);

  // Search, Path & Filters
  const [searchNodeId, setSearchNodeId] = useState(initialNode);
  const [hopDepth, setHopDepth] = useState(1);
  const [pathSourceId, setPathSourceId] = useState('');
  const [pathTargetId, setPathTargetId] = useState('');
  const [highlightNodeIds, setHighlightNodeIds] = useState<string[]>([]);
  const [highlightEdgeIds, setHighlightEdgeIds] = useState<string[]>([]);

  const [nodeTypeFilter, setNodeTypeFilter] = useState<string>('');
  const [decisionFilter, setDecisionFilter] = useState<string>('');
  const [minScoreFilter, setMinScoreFilter] = useState<string>('');
  const [minAmountFilter, setMinAmountFilter] = useState<string>('');
  const [onlyHighRisk, setOnlyHighRisk] = useState(false);

  // Selection & Side Inspector
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphLink | null>(null);
  const [neighborhoodDetail, setNeighborhoodDetail] = useState<GraphNeighborhoodResponse | null>(null);
  const [activeCluster, setActiveCluster] = useState<SuspiciousClusterItem | null>(null);
  const [leftTab, setLeftTab] = useState<'clusters' | 'components' | 'communities'>('clusters');

  // Active canvas elements
  const [graphNodes, setGraphNodes] = useState<GraphNode[]>([]);
  const [graphLinks, setGraphLinks] = useState<GraphLink[]>([]);
  const [graphMessage, setGraphMessage] = useState<string | null>(null);

  // Case Creation Modal from Cluster / Entity
  const [caseModalOpen, setCaseModalOpen] = useState(false);
  const [caseTitle, setCaseTitle] = useState('');
  const [casePriority, setCasePriority] = useState<'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'>('HIGH');
  const [caseNotes, setCaseNotes] = useState('');
  const [caseClusterSource, setCaseClusterSource] = useState<SuspiciousClusterItem | null>(null);

  // Transaction Drawer
  const [drawerTxn, setDrawerTxn] = useState<TransactionDetailResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Reference lists for Scope selector
  const { data: datasets } = useQuery({
    queryKey: ['datasets-list'],
    queryFn: () => fraudApi.listDatasets(50, 0),
  });
  const { data: jobs } = useQuery({
    queryKey: ['batch-jobs-list'],
    queryFn: () => fraudApi.listJobs(50, 0),
  });
  const { data: casesList } = useQuery({
    queryKey: ['investigation-cases'],
    queryFn: () => fraudApi.listReviewCases({ limit: 50 }),
  });

  // Active Graph Summary & Analytics
  const {
    data: summary,
    isLoading: summaryLoading,
    refetch: refetchSummary,
  } = useQuery({
    queryKey: ['graph-summary'],
    queryFn: () => fraudApi.getGraphSummary(),
  });

  const {
    data: clustersData,
    isLoading: clustersLoading,
    refetch: refetchClusters,
  } = useQuery({
    queryKey: ['suspicious-clusters'],
    queryFn: () => fraudApi.getSuspiciousClusters(3, 0.15),
  });

  const { data: componentsData, refetch: refetchComponents } = useQuery({
    queryKey: ['graph-components'],
    queryFn: () => fraudApi.getGraphComponents(30),
  });

  const { data: communitiesData, refetch: refetchCommunities } = useQuery({
    queryKey: ['graph-communities'],
    queryFn: () => fraudApi.getGraphCommunities(30),
  });

  const { data: searchResults } = useQuery({
    queryKey: ['graph-search', searchNodeId, nodeTypeFilter],
    queryFn: () =>
      fraudApi.searchGraphNodes({
        q: searchNodeId,
        node_type: nodeTypeFilter || undefined,
        limit: 12,
      }),
    enabled: (summary?.total_nodes || 0) > 0 && searchNodeId.trim().length > 0,
  });

  // Auto-select first dataset if none chosen
  useEffect(() => {
    if (scopeType === 'dataset' && !scopeTargetId && datasets && datasets.length > 0) {
      setScopeTargetId(datasets[0].dataset_id);
    }
  }, [scopeType, scopeTargetId, datasets]);

  // Load bounded filtered overview subgraph
  const loadFilteredSubgraph = useCallback(
    async (overrides?: { component_id?: string; community_id?: number }) => {
      try {
        const res = await fraudApi.getGraphSubgraph({
          node_type: nodeTypeFilter || undefined,
          decision: decisionFilter || undefined,
          min_score: minScoreFilter !== '' ? parseFloat(minScoreFilter) : undefined,
          min_amount: minAmountFilter !== '' ? parseFloat(minAmountFilter) : undefined,
          only_high_risk: onlyHighRisk,
          component_id: overrides?.component_id,
          community_id: overrides?.community_id,
          max_nodes: 160,
        });
        setGraphNodes(res.nodes);
        setGraphLinks(res.links);
        setHighlightNodeIds([]);
        setHighlightEdgeIds([]);
        setActiveCluster(null);
        setGraphMessage(
          `Loaded ${res.nodes.length} nodes, ${res.links.length} edges${res.truncated ? ' (bounded overview)' : ''}`
        );
      } catch (err) {
        toast.error('Subgraph Load Failed', err instanceof Error ? err.message : 'Unable to fetch subgraph');
      }
    },
    [nodeTypeFilter, decisionFilter, minScoreFilter, minAmountFilter, onlyHighRisk, toast]
  );

  // Build Graph Mutation
  const buildMutation = useMutation({
    mutationFn: () => {
      const targetId = scopeType === 'stream' && !scopeTargetId ? 'all' : scopeTargetId;
      return fraudApi.buildGraph({
        scope_type: scopeType,
        scope_id: targetId,
        dataset_id: scopeType === 'dataset' ? targetId : undefined,
        job_id: scopeType === 'job' ? targetId : undefined,
        case_id: scopeType === 'case' ? targetId : undefined,
      });
    },
    onSuccess: (res) => {
      toast.success(
        'Graph Constructed',
        `${res.total_nodes} nodes, ${res.total_edges} edges (${res.connected_components} components)`
      );
      queryClient.invalidateQueries({ queryKey: ['graph-summary'] });
      queryClient.invalidateQueries({ queryKey: ['suspicious-clusters'] });
      queryClient.invalidateQueries({ queryKey: ['graph-components'] });
      queryClient.invalidateQueries({ queryKey: ['graph-communities'] });
      loadFilteredSubgraph();
    },
    onError: (err) => {
      toast.error('Graph Build Failed', err instanceof Error ? err.message : 'Failed to build graph');
    },
  });

  // Load neighborhood
  const neighborhoodMutation = useMutation({
    mutationFn: ({ nodeId, depth }: { nodeId: string; depth: number }) =>
      fraudApi.getNodeNeighborhood(nodeId, depth, {
        min_score: minScoreFilter !== '' ? parseFloat(minScoreFilter) : undefined,
        decision: decisionFilter || undefined,
      }),
    onSuccess: (data) => {
      setNeighborhoodDetail(data);
      setGraphNodes(data.nodes || []);
      setGraphLinks(data.links || []);
      setHighlightNodeIds([]);
      setHighlightEdgeIds([]);
      setActiveCluster(null);
      setSelectedEdge(null);
      const root = data.nodes?.find((n) => n.id === data.root_node_id) || null;
      setSelectedNode(root);
      setGraphMessage(
        data.nodes.length > 0
          ? `Ego-network for ${data.root_node_id}: ${data.nodes.length} nodes, ${data.links.length} edges`
          : data.caveat
      );
    },
    onError: (err) => {
      toast.error('Neighborhood Lookup Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  // Shortest Path Mutation
  const pathMutation = useMutation({
    mutationFn: () => fraudApi.findGraphPath(pathSourceId.trim(), pathTargetId.trim()),
    onSuccess: (res) => {
      if (!res.found) {
        toast.info('No Path Found', res.message);
        return;
      }
      setGraphNodes(res.nodes);
      setGraphLinks(res.links);
      setHighlightNodeIds(res.path_node_ids);
      setHighlightEdgeIds(res.path_edge_ids);
      setGraphMessage(`Shortest path (${res.path_length} hops): ${res.path_node_ids.join(' → ')}`);
    },
    onError: (err) => {
      toast.error('Path Search Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  // Create Case from Cluster or Node
  const createCaseMutation = useMutation({
    mutationFn: () => {
      if (caseClusterSource) {
        return fraudApi.createCase({
          title: caseTitle.trim() || `Network Cluster Investigation: ${caseClusterSource.cluster_id}`,
          summary: caseClusterSource.candidate_reason,
          origin_type: 'GRAPH_CLUSTER',
          origin_ref: caseClusterSource.cluster_id,
          priority: casePriority,
          cluster_id: caseClusterSource.cluster_id,
          cluster_metadata: {
            node_count: caseClusterSource.node_count,
            edge_count: caseClusterSource.edge_count,
            fraud_ratio: caseClusterSource.fraud_ratio,
            total_amount: caseClusterSource.total_amount,
            scope_type: summary?.scope_type,
            scope_id: summary?.scope_id,
          },
          account_ids: caseClusterSource.account_ids || [],
          merchant_ids: caseClusterSource.merchant_ids || [],
          transaction_ids: (caseClusterSource.transaction_ids || []).slice(0, 100),
          alert_ids: (caseClusterSource.associated_alerts || []).map((a) => a.alert_id),
          initial_note: caseNotes.trim() || undefined,
        });
      }
      const rawId = selectedNode?.raw_id || selectedNode?.id.replace(/^(acc:|mer:)/, '') || '';
      return fraudApi.createCase({
        title: caseTitle.trim() || `Entity Investigation: ${selectedNode?.label || rawId}`,
        summary: `Initiated from Graph Explorer entity ${selectedNode?.id} (degree ${selectedNode?.degree}, max score ${selectedNode?.max_risk_score.toFixed(4)}).`,
        origin_type: 'GRAPH_CLUSTER',
        origin_ref: selectedNode?.id,
        priority: casePriority,
        account_ids: selectedNode?.node_type === 'account' ? [rawId] : [],
        merchant_ids: selectedNode?.node_type === 'merchant' ? [rawId] : [],
        initial_note: caseNotes.trim() || undefined,
      });
    },
    onSuccess: (created) => {
      setCaseModalOpen(false);
      toast.success('Case Created', `${created.case_reference} persisted with graph evidence`);
      queryClient.invalidateQueries({ queryKey: ['investigation-cases'] });
      queryClient.invalidateQueries({ queryKey: ['suspicious-clusters'] });
      navigate(`/alerts?case_id=${encodeURIComponent(created.case_id)}`);
    },
    onError: (err) => {
      toast.error('Case Creation Failed', err instanceof Error ? err.message : 'Unable to create case');
    },
  });

  // Auto-load initial node or initial overview when summary exists
  useEffect(() => {
    if (initialNode) {
      neighborhoodMutation.mutate({ nodeId: initialNode, depth: 1 });
    } else if ((summary?.total_nodes || 0) > 0 && graphNodes.length === 0) {
      loadFilteredSubgraph();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialNode, summary?.build_id]);

  // If dataset_id URL param passed, pre-build if needed
  useEffect(() => {
    if (initialDataset && summary && summary.dataset_id !== initialDataset) {
      setScopeType('dataset');
      setScopeTargetId(initialDataset);
    }
  }, [initialDataset, summary]);

  const handleSelectCluster = (cluster: SuspiciousClusterItem) => {
    setActiveCluster(cluster);
    setSelectedEdge(null);
    setHighlightNodeIds([]);
    setHighlightEdgeIds([]);
    setGraphNodes(cluster.nodes || []);
    setGraphLinks(cluster.links || []);
    setGraphMessage(
      `Cluster ${cluster.cluster_id}: ${cluster.node_count} nodes, ${cluster.edge_count} edges, ${(cluster.fraud_ratio * 100).toFixed(1)}% high-risk`
    );
    if (cluster.nodes?.length > 0) {
      setSelectedNode(cluster.nodes[0]);
    }
  };

  const handleOpenCreateCaseFromCluster = (cluster: SuspiciousClusterItem) => {
    setCaseClusterSource(cluster);
    setCaseTitle(`Syndicate Lead: ${cluster.cluster_id} (${cluster.accounts_count} Accts / ${cluster.merchants_count} Merch)`);
    setCasePriority(cluster.fraud_ratio >= 0.5 ? 'CRITICAL' : 'HIGH');
    setCaseNotes(cluster.candidate_reason);
    setCaseModalOpen(true);
  };

  const handleOpenCreateCaseFromNode = (node: GraphNode) => {
    setCaseClusterSource(null);
    setCaseTitle(`Entity Investigation: ${node.label}`);
    setCasePriority(node.max_risk_score >= 0.7 ? 'HIGH' : 'MEDIUM');
    setCaseNotes(`Graph degree: ${node.degree}, fraud incidents: ${node.fraud_incident_count}, max score: ${node.max_risk_score.toFixed(4)}`);
    setCaseModalOpen(true);
  };

  const handleOpenTxnDrawer = async (txnId: string) => {
    try {
      const detail = await fraudApi.getTransactionDetail(txnId);
      setDrawerTxn(detail);
      setDrawerOpen(true);
    } catch (err) {
      toast.info('Transaction Detail Unavailable', err instanceof Error ? err.message : 'Record not in scored DB');
    }
  };

  const rawSelectedId = selectedNode?.raw_id || selectedNode?.id.replace(/^(acc:|mer:)/, '') || '';

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Share2 className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Account–Merchant Graph Intelligence Explorer</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Scoped bipartite NetworkX graph recomputed from transaction entities. Analyze centrality, communities, shortest paths, and initiate cases from verified leads.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={fraudApi.getGraphExportUrl('json')}
            className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs text-slate-300 hover:text-white hover:bg-slate-800"
          >
            <Download size={13} /> JSON
          </a>
          <a
            href={fraudApi.getGraphExportUrl('csv')}
            className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs text-slate-300 hover:text-white hover:bg-slate-800"
          >
            <Download size={13} /> CSV
          </a>
          <a
            href={fraudApi.getGraphExportUrl('graphml')}
            className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs text-slate-300 hover:text-white hover:bg-slate-800"
          >
            <Download size={13} /> GraphML
          </a>
          <button
            onClick={() => {
              refetchSummary();
              refetchClusters();
              refetchComponents();
              refetchCommunities();
            }}
            disabled={summaryLoading || clustersLoading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-white hover:bg-slate-800 transition"
          >
            <RefreshCw size={14} className={summaryLoading ? 'animate-spin text-cyan-400' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* Scope & Graph Builder Bar */}
      <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/70 backdrop-blur space-y-3">
        <div className="flex flex-wrap items-end gap-3 text-xs">
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">Graph Scope</label>
            <select
              value={scopeType}
              onChange={(e) => {
                const next = e.target.value as ScopeType;
                setScopeType(next);
                setScopeTargetId(next === 'stream' ? 'all' : '');
              }}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200 font-mono"
            >
              <option value="dataset">Uploaded / Scored Dataset</option>
              <option value="job">Specific Batch Job</option>
              <option value="stream">Live Stream Events</option>
              <option value="case">Investigation Case</option>
            </select>
          </div>

          <div className="flex-1 min-w-[240px]">
            <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">Scope Target</label>
            {scopeType === 'dataset' && (
              <select
                value={scopeTargetId}
                onChange={(e) => setScopeTargetId(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200 font-mono"
              >
                <option value="">-- Select Dataset --</option>
                {datasets?.map((d) => (
                  <option key={d.dataset_id} value={d.dataset_id}>
                    {d.dataset_id} — {d.filename} ({d.row_count} rows)
                  </option>
                ))}
              </select>
            )}
            {scopeType === 'job' && (
              <select
                value={scopeTargetId}
                onChange={(e) => setScopeTargetId(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200 font-mono"
              >
                <option value="">-- Select Batch Job --</option>
                {jobs?.map((j) => (
                  <option key={j.job_id} value={j.job_id}>
                    {j.job_id} ({j.dataset_id} • {j.status})
                  </option>
                ))}
              </select>
            )}
            {scopeType === 'stream' && (
              <input
                type="text"
                value={scopeTargetId}
                onChange={(e) => setScopeTargetId(e.target.value)}
                placeholder="'all' or specific session_id (e.g. SESS_...)"
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200 font-mono"
              />
            )}
            {scopeType === 'case' && (
              <select
                value={scopeTargetId}
                onChange={(e) => setScopeTargetId(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200 font-mono"
              >
                <option value="">-- Select Case --</option>
                {casesList?.map((c) => (
                  <option key={c.case_id} value={c.case_id}>
                    {c.case_reference} — {c.title}
                  </option>
                ))}
              </select>
            )}
          </div>

          <button
            onClick={() => buildMutation.mutate()}
            disabled={buildMutation.isPending || (scopeType !== 'stream' && !scopeTargetId)}
            className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 text-white font-semibold flex items-center gap-1.5 shadow-md shadow-cyan-600/20"
          >
            {buildMutation.isPending ? <RefreshCw size={14} className="animate-spin" /> : <Database size={14} />}
            Build Scoped Graph
          </button>

          <button
            onClick={() => loadFilteredSubgraph()}
            disabled={(summary?.total_nodes || 0) === 0}
            className="px-3 py-2 rounded-lg border border-slate-700 bg-slate-950 hover:bg-slate-800 disabled:opacity-40 text-slate-200 font-semibold"
          >
            Load Overview
          </button>
        </div>

        {summary?.build_id && (
          <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono text-slate-400 pt-1 border-t border-slate-800/80">
            <span>
              Active Build: <strong className="text-cyan-400">{summary.build_id}</strong>
            </span>
            <span>
              Scope: <strong className="text-slate-200">{summary.scope_type}:{summary.scope_id}</strong>
            </span>
            <span>
              Source: <strong className="text-slate-200">{summary.source_type}</strong>
            </span>
            {summary.data_limitations && summary.data_limitations.length > 0 && (
              <span className="text-amber-300 flex items-center gap-1">
                <AlertTriangle size={12} /> {summary.data_limitations[0]}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Network Summary Metrics */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
          <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
            <span className="text-[10px] text-slate-500 uppercase">Nodes (Acc / Mer)</span>
            <div className="text-base font-bold text-slate-100 mt-0.5">
              {summary.total_nodes}{' '}
              <span className="text-xs text-cyan-400">
                ({summary.account_nodes}/{summary.merchant_nodes})
              </span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
            <span className="text-[10px] text-slate-500 uppercase">Edges / Txns</span>
            <div className="text-base font-bold text-slate-100 mt-0.5">
              {summary.total_edges}{' '}
              <span className="text-xs text-slate-400">({summary.total_transactions ?? 0})</span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
            <span className="text-[10px] text-slate-500 uppercase">Components / Comm.</span>
            <div className="text-base font-bold text-amber-400 mt-0.5">
              {summary.connected_components} / {summary.community_count ?? 0}
            </div>
          </div>
          <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
            <span className="text-[10px] text-slate-500 uppercase">Density</span>
            <div className="text-base font-bold text-purple-400 mt-0.5">{summary.density?.toFixed(5)}</div>
          </div>
          <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
            <span className="text-[10px] text-slate-500 uppercase">Max Acc / Mer Deg</span>
            <div className="text-base font-bold text-rose-400 mt-0.5">
              {summary.max_account_degree} / {summary.max_merchant_degree}
            </div>
          </div>
          <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
            <span className="text-[10px] text-slate-500 uppercase">Isolated Nodes</span>
            <div className="text-base font-bold text-slate-300 mt-0.5">{summary.isolated_nodes ?? 0}</div>
          </div>
        </div>
      )}

      {/* Main 3-Column Investigation Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left Sidebar: Search, Path Finder, Filters, Clusters/Components/Communities */}
        <div className="lg:col-span-3 space-y-4">
          {/* Search Card */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
            <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              <Search size={14} className="text-cyan-400" />
              Entity & Neighborhood Search
            </h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (searchNodeId.trim()) {
                  neighborhoodMutation.mutate({ nodeId: searchNodeId.trim(), depth: hopDepth });
                }
              }}
              className="space-y-2"
            >
              <input
                type="text"
                placeholder="Account or Merchant ID..."
                value={searchNodeId}
                onChange={(e) => setSearchNodeId(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-slate-100 text-xs font-mono focus:outline-none focus:border-cyan-500"
              />
              {searchResults?.items && searchResults.items.length > 0 && (
                <div className="max-h-28 overflow-y-auto space-y-1 border border-slate-800 rounded-lg p-1.5 bg-slate-950">
                  {searchResults.items.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        setSearchNodeId(item.id);
                        neighborhoodMutation.mutate({ nodeId: item.id, depth: hopDepth });
                      }}
                      className="w-full text-left px-2 py-1 rounded hover:bg-slate-800 text-[11px] font-mono flex items-center justify-between"
                    >
                      <span className="truncate text-cyan-300">{item.id}</span>
                      <span className="text-slate-400">deg {item.degree}</span>
                    </button>
                  ))}
                </div>
              )}
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400">Hop Depth:</span>
                <div className="flex items-center gap-1 font-mono">
                  {[1, 2, 3].map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setHopDepth(d)}
                      className={`px-2 py-0.5 rounded ${hopDepth === d ? 'bg-cyan-600 text-white' : 'bg-slate-800 text-slate-400'
                        }`}
                    >
                      {d}-hop
                    </button>
                  ))}
                </div>
              </div>
              <button
                type="submit"
                disabled={!searchNodeId.trim() || neighborhoodMutation.isPending}
                className="w-full py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 text-white font-semibold text-xs flex items-center justify-center gap-1.5"
              >
                <GitBranch size={12} /> Explore Ego-Network
              </button>
            </form>
          </div>

          {/* Shortest Path Finder */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2.5 text-xs">
            <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              <Route size={14} className="text-amber-400" />
              Path Between Entities
            </h3>
            <input
              type="text"
              placeholder="Source (e.g. acc:ACC_001)"
              value={pathSourceId}
              onChange={(e) => setPathSourceId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 font-mono text-slate-200"
            />
            <input
              type="text"
              placeholder="Target (e.g. acc:ACC_002)"
              value={pathTargetId}
              onChange={(e) => setPathTargetId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 font-mono text-slate-200"
            />
            <button
              type="button"
              onClick={() => pathMutation.mutate()}
              disabled={!pathSourceId.trim() || !pathTargetId.trim() || pathMutation.isPending}
              className="w-full py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 disabled:opacity-40 text-white font-semibold text-xs"
            >
              Find & Highlight Path
            </button>
          </div>

          {/* Graph Filters */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2.5 text-xs">
            <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              <SlidersHorizontal size={14} className="text-cyan-400" />
              Topology Filters
            </h3>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={nodeTypeFilter}
                onChange={(e) => setNodeTypeFilter(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded px-2 py-1.5 text-slate-200"
              >
                <option value="">All Nodes</option>
                <option value="account">Accounts</option>
                <option value="merchant">Merchants</option>
              </select>
              <select
                value={decisionFilter}
                onChange={(e) => setDecisionFilter(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded px-2 py-1.5 text-slate-200"
              >
                <option value="">All Decisions</option>
                <option value="FRAUD">FRAUD</option>
                <option value="UNCERTAIN">UNCERTAIN</option>
                <option value="REAL">REAL</option>
                <option value="UNSCORED">UNSCORED</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                placeholder="Min Score"
                value={minScoreFilter}
                onChange={(e) => setMinScoreFilter(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded px-2 py-1.5 text-slate-200 font-mono"
              />
              <input
                type="number"
                min="0"
                placeholder="Min Amount ($)"
                value={minAmountFilter}
                onChange={(e) => setMinAmountFilter(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded px-2 py-1.5 text-slate-200 font-mono"
              />
            </div>
            <label className="flex items-center gap-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={onlyHighRisk}
                onChange={(e) => setOnlyHighRisk(e.target.checked)}
                className="accent-rose-500"
              />
              <span>High-risk edges only (&ge; 0.60)</span>
            </label>
            <button
              onClick={() => loadFilteredSubgraph()}
              className="w-full py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-100 font-semibold"
            >
              Apply Filters to Canvas
            </button>
          </div>

          {/* Clusters / Components / Communities Switcher */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-3">
            <div className="flex gap-1 bg-slate-950 p-1 rounded-lg border border-slate-800 text-[11px]">
              <button
                onClick={() => setLeftTab('clusters')}
                className={`flex-1 py-1 rounded font-semibold ${leftTab === 'clusters' ? 'bg-rose-600 text-white' : 'text-slate-400'
                  }`}
              >
                Clusters ({clustersData?.total_clusters_detected ?? 0})
              </button>
              <button
                onClick={() => setLeftTab('components')}
                className={`flex-1 py-1 rounded font-semibold ${leftTab === 'components' ? 'bg-cyan-600 text-white' : 'text-slate-400'
                  }`}
              >
                Comp. ({componentsData?.items?.length ?? 0})
              </button>
              <button
                onClick={() => setLeftTab('communities')}
                className={`flex-1 py-1 rounded font-semibold ${leftTab === 'communities' ? 'bg-purple-600 text-white' : 'text-slate-400'
                  }`}
              >
                Comm. ({communitiesData?.items?.length ?? 0})
              </button>
            </div>

            <div className="space-y-2 max-h-[300px] overflow-y-auto custom-scrollbar pr-1">
              {leftTab === 'clusters' &&
                (clustersData?.clusters?.length ? (
                  clustersData.clusters.map((c) => (
                    <div
                      key={c.cluster_id}
                      onClick={() => handleSelectCluster(c)}
                      className={`p-2.5 rounded-lg border cursor-pointer transition text-xs space-y-1.5 ${activeCluster?.cluster_id === c.cluster_id
                          ? 'bg-rose-950/40 border-rose-500/60'
                          : 'bg-slate-950 border-slate-800 hover:bg-slate-800/40'
                        }`}
                    >
                      <div className="flex items-center justify-between font-mono font-bold">
                        <span className="text-rose-400">{c.cluster_id}</span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-rose-950 text-rose-300 border border-rose-800">
                          {(c.fraud_ratio * 100).toFixed(0)}% High-Risk
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {c.accounts_count} Acc • {c.merchants_count} Mer • {c.edge_count} Edges
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleOpenCreateCaseFromCluster(c);
                        }}
                        className="w-full py-1 rounded bg-slate-800 hover:bg-cyan-600 text-slate-200 hover:text-white text-[11px] font-semibold flex items-center justify-center gap-1"
                      >
                        <FolderPlus size={11} /> Create Case from Cluster
                      </button>
                    </div>
                  ))
                ) : (
                  <div className="text-xs text-slate-500 italic py-4 text-center">
                    No suspicious clusters detected. Build a scored dataset graph first.
                  </div>
                ))}

              {leftTab === 'components' &&
                componentsData?.items?.map((comp) => (
                  <div
                    key={comp.component_id}
                    onClick={() => loadFilteredSubgraph({ component_id: comp.component_id })}
                    className="p-2.5 rounded-lg border border-slate-800 bg-slate-950 hover:bg-slate-800/40 cursor-pointer text-xs space-y-1"
                  >
                    <div className="flex justify-between font-mono font-bold text-cyan-400">
                      <span>{comp.component_id}</span>
                      <span>{comp.node_count} nodes</span>
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {comp.accounts_count} Acc / {comp.merchants_count} Mer • ${(comp.total_amount || 0).toLocaleString()}
                    </div>
                  </div>
                ))}

              {leftTab === 'communities' &&
                communitiesData?.items?.map((comm) => (
                  <div
                    key={comm.community_id}
                    onClick={() => loadFilteredSubgraph({ community_id: comm.community_id })}
                    className="p-2.5 rounded-lg border border-slate-800 bg-slate-950 hover:bg-slate-800/40 cursor-pointer text-xs space-y-1"
                  >
                    <div className="flex justify-between font-mono font-bold text-purple-400">
                      <span>Community #{comm.community_id}</span>
                      <span>{comm.node_count} nodes</span>
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Fraud Ratio: {(comm.fraud_ratio * 100).toFixed(1)}% • Density: {comm.density}
                    </div>
                  </div>
                ))}
            </div>
          </div>
        </div>

        {/* Center: Interactive Cytoscape Canvas */}
        <div className="lg:col-span-6 space-y-3">
          <div className="border border-slate-800 rounded-xl bg-slate-900/60 overflow-hidden shadow-2xl flex flex-col h-[640px]">
            <div className="p-3 bg-slate-950/90 border-b border-slate-800 flex items-center justify-between text-xs gap-2">
              <span className="font-semibold text-slate-200">Interactive Bipartite Canvas</span>
              {graphMessage && <span className="text-cyan-400 font-mono text-[11px] truncate">{graphMessage}</span>}
            </div>

            <div className="flex-1 w-full relative">
              {graphNodes.length > 0 ? (
                <CytoscapeGraph
                  nodes={graphNodes}
                  links={graphLinks}
                  selectedNodeId={selectedNode?.id}
                  selectedEdgeId={selectedEdge?.edge_id}
                  highlightNodeIds={highlightNodeIds}
                  highlightEdgeIds={highlightEdgeIds}
                  onSelectNode={(n) => {
                    setSelectedNode(n);
                    if (n) {
                      fraudApi.getNodeNeighborhood(n.id, 1).then(setNeighborhoodDetail).catch(() => { });
                    }
                  }}
                  onSelectEdge={(e) => setSelectedEdge(e)}
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center p-6">
                  <EmptyState
                    title="No graph loaded in canvas"
                    description="Select a dataset, batch job, stream session, or case above and click 'Build Scoped Graph' to compute real account–merchant topology."
                  />
                </div>
              )}
            </div>
          </div>

          <div className="p-3 rounded-xl border border-slate-800 bg-slate-900/40 text-slate-400 text-xs flex items-center gap-2">
            <Info size={14} className="text-cyan-400 shrink-0" />
            <span>
              {summary?.temporal_boundary_note ||
                'Graph structures and suspicious clusters are exploratory structural leads, not confirmed criminal proof.'}
            </span>
          </div>
        </div>

        {/* Right Side Panel: Node, Edge & Cluster Inspector */}
        <div className="lg:col-span-3 space-y-4">
          {selectedEdge ? (
            <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/70 space-y-3 text-xs">
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <h3 className="font-bold text-slate-100 uppercase tracking-wider">Edge & Transactions</h3>
                <DecisionBadge decision={selectedEdge.decision} />
              </div>
              <div className="font-mono text-[11px] space-y-1 text-slate-300">
                <div className="truncate">
                  <span className="text-slate-500">Edge:</span> {selectedEdge.source} → {selectedEdge.target}
                </div>
                <div>
                  <span className="text-slate-500">Txns:</span>{' '}
                  <strong className="text-cyan-400">{selectedEdge.transaction_count || 1}</strong> |{' '}
                  <span className="text-slate-500">Total:</span>{' '}
                  <strong className="text-emerald-400">${selectedEdge.amount.toFixed(2)}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Max Score:</span>{' '}
                  <strong className="text-rose-400">{selectedEdge.score.toFixed(4)}</strong> |{' '}
                  <span className="text-slate-500">Provenance:</span> {selectedEdge.risk_provenance || 'model'}
                </div>
              </div>

              <div className="space-y-1.5 max-h-[420px] overflow-y-auto custom-scrollbar pr-1">
                <div className="text-[10px] uppercase tracking-wider text-slate-400 font-bold">
                  Associated Transactions ({selectedEdge.transactions?.length || selectedEdge.transaction_ids?.length || 0})
                </div>
                {(selectedEdge.transactions || []).map((t) => (
                  <div
                    key={t.transaction_id}
                    onClick={() => handleOpenTxnDrawer(t.transaction_id)}
                    className="p-2 rounded border border-slate-800 bg-slate-950 hover:bg-slate-800/50 cursor-pointer flex items-center justify-between font-mono text-[11px]"
                  >
                    <div>
                      <div className="text-cyan-400 font-bold">{t.source_txn_id}</div>
                      <div className="text-slate-500 text-[10px]">
                        {t.country} • {t.category}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-slate-200">${t.amount.toFixed(2)}</div>
                      <div className="text-rose-400 font-bold">{t.score.toFixed(4)}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : selectedNode ? (
            <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/70 space-y-3 text-xs">
              <div className="flex items-center gap-2.5 border-b border-slate-800 pb-3">
                <div className="w-9 h-9 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-center shrink-0">
                  {selectedNode.node_type === 'merchant' ? (
                    <Building className="text-purple-400" size={18} />
                  ) : (
                    <User className="text-cyan-400" size={18} />
                  )}
                </div>
                <div className="min-w-0">
                  <div className="font-bold text-slate-100 truncate">{selectedNode.label}</div>
                  <div className="text-[10px] font-mono text-slate-400 uppercase">
                    {selectedNode.node_type} • {selectedNode.component_id || 'comp'} • comm #{selectedNode.community_id ?? '-'}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                <div className="p-2 rounded bg-slate-950 border border-slate-800">
                  <div className="text-slate-500 text-[10px]">Degree / Txns</div>
                  <div className="font-bold text-slate-100">
                    {selectedNode.global_degree ?? selectedNode.degree} / {selectedNode.total_txns ?? '-'}
                  </div>
                </div>
                <div className="p-2 rounded bg-slate-950 border border-slate-800">
                  <div className="text-slate-500 text-[10px]">Max Risk Score</div>
                  <div className="font-bold text-rose-400">{selectedNode.max_risk_score.toFixed(4)}</div>
                </div>
                <div className="p-2 rounded bg-slate-950 border border-slate-800">
                  <div className="text-slate-500 text-[10px]">Deg. Centrality</div>
                  <div className="font-bold text-cyan-400">{(selectedNode.degree_centrality ?? 0).toFixed(4)}</div>
                </div>
                <div className="p-2 rounded bg-slate-950 border border-slate-800">
                  <div className="text-slate-500 text-[10px]">Betweenness</div>
                  <div className="font-bold text-purple-400">{(selectedNode.betweenness_centrality ?? 0).toFixed(4)}</div>
                </div>
              </div>

              {neighborhoodDetail?.transaction_concentration && (
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800 text-[11px] font-mono space-y-0.5">
                  <div className="text-slate-400 font-sans font-semibold">Concentration & Volume</div>
                  <div>Total Amount: ${neighborhoodDetail.transaction_concentration.total_amount.toLocaleString()}</div>
                  <div>
                    Top Counterparty Share:{' '}
                    {(neighborhoodDetail.transaction_concentration.top_counterparty_amount_share * 100).toFixed(1)}%
                  </div>
                </div>
              )}

              {/* Actions */}
              <div className="space-y-2 pt-1">
                <button
                  onClick={() => {
                    const nextDepth = hopDepth === 1 ? 2 : 1;
                    setHopDepth(nextDepth);
                    neighborhoodMutation.mutate({ nodeId: selectedNode.id, depth: nextDepth });
                  }}
                  className="w-full py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold flex items-center justify-center gap-1.5"
                >
                  <GitBranch size={12} /> Expand {hopDepth === 1 ? '2-Hop' : '1-Hop'} Ego Network
                </button>
                <button
                  onClick={() => {
                    const param = selectedNode.node_type === 'merchant' ? 'merchant_id' : 'account_id';
                    navigate(`/transactions?${param}=${encodeURIComponent(rawSelectedId)}`);
                  }}
                  className="w-full py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold flex items-center justify-center gap-1.5"
                >
                  <Eye size={12} /> View Associated Transactions <ArrowRight size={12} />
                </button>
                <button
                  onClick={() => handleOpenCreateCaseFromNode(selectedNode)}
                  className="w-full py-1.5 rounded-lg border border-cyan-700/60 bg-cyan-950/30 hover:bg-cyan-900/50 text-cyan-300 font-semibold flex items-center justify-center gap-1.5"
                >
                  <FolderPlus size={12} /> Open Case for Entity
                </button>
              </div>

              {/* Linked Cases */}
              {neighborhoodDetail?.linked_cases && neighborhoodDetail.linked_cases.length > 0 && (
                <div className="space-y-1.5 pt-2 border-t border-slate-800">
                  <div className="text-[10px] uppercase tracking-wider text-slate-400 font-bold">
                    Linked Cases ({neighborhoodDetail.linked_cases.length})
                  </div>
                  {neighborhoodDetail.linked_cases.map((lc) => (
                    <button
                      key={lc.case_id}
                      onClick={() => navigate(`/alerts?case_id=${encodeURIComponent(lc.case_id)}`)}
                      className="w-full text-left p-2 rounded bg-slate-950 border border-slate-800 hover:border-cyan-600 text-[11px] font-mono flex justify-between"
                    >
                      <span className="text-cyan-400 font-bold">{lc.case_reference}</span>
                      <span className="text-slate-400">{lc.status}</span>
                    </button>
                  ))}
                </div>
              )}

              {/* Shared Neighbors */}
              {neighborhoodDetail?.shared_neighbors && neighborhoodDetail.shared_neighbors.length > 0 && (
                <div className="space-y-1.5 pt-2 border-t border-slate-800">
                  <div className="text-[10px] uppercase tracking-wider text-slate-400 font-bold">
                    Shared-Counterparty Peers ({neighborhoodDetail.shared_neighbors.length})
                  </div>
                  <div className="max-h-32 overflow-y-auto space-y-1">
                    {neighborhoodDetail.shared_neighbors.map((sn) => (
                      <button
                        key={sn.node_id}
                        onClick={() => neighborhoodMutation.mutate({ nodeId: sn.node_id, depth: 1 })}
                        className="w-full text-left px-2 py-1 rounded bg-slate-950 border border-slate-800 hover:bg-slate-800 text-[11px] font-mono flex justify-between"
                      >
                        <span className="text-slate-200 truncate">{sn.raw_id}</span>
                        <span className="text-amber-400">{sn.shared_counterparty_count} shared</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="p-6 rounded-xl border border-slate-800 bg-slate-900/50 text-center text-xs text-slate-400 space-y-2">
              <ShieldAlert size={28} className="mx-auto text-slate-500" />
              <div className="font-semibold text-slate-300">Entity & Edge Inspector</div>
              <p>Click any node or edge in the canvas to inspect centrality, linked transactions, shared neighbors, or initiate a case.</p>
            </div>
          )}
        </div>
      </div>

      {/* Create Case from Graph Cluster/Entity Modal */}
      <Modal
        isOpen={caseModalOpen}
        onClose={() => setCaseModalOpen(false)}
        title="Initiate Investigation Case from Graph Evidence"
      >
        <div className="space-y-4 text-xs">
          <div>
            <label className="block text-slate-300 font-semibold mb-1">Case Title</label>
            <input
              type="text"
              value={caseTitle}
              onChange={(e) => setCaseTitle(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
            />
          </div>
          <div>
            <label className="block text-slate-300 font-semibold mb-1">Priority</label>
            <select
              value={casePriority}
              onChange={(e) => setCasePriority(e.target.value as 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL')}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
            >
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>
          </div>
          {caseClusterSource && (
            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 font-mono text-[11px] space-y-1 text-slate-300">
              <div>Cluster ID: <strong className="text-rose-400">{caseClusterSource.cluster_id}</strong></div>
              <div>
                Evidence Scope: {caseClusterSource.accounts_count} accounts, {caseClusterSource.merchants_count} merchants,{' '}
                {caseClusterSource.transaction_ids?.length || 0} transactions
              </div>
            </div>
          )}
          <div>
            <label className="block text-slate-300 font-semibold mb-1">Initial Investigation Note</label>
            <textarea
              rows={3}
              value={caseNotes}
              onChange={(e) => setCaseNotes(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-800">
            <button
              onClick={() => setCaseModalOpen(false)}
              className="px-3 py-1.5 rounded-lg border border-slate-700 text-slate-300"
            >
              Cancel
            </button>
            <button
              onClick={() => createCaseMutation.mutate()}
              disabled={createCaseMutation.isPending || !caseTitle.trim()}
              className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
            >
              {createCaseMutation.isPending ? 'Creating Case...' : 'Create Investigation Case'}
            </button>
          </div>
        </div>
      </Modal>

      <TransactionDrawer
        transaction={drawerTxn}
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onSelectRelatedTransaction={(id) => handleOpenTxnDrawer(id)}
      />
    </div>
  );
}
