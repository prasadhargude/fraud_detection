import axios from 'axios';

const API_URL = 'http://localhost:8000';

export interface Explanation {
    feature: string;
    direction: 'higher' | 'lower';
    description: string;
}

export interface PredictionResponse {
    fraud_probability: number;
    threshold: number;
    risk_band: 'LOW' | 'MODERATE' | 'HIGH';
    decision: 'APPROVE' | 'REVIEW' | 'FLAG';
    explanations: Explanation[];
}

export const api = {
    getHealth: async () => {
        const res = await axios.get(`${API_URL}/health`);
        return res.data;
    },
    getModelInfo: async () => {
        const res = await axios.get(`${API_URL}/model-info`);
        return res.data;
    },
    predict: async (payload: Record<string, any>): Promise<PredictionResponse> => {
        const res = await axios.post(`${API_URL}/predict`, { payload });
        return res.data;
    },
    batchPredict: async (file: File): Promise<any[]> => {
        const formData = new FormData();
        formData.append("file", file);
        const res = await axios.post(`${API_URL}/batch-predict`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        });
        return res.data;
    },
    evaluate: async (file: File): Promise<any> => {
        const formData = new FormData();
        formData.append("file", file);
        const res = await axios.post(`${API_URL}/evaluate`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        });
        return res.data;
    }
};
