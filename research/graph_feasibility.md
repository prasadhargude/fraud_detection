# Graph ML Feasibility Assessment
## Bank Account Fraud Detection — Phase 1 Output

> **Date**: September 2026
> **Dataset**: BAF Base.csv (1,000,000 observations, 32 columns)
> **Purpose**: Determine whether a meaningful graph structure can be constructed from BAF data, and whether Graph ML would add genuine value.

---

## 1. What Makes a Graph Meaningful?

A graph is meaningful for ML if:
1. **Entities naturally repeat** — the same entity (device, email, phone, address) appears in multiple observations
2. **Edges carry information** — sharing an entity is a behaviorally meaningful connection (not random)
3. **The graph is not trivially dense** — not every node is connected to every other
4. **The connection is causally plausible** — fraudsters sharing a device is a real signal; two random people using the same ISP is not

---

## 2. Entity Types Investigated

### 2.1 Device (device_distinct_emails_8w)

| Property | Value |
|----------|-------|
| Column | `device_distinct_emails_8w` |
| Meaning | Number of distinct emails used on the same device in last 8 weeks |
| Unique values | 4 (0, 1, 2, -1) |
| -1 interpretation | No device ID / anonymous device |

**Assessment**: This column tells us *how many* emails were used on a device, but **does not expose a device identifier**. We cannot use it to directly link Application A and Application B via "shared device" — we only know a device had N emails, not *which* device.

**Graph construction**: ❌ Not directly possible without a device ID column.

---

### 2.2 Email Domain (email_is_free)

| Property | Value |
|----------|-------|
| Column | `email_is_free` |
| Meaning | Whether email is from a free provider (binary) |
| Unique values | 2 (0, 1) |

**Assessment**: Binary flag. Not an identifier. Cannot link specific applications via email. We don't have email addresses or domains.

**Graph construction**: ❌ Cannot construct edges.

---

### 2.3 Zip Code (zip_count_4w)

| Property | Value |
|----------|-------|
| Column | `zip_count_4w` |
| Meaning | Count of applications at same zip code in last 4 weeks |
| Unique values | 6,306 |

**Assessment**: This is an aggregation count, not the zip code itself. We cannot identify *which* zip code, only that N applications were made from it.

**Graph construction**: ❌ Count feature, not identifier. Cannot link specific applications.

---

### 2.4 Bank Branch (bank_branch_count_8w)

| Property | Value |
|----------|-------|
| Column | `bank_branch_count_8w` |
| Meaning | Count of applications at same bank branch in last 8 weeks |
| Unique values | 2,326 |

**Assessment**: Same problem — aggregation count, not branch identifier. Cannot identify which branch, only how busy it was.

**Graph construction**: ❌ Count feature only.

---

### 2.5 Date of Birth / Emails (date_of_birth_distinct_emails_4w)

| Property | Value |
|----------|-------|
| Column | `date_of_birth_distinct_emails_4w` |
| Meaning | Distinct emails from applicants sharing the same date of birth in last 4 weeks |
| Unique values | 40 (0–39) |

**Assessment**: This is the most interesting feature from a graph perspective. It implicitly links applicants who share the same date of birth. However:
- We don't know the actual date of birth (it's used as a linking key but not stored)
- We only know the count, not which other applicants share the DOB
- We cannot reconstruct the DOB-based graph without the original date of birth

**Graph construction**: ❌ Without DOB identifiers, we cannot create edges between specific observations.

---

### 2.6 Phone (phone_home_valid, phone_mobile_valid)

| Property | Value |
|----------|-------|
| Columns | `phone_home_valid`, `phone_mobile_valid` |
| Meaning | Whether phone number is valid (binary) |
| Unique values | 2 each |

**Assessment**: Binary validation flags. No phone numbers exposed. Cannot link applications.

**Graph construction**: ❌ No identifier available.

---

### 2.7 Application Channel + Time (source, month)

| Property | Value |
|----------|-------|
| Columns | `source`, `month` |
| Meaning | Channel (INTERNET/TELEAPP) and time period |

**Assessment**: Grouping by channel+month gives sets of applications made via the same channel in the same month — but this is a crude, spurious connection. There is no behavioral reason why two internet applications in month 3 should be connected in a fraud graph.

**Graph construction**: ⚠️ Technically possible but semantically meaningless for fraud detection.

---

### 2.8 Velocity Features (velocity_6h, velocity_24h, velocity_4w)

**Assessment**: These are aggregation counts representing application volume. They imply that the current application occurred within a burst of activity — which is a **tabular feature**, not a graph edge. The underlying applications causing the velocity count are not identifiable.

**Graph construction**: ❌ Aggregation, not identifier.

---

## 3. Summary Table

