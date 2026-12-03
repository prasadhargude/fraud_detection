import { describe, it, expect } from 'vitest';
import { fraudApi } from '../services/endpoints';
import { API_BASE_URL } from '../services/apiClient';

describe('Endpoints URL and Parameters mapping', () => {
  it('generates correct scored CSV download URL', () => {
    const url = fraudApi.getScoredCsvUrl('ds_sample_123');
    expect(url).toBe(`${API_BASE_URL}/datasets/ds_sample_123/download/scored-csv`);
  });

  it('generates correct report HTML and CSV export URLs', () => {
    const htmlUrl = fraudApi.getReportHtmlUrl('rep_audit_999');
    const csvUrl = fraudApi.getReportCsvUrl('rep_audit_999');

    expect(htmlUrl).toBe(`${API_BASE_URL}/reports/rep_audit_999/download/html`);
    expect(csvUrl).toBe(`${API_BASE_URL}/reports/rep_audit_999/download/csv`);
  });
});
