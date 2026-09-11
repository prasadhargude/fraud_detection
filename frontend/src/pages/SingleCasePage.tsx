import { useState } from 'react';
import { api, type PredictionResponse } from '../services/api';

export function SingleCasePage() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PredictionResponse | null>(null);
  
  const [form, setForm] = useState({
    customer_age: 35,
    income: 0.8,
    credit_risk_score: 150,
    velocity_24h: 120,
    device_os: "windows",
    housing_status: "BA"
  });

  const handleChange = (e: any) => {
    setForm({...form, [e.target.name]: e.target.value});
  };

  const handleSubmit = async () => {
    setLoading(true);
    try {
      const payload = {
          ...form,
          name_email_similarity: 0.5,
          prev_address_months_count: -1,
          current_address_months_count: 12,
          days_since_request: 0,
          intended_balcon_amount: 50,
          zip_count_4w: 1,
          velocity_6h: 50,
          velocity_4w: 4000,
          bank_branch_count_8w: 0,
          date_of_birth_distinct_emails_4w: 1,
          email_is_free: 1,
          phone_home_valid: 1,
          phone_mobile_valid: 1,
          bank_months_count: 15,
          has_other_cards: 0,
          proposed_credit_limit: 1500,
          foreign_request: 0,
          session_length_in_minutes: 5,
          keep_alive_session: 1,
          device_distinct_emails_8w: 1,
          payment_type: "AA",
          employment_status: "CA",
          source: "INTERNET"
      };
      
      const res = await api.predict(payload);
      setResult(res);
    } catch (e) {
      console.error(e);
      alert("Error generating prediction. Is the FastAPI backend running?");
    }
    setLoading(false);
  };

  return (
    <div className="animate-fade-in">
      <h2>Single Case Investigation</h2>
      <p style={{color: 'var(--text-secondary)', marginBottom: '24px'}}>Manually input an applicant's features to evaluate fraud risk and view instance-level SHAP explanations.</p>
      <div className="grid-2">
        <div className="glass-panel">
          <h3>Applicant Information</h3>
          <div className="input-group">
            <label className="input-label">Customer Age Bracket</label>
            <input type="number" name="customer_age" className="input-field" value={form.customer_age} onChange={handleChange} />
          </div>
          <div className="input-group">
            <label className="input-label">Income (Normalized)</label>
            <input type="number" step="0.1" name="income" className="input-field" value={form.income} onChange={handleChange} />
          </div>
          <div className="input-group">
            <label className="input-label">Credit Risk Score</label>
            <input type="number" name="credit_risk_score" className="input-field" value={form.credit_risk_score} onChange={handleChange} />
          </div>
          <div className="input-group">
            <label className="input-label">Velocity (24h)</label>
            <input type="number" name="velocity_24h" className="input-field" value={form.velocity_24h} onChange={handleChange} />
          </div>
          <button className="btn btn-primary" onClick={handleSubmit} disabled={loading} style={{width: '100%', marginTop: '16px'}}>
            {loading ? 'Analyzing...' : 'Analyze Application'}
          </button>
        </div>

        <div className="glass-panel" style={{display: 'flex', flexDirection: 'column', gap: '24px'}}>
          <h3>Risk Result</h3>
          {result ? (
            <>
              <div>
                <div style={{fontSize: '3rem', fontWeight: 700, color: result.risk_band === 'HIGH' ? 'var(--danger)' : result.risk_band === 'MODERATE' ? 'var(--warning)' : 'var(--success)'}}>
                  {(result.fraud_probability * 100).toFixed(2)}%
                </div>
                <p style={{color: 'var(--text-secondary)'}}>VALIDATED OPERATING THRESHOLD: {(result.threshold * 100).toFixed(2)}%</p>
              </div>
              <div style={{display: 'flex', gap: '16px'}}>
                 <div style={{background: 'rgba(255,255,255,0.05)', padding: '16px', borderRadius: '8px', flex: 1}}>
                    <p className="input-label">UI RISK BAND</p>
                    <h4>{result.risk_band}</h4>
                 </div>
                 <div style={{background: 'rgba(255,255,255,0.05)', padding: '16px', borderRadius: '8px', flex: 1}}>
                    <p className="input-label">DECISION</p>
                    <h4>{result.decision}</h4>
                 </div>
              </div>
              <div>
                <h4 style={{marginBottom: '16px'}}>Why this prediction? (SHAP)</h4>
                {result.explanations.map((exp, i) => (
                  <div key={i} style={{display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '12px', padding: '12px', background: 'rgba(0,0,0,0.2)', borderRadius: '8px'}}>
                    <div style={{color: exp.direction === 'higher' ? 'var(--danger)' : 'var(--success)', fontSize: '1.2rem', fontWeight: 'bold'}}>
                       {exp.direction === 'higher' ? '↑' : '↓'}
                    </div>
                    <div style={{fontSize: '0.9rem'}}>
                      {exp.description}
                    </div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div style={{display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-secondary)'}}>
              Submit an application to see risk analysis.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