| Entity Type | Column(s) | Has Identifier? | Can Create Edges? | Assessment |
|-------------|-----------|-----------------|-------------------|-----------|
| Device | `device_distinct_emails_8w` | ❌ (count only) | ❌ | Not possible |
| Email provider | `email_is_free` | ❌ (binary flag) | ❌ | Not possible |
| Zip code | `zip_count_4w` | ❌ (count only) | ❌ | Not possible |
| Bank branch | `bank_branch_count_8w` | ❌ (count only) | ❌ | Not possible |
| Date of birth | `date_of_birth_distinct_emails_4w` | ❌ (count only) | ❌ | Not possible |
| Phone | `phone_home_valid`, `phone_mobile_valid` | ❌ (binary flags) | ❌ | Not possible |
| Channel + time | `source`, `month` | ⚠️ | ⚠️ Spurious | Semantically meaningless |
| Application ID | No ID column exposed | ❌ | ❌ | Not possible |

---

## 4. Why the BAF Dataset Resists Graph Construction

The BAF dataset was specifically designed with **privacy preservation** as a core constraint. The authors:

1. **Removed direct identifiers**: No applicant ID, device ID, email address, phone number, or physical address is present in the dataset.
2. **Replaced identifiers with aggregations**: Instead of exposing the device ID, they computed *how many emails were used on that device*. The linking key (device ID) is destroyed.
3. **Applied Laplacian noise and categorization**: Even the demographic variables (age, income) were binned and noised before GAN training, making precise individual identification impossible.

This was a deliberate design decision to protect the privacy of applicants from the original dataset. As a side effect, it makes direct entity-entity graph construction impossible.

---

## 5. Could a Synthetic Graph Be Constructed?

Technically, one could construct a synthetic graph by:
- Creating nodes for each application
- Creating edges between applications that have the same values on certain features (e.g., same `customer_age` + same `employment_status` + same `housing_status`)
- Treating applicants with identical feature combinations as "connected"

**Why this would be wrong**:
- The connections would be **spurious** — having the same age and employment status as another applicant does not mean they are behaviorally connected
- In a real fraud graph (like a transaction network), edges represent actual interactions (shared device, same IP, same phone number). BAF edges would represent demographic coincidence.
- This would introduce **data leakage from the graph structure** — applications sharing rare feature combinations would appear more "connected" and potentially inflate model performance artificially

**Decision**: Constructing a synthetic graph would be methodologically unsound and should NOT be done.

---

## 6. Alternatives — External Graph Datasets

If Graph ML is a research priority, two well-established alternatives exist:

### Option A — Elliptic++ Bitcoin Transaction Graph
- **Type**: Real transaction graph (Bitcoin blockchain)
- **Nodes**: Transactions and entities (wallet addresses)
- **Edges**: Bitcoin transactions (actual transfers)
- **Labels**: Illicit / licit / unknown
- **Scale**: 203K+ transactions, 43 features
- **Reference**: Bellei et al., 2022 — actual financial crime graph
- **Advantage**: Genuine graph structure (real blockchain edges)
- **Use**: Could be a standalone Graph ML experiment alongside BAF tabular experiments

### Option B — IEEE-CIS Fraud Detection (with merchant-customer graph)
- **Type**: Financial transaction fraud
- **Graph**: Customer → Merchant bipartite graph
- **Scale**: ~590K transactions
- **Advantage**: Can construct customer-merchant graph from transaction data

---

## 7. Final Decision

```
╔══════════════════════════════════════════════════════════════╗
║           GRAPH ML FEASIBILITY DECISION                     ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  BAF dataset:  GRAPH ML NOT FEASIBLE                        ║
║                                                              ║
║  Reason: Privacy-by-design removed all entity identifiers.  ║
║  Aggregation counts replace graph-constructing identifiers.  ║
║  No meaningful entity-entity edges can be created.          ║
║                                                              ║
║  Recommendation:                                             ║
║  1. Treat BAF as a tabular dataset (primary experiments)    ║
║  2. Add Elliptic++ as a SEPARATE Graph ML experiment if     ║
║     Graph ML is a required component of the project         ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
```

### What this means for the project

| Track | Dataset | Approach |
|-------|---------|---------|
| **Primary track** | BAF Base.csv | Tabular ML (Logistic Regression, XGBoost, LightGBM) |
| **Fairness track** | BAF Variants I–V | Fairness analysis across demographic groups |
| **Graph ML track** (if required) | Elliptic++ | Genuine graph-based fraud detection as separate experiment |

The Graph ML track would allow us to answer RQ7 ("Can graph-based information improve fraud detection?") on a dataset where the question is actually meaningful — rather than forcing an artificial graph onto BAF.

---

## 8. Note on Aggregation Features as Implicit Graph Signals

While BAF does not support explicit graph construction, the **velocity and aggregation features serve as implicit graph signals**:

- `velocity_6h` = "how many other applications occurred near this one in time"
- `date_of_birth_distinct_emails_4w` = "how many other applicants share this applicant's birth date"
- `device_distinct_emails_8w` = "how active was this applicant's device"

These features **capture relational information without constructing an explicit graph**. In the fraud detection literature, this is known as **relational aggregation** and is a standard alternative to full Graph ML.

This means: the BAF dataset designers have already encoded the most important graph signals as tabular features. A GNN would need to reconstruct what the feature engineering already captured — making the marginal benefit of Graph ML on BAF low even if it were technically feasible.
