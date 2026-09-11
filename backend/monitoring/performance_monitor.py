from sklearn.metrics import (
    average_precision_score, 
    roc_auc_score, 
    confusion_matrix, 
    precision_score, 
    recall_score, 
    matthews_corrcoef
)
import numpy as np

class PerformanceMonitor:
    def __init__(self, threshold: float = 0.0348):
        self.threshold = threshold

    def evaluate_batch(self, y_true: np.ndarray, y_prob: np.ndarray) -> dict:
        """
        Evaluates a batch of labeled data against the predicted probabilities.
        """
        if len(y_true) == 0:
            return {}
            
        y_pred = (np.array(y_prob) >= self.threshold).astype(int)
        
        # Base metrics
        auprc = average_precision_score(y_true, y_prob)
        try:
            roc_auc = roc_auc_score(y_true, y_prob)
        except ValueError:
            # Handle cases with only one class in batch
            roc_auc = float('nan')
            
        precision = precision_score(y_true, y_pred, zero_division=0)
        recall = recall_score(y_true, y_pred, zero_division=0)
        mcc = matthews_corrcoef(y_true, y_pred)
        
        # Confusion matrix derived metrics
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        
        return {
            "AUPRC": float(auprc),
            "ROC-AUC": float(roc_auc),
            "Precision": float(precision),
            "TPR (Recall)": float(recall),
            "FPR": float(fpr),
            "MCC": float(mcc),
            "review_volume": int(tp + fp),
            "total_applications": len(y_true)
        }
