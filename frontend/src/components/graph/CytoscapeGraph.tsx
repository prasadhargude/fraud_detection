import { useEffect, useRef } from 'react';
import cytoscape, { type Core, type EventObject } from 'cytoscape';
import { ZoomIn, ZoomOut, Maximize2, RotateCcw, Image as ImageIcon } from 'lucide-react';
import type { GraphNode, GraphLink } from '../../types/api';

interface CytoscapeGraphProps {
  nodes: GraphNode[];
  links: GraphLink[];
  selectedNodeId?: string | null;
  selectedEdgeId?: string | null;
  highlightNodeIds?: string[];
  highlightEdgeIds?: string[];
  onSelectNode?: (node: GraphNode | null) => void;
  onSelectEdge?: (edge: GraphLink | null) => void;
  className?: string;
}

export function CytoscapeGraph({
  nodes,
  links,
  selectedNodeId = null,
  selectedEdgeId = null,
  highlightNodeIds = [],
  highlightEdgeIds = [],
  onSelectNode,
  onSelectEdge,
  className = '',
}: CytoscapeGraphProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const highlightNodeSet = new Set(highlightNodeIds);
    const highlightEdgeSet = new Set(highlightEdgeIds);

    const elements = [
      ...nodes.map((n) => {
        const isHighRisk = n.max_risk_score >= 0.6 || n.fraud_incident_count > 0;
        const displayLabel = isHighRisk ? `[!] ${n.label || n.id}` : n.label || n.id;
        return {
          data: {
            id: n.id,
            label: displayLabel,
            nodeType: n.node_type,
            degree: n.degree,
            incidentCount: n.fraud_incident_count,
            riskScore: n.max_risk_score,
            isPath: highlightNodeSet.has(n.id) ? 1 : 0,
          },
        };
      }),
      ...links.map((l, idx) => {
        const eid = l.edge_id || `edge_${idx}_${l.source}_${l.target}`;
        const txnCount = l.transaction_count || 1;
        return {
          data: {
            id: eid,
            source: l.source,
            target: l.target,
            amount: l.amount,
            score: l.score,
            decision: l.decision,
            riskTier: l.risk_tier,
            txnCount,
            widthPx: Math.min(7, 1.8 + Math.log2(txnCount + 1) * 1.1),
            isPath: highlightEdgeSet.has(eid) ? 1 : 0,
          },
        };
      }),
    ];

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            color: '#cbd5e1',
            'font-size': '10px',
            'font-family': 'monospace',
            'text-valign': 'bottom',
            'text-margin-y': 5,
            'background-color': '#334155',
            'border-width': 2,
            'border-color': '#64748b',
            width: 28,
            height: 28,
          },
        },
        {
          selector: 'node[nodeType = "account"]',
          style: {
            shape: 'ellipse',
            'background-color': '#0284c7',
            'border-color': '#38bdf8',
          },
        },
        {
          selector: 'node[nodeType = "merchant"]',
          style: {
            shape: 'round-rectangle',
            'background-color': '#7c3aed',
            'border-color': '#a78bfa',
            width: 32,
            height: 32,
          },
        },
        // Non-color-only risk encoding: dashed thick double-width border + [!] prefix
        {
          selector: 'node[riskScore >= 0.6]',
          style: {
            'border-color': '#ef4444',
            'border-width': 4,
            'border-style': 'dashed',
            'background-color': '#b91c1c',
          },
        },
        {
          selector: 'node[isPath = 1]',
          style: {
            'border-color': '#f59e0b',
            'border-width': 5,
            'border-style': 'solid',
            width: 36,
            height: 36,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 'data(widthPx)',
            'line-color': '#475569',
            'line-style': 'solid',
            'curve-style': 'bezier',
            opacity: 0.72,
          },
        },
        // High risk edges: dashed thick line (not color-only)
        {
          selector: 'edge[score >= 0.6]',
          style: {
            'line-color': '#ef4444',
            'line-style': 'dashed',
            opacity: 0.92,
          },
        },
        {
          selector: 'edge[isPath = 1]',
          style: {
            'line-color': '#f59e0b',
            'line-style': 'solid',
            width: 5,
            opacity: 1,
          },
        },
        {
          selector: '.dimmed',
          style: {
            opacity: 0.2,
          },
        },
        {
          selector: '.neighbor-highlight',
          style: {
            'border-color': '#22d3ee',
            'border-width': 4,
            opacity: 1,
          },
        },
        {
          selector: ':selected',
          style: {
            'border-width': 5,
            'border-color': '#f59e0b',
            'line-color': '#f59e0b',
            opacity: 1,
          },
        },
      ],
      layout: {
        name: 'cose',
        animate: false,
        padding: 40,
        nodeOverlap: 24,
        idealEdgeLength: 75,
      },
      minZoom: 0.15,
      maxZoom: 3.5,
    });

    // Apply selection highlight for selectedNodeId / selectedEdgeId
    const applyNeighborHighlight = (nodeId: string | null) => {
      cy.elements().removeClass('dimmed neighbor-highlight');
      if (!nodeId) return;
      const target = cy.getElementById(nodeId);
      if (target && target.length > 0) {
        const neighborhood = target.closedNeighborhood();
        cy.elements().difference(neighborhood).addClass('dimmed');
        neighborhood.nodes().addClass('neighbor-highlight');
        target.select();
      }
    };

    if (selectedNodeId) {
      applyNeighborHighlight(selectedNodeId);
    } else if (selectedEdgeId) {
      const edgeTarget = cy.getElementById(selectedEdgeId);
      if (edgeTarget && edgeTarget.length > 0) {
        edgeTarget.select();
      }
    }

    cy.on('tap', 'node', (evt: EventObject) => {
      const nodeData = evt.target.data() as { id: string };
      applyNeighborHighlight(nodeData.id);
      const matchedNode = nodes.find((n) => n.id === nodeData.id) || null;
      onSelectEdge?.(null);
      onSelectNode?.(matchedNode);
    });

    cy.on('tap', 'edge', (evt: EventObject) => {
      const edgeData = evt.target.data() as { id: string; source: string; target: string };
      cy.elements().removeClass('dimmed neighbor-highlight');
      evt.target.select();
      const matchedEdge =
        links.find(
          (l, idx) => (l.edge_id || `edge_${idx}_${l.source}_${l.target}`) === edgeData.id
        ) ||
        links.find((l) => l.source === edgeData.source && l.target === edgeData.target) ||
        null;
      onSelectNode?.(null);
      onSelectEdge?.(matchedEdge);
    });

    cy.on('tap', (evt: EventObject) => {
      if (evt.target === cy) {
        cy.elements().removeClass('dimmed neighbor-highlight');
        onSelectNode?.(null);
        onSelectEdge?.(null);
      }
    });

    cyRef.current = cy;

    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [nodes, links, selectedNodeId, selectedEdgeId, highlightNodeIds, highlightEdgeIds, onSelectNode, onSelectEdge]);

  const handleZoomIn = () => cyRef.current?.zoom(cyRef.current.zoom() * 1.25);
  const handleZoomOut = () => cyRef.current?.zoom(cyRef.current.zoom() * 0.8);
  const handleFit = () => cyRef.current?.fit();
  const handleResetLayout = () => {
    if (!cyRef.current) return;
    cyRef.current.elements().removeClass('dimmed neighbor-highlight');
    cyRef.current
      .layout({
        name: 'cose',
        animate: false,
        padding: 40,
        nodeOverlap: 24,
        idealEdgeLength: 75,
      })
      .run();
    cyRef.current.fit();
  };

  const handleExportPng = () => {
    if (!cyRef.current) return;
    const pngDataUrl = cyRef.current.png({ bg: '#020617', full: true, scale: 2 });
    const a = document.createElement('a');
    a.href = pngDataUrl;
    a.download = `fraud_graph_${Date.now()}.png`;
    a.click();
  };

  return (
    <div className={`relative w-full h-full min-h-[540px] rounded-xl border border-slate-800 bg-slate-950/90 overflow-hidden ${className}`}>
      <div ref={containerRef} className="w-full h-full" />

      {/* Floating Toolbar Controls */}
      <div className="absolute top-3 right-3 flex items-center gap-1 p-1.5 rounded-lg border border-slate-800 bg-slate-900/90 backdrop-blur-md shadow-lg z-10">
        <button
          onClick={handleZoomIn}
          className="p-1.5 rounded text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          title="Zoom In"
          aria-label="Zoom In"
        >
          <ZoomIn size={16} />
        </button>
        <button
          onClick={handleZoomOut}
          className="p-1.5 rounded text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          title="Zoom Out"
          aria-label="Zoom Out"
        >
          <ZoomOut size={16} />
        </button>
        <button
          onClick={handleFit}
          className="p-1.5 rounded text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          title="Fit View"
          aria-label="Fit Graph to Viewport"
        >
          <Maximize2 size={16} />
        </button>
        <button
          onClick={handleResetLayout}
          className="p-1.5 rounded text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          title="Reset Layout"
          aria-label="Reset Graph Layout"
        >
          <RotateCcw size={16} />
        </button>
        <button
          onClick={handleExportPng}
          className="p-1.5 rounded text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
          title="Export Graph PNG"
          aria-label="Export Graph PNG"
        >
          <ImageIcon size={16} />
        </button>
      </div>

      {/* Accessible Legend (Shape + Line Pattern + Color) */}
      <div className="absolute bottom-3 left-3 p-2.5 rounded-lg border border-slate-800 bg-slate-900/90 backdrop-blur-md text-[11px] font-mono text-slate-300 shadow-lg z-10 flex flex-wrap items-center gap-3.5">
        <div className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-full bg-sky-600 border-2 border-sky-400 inline-block" />
          <span>Circle: Account</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm bg-violet-600 border-2 border-violet-400 inline-block" />
          <span>Square: Merchant</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-3.5 h-3.5 rounded-full bg-red-700 border-2 border-dashed border-red-400 inline-block" />
          <span>Dashed + [!]: High-Risk</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-5 h-0 border-t-2 border-dashed border-red-500 inline-block" />
          <span>Dashed Edge: Fraud Signal</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-5 h-0 border-t-[3px] border-amber-400 inline-block" />
          <span>Amber: Selected / Path</span>
        </div>
      </div>
    </div>
  );
}
