"""
Fraud Platform Analytics Package (Phase 3)
Modules:
  - DatasetManager: Secure CSV ingestion and preflight validation
  - BatchScorer: Asynchronous chunked batch scoring and CSV export
  - InvestigationService: Forensics and multi-source querying
  - OfflineEvaluator: Rigorous offline evaluation on verified ground truth
  - FeatureExplainer: Model-native TreeSHAP local and global explainability
  - GraphAnalyticsEngine: Bipartite account-merchant NetworkX analytics
  - ReportGenerator: Comprehensive HTML and CSV audit reporting
"""
from .dataset_manager import DatasetManager, DatasetValidationError
from .batch_scorer import BatchScorer
from .investigation import InvestigationService
from .evaluator import OfflineEvaluator, EvaluationError
from .explainer import FeatureExplainer
from .graph_analytics import GraphAnalyticsEngine
from .reporter import ReportGenerator

__all__ = [
    "DatasetManager",
    "DatasetValidationError",
    "BatchScorer",
    "InvestigationService",
    "OfflineEvaluator",
    "EvaluationError",
    "FeatureExplainer",
    "GraphAnalyticsEngine",
    "ReportGenerator",
]
