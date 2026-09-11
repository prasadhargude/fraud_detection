export function DriftDashboardPage() {
  return (
    <div className="animate-fade-in">
      <h2>System Monitoring & Drift</h2>
      <p style={{color: 'var(--text-secondary)', marginBottom: '24px'}}>
        Tracking data drift using Population Stability Index (PSI) against the Training baseline (Months 0-3).
      </p>
      
      <div className="grid-3" style={{marginBottom: '32px'}}>
         <div className="glass-panel">
            <h3>Test Set FPR</h3>
            <h1 style={{color: 'var(--success)'}}>4.49%</h1>
            <p className="input-label">Locked Target: ~5.00%</p>
         </div>
         <div className="glass-panel">
            <h3>Test Set TPR</h3>
            <h1 style={{color: 'var(--accent-primary)'}}>51.15%</h1>
            <p className="input-label">Recall on Fraud</p>
         </div>
         <div className="glass-panel">
            <h3>AUPRC</h3>
            <h1>0.1805</h1>
            <p className="input-label">Area Under PR Curve</p>
         </div>
      </div>
      
      <div className="glass-panel">
         <h3>Feature Drift (Simulated)</h3>
         <table style={{width: '100%', textAlign: 'left', borderCollapse: 'collapse', marginTop: '16px'}}>
            <thead>
               <tr style={{borderBottom: '1px solid var(--glass-border)'}}>
                 <th style={{padding: '12px 0'}}>Feature</th>
                 <th style={{padding: '12px 0'}}>PSI Score</th>
                 <th style={{padding: '12px 0'}}>Status</th>
               </tr>
            </thead>
            <tbody>
               <tr>
                 <td style={{padding: '12px 0', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>customer_age</td>
                 <td style={{padding: '12px 0', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>0.04</td>
                 <td style={{padding: '12px 0', borderBottom: '1px solid rgba(255,255,255,0.05)', color: 'var(--success)'}}>Stable</td>
               </tr>
               <tr>
                 <td style={{padding: '12px 0', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>velocity_24h</td>
                 <td style={{padding: '12px 0', borderBottom: '1px solid rgba(255,255,255,0.05)'}}>0.14</td>
                 <td style={{padding: '12px 0', borderBottom: '1px solid rgba(255,255,255,0.05)', color: 'var(--warning)'}}>Moderate change</td>
               </tr>
            </tbody>
         </table>
      </div>
    </div>
  );
}
