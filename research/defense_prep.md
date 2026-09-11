# Viva / Defense Preparation

## Dataset

**Why BAF (Bank Account Fraud)?**
*Answer:* BAF represents a modern, adversarial classification problem. Unlike static datasets (e.g., Iris or Housing), fraud behavior actively evolves to evade detection, making it an excellent candidate for researching temporal distribution shifts and severe class imbalances in a realistic financial context.

**Why is fraud detection difficult?**
*Answer:* It suffers from non-stationary distributions (concept drift) and massive class imbalance. The model must find an extremely narrow discriminative boundary without suffocating legitimate customers with false alarms (high precision requirement).

**Why is the dataset imbalanced?**
*Answer:* Fraud is inherently a rare event. In our dataset, fraud prevalence naturally fluctuates between 0.96% and 1.40%, meaning over 99% of applications are legitimate.

**What does `-1` mean?**
*Answer:* `-1` is a deliberate sentinel value inserted by the data collectors, representing "missing" or "unavailable" data (e.g., missing previous address). 

**Why can't you simply delete those values?**
*Answer:* Our Phase 2 Statistical EDA proved that the *absence* of information is highly correlated with fraudulent behavior (fraudsters often omit details). Deleting these rows or using mean imputation would destroy this adversarial signal. Therefore, we explicitly decomposed `-1` into missingness indicators and then imputed the numerical columns to preserve the signal.

---

## Methodology

**Why chronological splitting?**
*Answer:* Fraud behavior evolves over time. A chronological split perfectly mimics a production environment where we train on the past and predict the future, capturing natural concept drift.

**Why not random splitting?**
*Answer:* Random splitting (e.g., 80/20) on temporal data causes "data leakage." It allows the model to randomly peek at future adversarial patterns during training, leading to over-optimistic performance estimates. We empirically proved this in our ablation study (AUPRC 0.1601 Random vs 0.1677 Temporal).

**Why AUPRC instead of accuracy?**
*Answer:* Because the dataset is ~99% legitimate, a naive model that predicts "Not Fraud" for everyone would achieve 99% accuracy but catch 0 frauds. Precision-Recall focuses explicitly on the minority positive class. AUPRC measures how well we retrieve frauds (Recall) without drowning in false alarms (Precision).

**Why didn't SMOTENC help?**
*Answer:* Synthetic oversampling algorithms like SMOTENC force the model to build artificial boundaries around interpolated minority points. In severe tabular fraud, this blurs the tight decision boundary, devastating precision. Our experiment proved No Balancing (0.155) outperformed SMOTENC (0.100).

**Why did LightGBM win?**
*Answer:* LightGBM handles non-linear relationships efficiently, splits continuous features at incredible speeds via histograms, and synergizes beautifully with our ordinal-encoded preprocessed representation, providing the strongest combination of predictive performance and computational efficiency.

**Why was `month` excluded as a model feature?**
*Answer:* Including `month` would allow the model to memorize chronological boundaries rather than learning the underlying behavioral patterns of the fraud. When deploying to Month 8 (production), the model wouldn't know what to do with a new `month` value.

---

## Results

**What does AUPRC 0.1805 actually mean?**
*Answer:* It is the Area Under the Precision-Recall Curve. It indicates that across all possible thresholds, the model maintains a strong balance of retrieving actual frauds while keeping the false discovery rate manageable, significantly outperforming a random guess baseline of ~0.01.

**What does ROC-AUC 0.8905 mean?**
*Answer:* It means there is an 89.05% chance that the model will score a randomly chosen fraudulent application higher than a randomly chosen legitimate application. It demonstrates excellent rank-ordering capability.

**Why is recall only 51.15%?**
*Answer:* Catching 100% of fraud would require flagging nearly every transaction, destroying the customer experience. 51.15% represents the operational sweet spot where we intercept over half the fraud while strictly limiting false alarms.

**Why is FPR 4.49%?**
*Answer:* False Positive Rate measures the percentage of legitimate customers wrongly flagged. We targeted ~5% based on business tolerance for friction. The model achieved 4.49% on the frozen test set, meaning less than 1 in 20 good customers are inconvenienced.

**Why was threshold 0.0348 selected?**
*Answer:* We empirically calculated the probability thresholds exclusively on the Validation Set (Months 4-5) to locate the exact cut-off that yielded a ~5% FPR. This threshold was then blindly applied to the Test set to prove generalization.

---

## Explainability

**What is SHAP?**
*Answer:* SHapley Additive exPlanations. It applies cooperative game theory to distribute the "payout" (the final probability prediction) among the "players" (the features), allowing instance-level interpretability.

**What does a positive SHAP contribution mean?**
*Answer:* A positive SHAP value pushes the model's output higher in log-odds space, meaning that specific feature value increased the model's suspicion of fraud for that specific application.

**Is SHAP causal?**
*Answer:* No. SHAP explains the *model's behavior*, not the *real world*. It shows what the model relied on to make a decision, which relies on correlation.

**Why shouldn't you say "this feature caused fraud"?**
*Answer:* Because the model only observes associations. For example, a missing phone number doesn't *cause* someone to be a fraudster; it is merely highly *associated* with fraudulent behavior.

---

## Deployment

**Why FastAPI?**
*Answer:* It is a modern, high-performance, asynchronous Python web framework perfectly suited for deploying stateless ML inference pipelines as JSON APIs.

**Why React?**
*Answer:* It allows us to decouple the backend ML logic from the frontend presentation. React provides a reactive, state-driven dashboard that consumes the FastAPI endpoints seamlessly.

**Why not Streamlit?**
*Answer:* Streamlit tightly couples the ML logic with the UI. Separating them into an API (FastAPI) and a client (React) represents an enterprise-grade microservice architecture.

**Why must preprocessing be identical?**
*Answer:* If the live application preprocesses missing values or categoricals even slightly differently than the training pipeline, the model will receive a feature distribution it has never seen (Training-Serving Skew), catastrophically degrading accuracy.

**How did you prove inference parity?**
*Answer:* I wrote a mathematical test script that passed 1,000 raw JSON applications through the FastAPI pipeline and compared the output probabilities against the historical Phase 3 Notebook outputs. The maximum absolute difference was precisely 0.0000000.

---

## Monitoring

**What is PSI?**
*Answer:* Population Stability Index. It is a statistical metric that measures how much the distribution of a feature has shifted between a reference dataset and a new dataset.

**Why use Months 0–3 as the baseline?**
*Answer:* Months 0-3 constitute the Training Set. The model's logic is explicitly anchored to the distributions observed in those months. Drift must be measured against what the model originally "learned."

**What's the difference between data drift and performance drift?**
*Answer:* Data drift (tracked by PSI) occurs when the input features change (e.g., age distributions shift). Performance drift occurs when the actual ground-truth metrics (AUPRC, Recall) degrade. Data drift can be measured instantly; performance drift requires waiting for delayed ground-truth labels.

**What happens when fraud labels arrive later?**
*Answer:* The system's `PerformanceMonitor` ingests those delayed labels, evaluating the model's historical predictions to track true AUPRC, FPR, and TPR decay over time, signaling when retraining is necessary.
