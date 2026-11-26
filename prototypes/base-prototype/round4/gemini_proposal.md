To reduce the false-split rate (FSR) while maintaining precision, we must transition from a "pairwise-only" scoring model to a "context-aware" model that treats single-character account differences and strong co-location (shared address/phone) as high-confidence evidence of identity.

### 1. Proposed Scorer Changes (Ranked by FSR Impact)

#### A. The "Near-Miss Account" Feature (High Impact)
*   **Mechanism:** Create a new binary feature `near_miss_account` (weight: 12). If `same_account == 0` AND EditDistance(account_a, account_b) == 1, set to 1.
*   **Fixes:** All 5 cases. In these instances, the 10-point loss from `same_account` is replaced by a 12-point gain, pushing scores from ~14-15 to ~16-17, clearing the `T_high` threshold.
*   **Precision Risk:** Low, provided the edit distance is strictly 1. The danger is merging different entities with typos in account numbers. **Bound:** Only enable this feature if `address_token_jaccard >= 0.8` AND `same_phone == 1`.
*   **Validation:** Tune `T_high` on the dev set to accommodate the score shift; ensure F1 on multi-entity components remains stable.

#### B. Phone-Hub Suppression (Precision Protector)
*   **Mechanism:** Identify "Hub Phones" (phones appearing in > N components). For these specific numbers, reduce `same_phone` weight from 8 to 2.
*   **Fixes:** Protects against "Poison Bridges" that might be inadvertently merged if we lower thresholds.
*   **Precision Risk:** If N is too high, we lose legitimate signals. **Bound:** Set N at the 99.5th percentile of frequency.
*   **Validation:** Verify that FSR on controls does not increase when `same_phone` is attenuated for hubs.

#### C. Adaptive Thresholding for "Strong Context"
*   **Mechanism:** If `address_token_jaccard == 1.0` and `same_phone == 1`, lower `T_high` to 13.
*   **Fixes:** 1, 3, 4, 5 (all have high context).
*   **Precision Risk:** High. You risk merging different entities at the same address (e.g., apartments). **Bound:** Only apply this if `name_token_jaccard > 0.4`.

---

### 2. Revised Tuning Objective
The current objective ignores the structural integrity of the components. Replace it with a **Cost-Sensitive Multi-Objective**:

$$Objective = F1_{pairwise} - \lambda \cdot \max(0, FSR_{control} - 0.05)$$

Where $\lambda \approx 2.0$. This forces the grid search to treat FSR deviations above 5% as a significant penalty, effectively pushing the optimizer to find a `T_high` that captures the "near-miss account" cases without triggering the poison bridges.

---

### 3. Clustering Architecture: Connected Components (CC) vs. Alternatives

**Recommendation:** Maintain **Single-Linkage CC**, but augment it with a **"Post-Clustering Merge-Back"** pass.

*   **Failure Mode of current CC:** It creates "islands" (the 5 split-off cases).
*   **Failure Mode of Alternative (e.g., DBSCAN/Average Linkage):** Agglomerative methods often merge poison bridges because the "bridge" record has a high score to both real entities, eventually chaining them together.
*   **The Fix (Merge-Back):**
    1.  Perform initial CC clustering.
    2.  For components $C_1, C_2$ where $C_1$ is a single record: If there exists a pair $(r_1 \in C_1, r_2 \in C_2)$ where `near_miss_account == 1` AND `address_token_jaccard == 1.0`, merge $C_1$ into $C_2$.
    3.  **Why this works:** It restricts "identity logic" to the single-record outliers only, preventing chains of multiple records from being sucked into a poison bridge.

---

### Summary of Implementation Plan

| Action | Logic | Constraint |
| :--- | :--- | :--- |
| **Feature** | `near_miss_account` (12 pts) | Only if `addr_jaccard == 1.0` and `same_phone == 1` |
| **Constraint** | Hub Phone suppression | N > 99.5th percentile |
| **Logic** | Merge-back pass | Only for singletons (size-1 components) |
| **Tuning** | Update objective | Penalize $FSR > 0.05$ |

**Expected Outcome:** By moving the 1-char account difference from a "penalty" to a "strong signal" restricted to high-confidence co-location scenarios, you fix the 5 controls without loosening the global `T_high` enough to pull in unrelated entities. Validate by ensuring the F1 on the 59 multi-entity components does not drop by more than 0.005.