from fastapi.testclient import TestClient
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.app import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    print("[SUCCESS] /health endpoint")

def test_model_info():
    response = client.get("/model-info")
    assert response.status_code == 200
    assert "model_type" in response.json()
    print("[SUCCESS] /model-info endpoint")
    
def test_predict():
    import pandas as pd
    raw_df = pd.read_csv('data/raw/Base.csv', nrows=1)
    raw_dict = raw_df.iloc[0].to_dict()
    
    response = client.post("/predict", json={"payload": raw_dict})
    assert response.status_code == 200
    data = response.json()
    assert "fraud_probability" in data
    assert "decision" in data
    assert "explanations" in data
    print("[SUCCESS] /predict endpoint")

if __name__ == '__main__':
    test_health()
    test_model_info()
    test_predict()
