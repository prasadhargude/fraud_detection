import { useState } from 'react';
import { LayoutDashboard, FileSearch, Database, Activity, ScanSearch } from 'lucide-react';
import { SingleCasePage } from './pages/SingleCasePage';
import { BatchAnalysisPage } from './pages/BatchAnalysisPage';
import { DatasetEvaluationPage } from './pages/DatasetEvaluationPage';
import { DriftDashboardPage } from './pages/DriftDashboardPage';

function App() {
  const [activeTab, setActiveTab] = useState('single');

  return (
    <div className="layout">
      <aside className="sidebar">
        <h2>🛡️ AntiFraud Analytics</h2>
        <div className="nav-links">
          <a href="#" className={`nav-link ${activeTab === 'single' ? 'active' : ''}`} onClick={() => setActiveTab('single')}>
            <ScanSearch size={20} />
            Single Case
          </a>
          <a href="#" className={`nav-link ${activeTab === 'batch' ? 'active' : ''}`} onClick={() => setActiveTab('batch')}>
            <Database size={20} />
            Batch Analysis
          </a>
          <a href="#" className={`nav-link ${activeTab === 'evaluate' ? 'active' : ''}`} onClick={() => setActiveTab('evaluate')}>
            <FileSearch size={20} />
            Dataset Evaluation
          </a>
          <a href="#" className={`nav-link ${activeTab === 'drift' ? 'active' : ''}`} onClick={() => setActiveTab('drift')}>
            <Activity size={20} />
            Drift Monitoring
          </a>
        </div>
      </aside>

      <main className="main-content">
        {activeTab === 'single' && <SingleCasePage />}
        {activeTab === 'batch' && <BatchAnalysisPage />}
        {activeTab === 'evaluate' && <DatasetEvaluationPage />}
        {activeTab === 'drift' && <DriftDashboardPage />}
      </main>
    </div>
  );
}

export default App;
