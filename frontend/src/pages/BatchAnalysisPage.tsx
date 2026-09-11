import { useState, useMemo } from 'react';
import { api } from '../services/api';

export function BatchAnalysisPage() {
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<any[]>([]);

  const handleFileUpload = async (e: any) => {
    const file = e.target.files[0];
    if (!file) return;
    
    setLoading(true);
    try {
      const res = await api.batchPredict(file);
      setResults(res);
    } catch (e) {
      console.error(e);
      alert("Error processing batch dataset.");
    }
    setLoading(false);
  };

  const handleExport = () => {
    if (!results.length) return;
    const headers = Object.keys(results[0]).join(',');
    const csvContent = [
      headers,
      ...results.map(row => Object.values(row).map(val => `"${val}"`).join(','))
    ].join('\n');
    
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", "batch_predictions.csv");
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const stats = useMemo(() => {
    if (!results.length) return null;
    const total = results.length;
    const high = results.filter(r => r.risk_band === 'HIGH').length;
    const moderate = results.filter(r => r.risk_band === 'MODERATE').length;
    const low = results.filter(r => r.risk_band === 'LOW').length;
    const avgProb = results.reduce((acc, curr) => acc + curr.fraud_probability, 0) / total;
    
    // Top risk factors aggregation
    const factorCounts: Record<string, number> = {};
    results.forEach(r => {
      factorCounts[r.top_factor] = (factorCounts[r.top_factor] || 0) + 1;
    });
    
    const topFactors = Object.entries(factorCounts).sort((a, b) => b[1] - a[1]).slice(0, 5);

    return { total, high, moderate, low, avgProb, topFactors };
  }, [results]);

  return (
    <div className="animate-fade-in">
      <h2>Batch Analysis</h2>
      <p style={{color: 'var(--text-secondary)', marginBottom: '24px'}}>
        Upload a CSV/Parquet dataset of applications. The system will vector-process the entire batch through the frozen Phase 3 pipeline.
      </p>

      <div className="glass-panel" style={{marginBottom: '24px'}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
          <div>
            <h3>Upload Batch Dataset</h3>
            <input type="file" accept=".csv,.parquet" onChange={handleFileUpload} disabled={loading} style={{marginTop: '16px'}} />
          </div>
          {results.length > 0 && (
            <button className="btn btn-primary" onClick={handleExport}>
              Export CSV
            </button>
          )}
        </div>
        {loading && <p style={{marginTop: '12px', color: 'var(--accent-primary)'}}>Processing batch...</p>}
      </div>

      {stats && (
        <>
          <div className="grid-3" style={{marginBottom: '24px'}}>
            <div className="glass-panel">
              <p className="input-label">Total Applications</p>
              <h1>{stats.total.toLocaleString()}</h1>
            </div>
            <div className="glass-panel">
              <p className="input-label">High Risk (Flagged)</p>
              <h1 style={{color: 'var(--danger)'}}>{stats.high.toLocaleString()}</h1>
            </div>
            <div className="glass-panel">
              <p className="input-label">Average Risk Score</p>
              <h1>{(stats.avgProb * 100).toFixed(2)}%</h1>
            </div>
          </div>

          <div className="grid-2" style={{marginBottom: '24px'}}>
            <div className="glass-panel">
              <h3>Risk Distribution</h3>
              <div style={{marginTop: '16px', display: 'flex', flexDirection: 'column', gap: '12px'}}>
                <div>
                  <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '4px'}}>
                    <span>Low Risk</span>
                    <span>{((stats.low / stats.total) * 100).toFixed(1)}%</span>
                  </div>
                  <div style={{background: 'rgba(255,255,255,0.1)', height: '8px', borderRadius: '4px'}}>
                    <div style={{background: 'var(--success)', height: '100%', borderRadius: '4px', width: `${(stats.low / stats.total) * 100}%`}}></div>
                  </div>
                </div>
                <div>
                  <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '4px'}}>
                    <span>Moderate Risk</span>
                    <span>{((stats.moderate / stats.total) * 100).toFixed(1)}%</span>
                  </div>
                  <div style={{background: 'rgba(255,255,255,0.1)', height: '8px', borderRadius: '4px'}}>
                    <div style={{background: 'var(--warning)', height: '100%', borderRadius: '4px', width: `${(stats.moderate / stats.total) * 100}%`}}></div>
                  </div>
                </div>
                <div>
                  <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '4px'}}>
                    <span>High Risk</span>
                    <span>{((stats.high / stats.total) * 100).toFixed(1)}%</span>
                  </div>
                  <div style={{background: 'rgba(255,255,255,0.1)', height: '8px', borderRadius: '4px'}}>
                    <div style={{background: 'var(--danger)', height: '100%', borderRadius: '4px', width: `${(stats.high / stats.total) * 100}%`}}></div>
                  </div>
                </div>
              </div>
            </div>

            <div className="glass-panel">
              <h3>Top Risk Factors (Global)</h3>
              <table style={{width: '100%', textAlign: 'left', borderCollapse: 'collapse', marginTop: '16px'}}>
                <thead>
                  <tr>
                    <th style={{padding: '8px', borderBottom: '1px solid var(--glass-border)'}}>Feature</th>
                    <th style={{padding: '8px', borderBottom: '1px solid var(--glass-border)'}}>Occurrences as Top Factor</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.topFactors.map(([factor, count]) => (
                    <tr key={factor}>
                      <td style={{padding: '8px', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>{factor}</td>
                      <td style={{padding: '8px', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>{count.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="glass-panel">
            <h3>Case Explorer (Sample of 100)</h3>
            <table style={{width: '100%', textAlign: 'left', borderCollapse: 'collapse', marginTop: '16px'}}>
              <thead>
                <tr>
                  <th style={{padding: '12px 8px', borderBottom: '1px solid var(--glass-border)'}}>Index</th>
                  <th style={{padding: '12px 8px', borderBottom: '1px solid var(--glass-border)'}}>Probability</th>
                  <th style={{padding: '12px 8px', borderBottom: '1px solid var(--glass-border)'}}>Risk Band</th>
                  <th style={{padding: '12px 8px', borderBottom: '1px solid var(--glass-border)'}}>Decision</th>
                  <th style={{padding: '12px 8px', borderBottom: '1px solid var(--glass-border)'}}>Top Factor</th>
                </tr>
              </thead>
              <tbody>
                {results.slice(0, 100).map((row, idx) => (
                  <tr key={idx}>
                    <td style={{padding: '12px 8px', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>#{idx}</td>
                    <td style={{padding: '12px 8px', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>{(row.fraud_probability * 100).toFixed(2)}%</td>
                    <td style={{padding: '12px 8px', borderBottom: '1px solid rgba(255,255,255,0.05)', color: row.risk_band === 'HIGH' ? 'var(--danger)' : row.risk_band === 'MODERATE' ? 'var(--warning)' : 'var(--success)'}}>{row.risk_band}</td>
                    <td style={{padding: '12px 8px', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>{row.decision}</td>
                    <td style={{padding: '12px 8px', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>{row.top_factor}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
