import { useState } from 'react';
import { api } from '../services/api';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export function DatasetEvaluationPage() {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<any>(null);

  const handleFileUpload = async (e: any) => {
    const file = e.target.files[0];
    if (!file) return;
    
    setLoading(true);
    try {
      const res = await api.evaluate(file);
      setData(res);
    } catch (e) {
      console.error(e);
      alert("Error evaluating dataset. Ensure it has a 'fraud_bool' column.");
    }
    setLoading(false);
  };

  return (
    <div className="animate-fade-in">
      <h2>Dataset Evaluation</h2>
      <p style={{color: 'var(--text-secondary)', marginBottom: '24px'}}>
        Upload the frozen Phase 3 Test Set to calculate actual ground-truth metrics, proving inference generalization.
      </p>

      <div className="glass-panel" style={{marginBottom: '24px'}}>
        <h3>Upload Labeled Dataset</h3>
        <input type="file" accept=".csv,.parquet" onChange={handleFileUpload} disabled={loading} style={{marginTop: '16px'}} />
        {loading && <p style={{marginTop: '12px', color: 'var(--accent-primary)'}}>Evaluating dataset...</p>}
      </div>

      {data && (
        <>
          <div className="grid-3" style={{marginBottom: '24px'}}>
            <div className="glass-panel" style={{textAlign: 'center'}}>
              <p className="input-label">AUPRC</p>
              <h1>{data.metrics.auprc.toFixed(4)}</h1>
            </div>
            <div className="glass-panel" style={{textAlign: 'center'}}>
              <p className="input-label">ROC-AUC</p>
              <h1>{data.metrics.roc_auc.toFixed(4)}</h1>
            </div>
            <div className="glass-panel" style={{textAlign: 'center'}}>
              <p className="input-label">Recall (TPR)</p>
              <h1>{(data.metrics.tpr * 100).toFixed(2)}%</h1>
            </div>
            <div className="glass-panel" style={{textAlign: 'center'}}>
              <p className="input-label">FPR</p>
              <h1>{(data.metrics.fpr * 100).toFixed(2)}%</h1>
            </div>
            <div className="glass-panel" style={{textAlign: 'center'}}>
              <p className="input-label">Precision</p>
              <h1>{(data.metrics.precision * 100).toFixed(2)}%</h1>
            </div>
            <div className="glass-panel" style={{textAlign: 'center', background: 'rgba(59, 130, 246, 0.1)'}}>
              <p className="input-label" style={{color: 'var(--accent-primary)'}}>VALIDATED THRESHOLD</p>
              <h1 style={{color: 'var(--accent-primary)'}}>{data.threshold}</h1>
            </div>
          </div>

          <div className="grid-2">
            <div className="glass-panel">
              <h3>Confusion Matrix</h3>
              <table style={{width: '100%', textAlign: 'center', marginTop: '16px', borderCollapse: 'collapse'}}>
                <thead>
                  <tr>
                    <th></th>
                    <th style={{padding: '8px', borderBottom: '1px solid var(--glass-border)'}}>Actual Legit</th>
                    <th style={{padding: '8px', borderBottom: '1px solid var(--glass-border)'}}>Actual Fraud</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td style={{padding: '8px', borderRight: '1px solid var(--glass-border)', fontWeight: 'bold'}}>Predicted Legit</td>
                    <td style={{padding: '8px'}}>{data.metrics.tn.toLocaleString()}</td>
                    <td style={{padding: '8px'}}>{data.metrics.fn.toLocaleString()}</td>
                  </tr>
                  <tr>
                    <td style={{padding: '8px', borderRight: '1px solid var(--glass-border)', fontWeight: 'bold'}}>Predicted Fraud</td>
                    <td style={{padding: '8px'}}>{data.metrics.fp.toLocaleString()}</td>
                    <td style={{padding: '8px'}}>{data.metrics.tp.toLocaleString()}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="glass-panel">
              <h3>Precision-Recall Curve</h3>
              <div style={{height: '250px', width: '100%'}}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.pr_curve}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                    <XAxis dataKey="x" type="number" domain={[0, 1]} tick={{fill: 'var(--text-secondary)'}} />
                    <YAxis type="number" domain={[0, 1]} tick={{fill: 'var(--text-secondary)'}} />
                    <Tooltip contentStyle={{backgroundColor: 'var(--bg-primary)', border: '1px solid var(--glass-border)'}} />
                    <Line type="monotone" dataKey="y" stroke="var(--accent-primary)" dot={false} strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
