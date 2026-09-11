# Architecture Diagrams

## Figure 1: Research Lifecycle Flowchart

```mermaid
graph TD
    A[Phase 1: Understand] -->|Dataset, Problem Definition| B(Phase 2: Investigate)
    B -->|Cleaning, Statistical EDA| C(Phase 3: Validate)
    C -->|Temporal CV, Model Comparison| D(Phase 4: Operationalize)
    D -->|Inference Parity, FastAPI, React| E[FINAL RESEARCH PROTOTYPE]
```

## Figure 9: Technical Deployment Architecture

```mermaid
graph TD
    UI[React Dashboard] -->|Applicant JSON| API[FastAPI Backend]
    API --> PIPELINE[FraudPredictor]
    PIPELINE -->|1. Mappings| PREP[Phase 2 Preprocessing Rules]
    PREP -->|2. Features| MODEL[Frozen LightGBM]
    MODEL -->|3. Probabilities| SCORER[Risk Scorer]
    MODEL -->|4. Log-Odds| SHAP[shap.TreeExplainer]
    SCORER -->|Threshold 0.0348| UI
    SHAP --> UI
    PREP -->|Monitoring| PSI[Drift Monitor]
```
