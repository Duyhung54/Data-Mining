# Story B.2 — Anti-Preference Rules Demo App
# MovieLens Mining Group Project
# Nguyen Sy Hung · 2026

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Story B.2 — Anti-Preference Rules",
    page_icon="🚫",
    layout="wide",
)

st.title("🚫 Story B.2 — Anti-Preference Rules Explorer")
st.caption("MovieLens Mining Group Project · Nguyen Sy Hung · 2026")

# ── Sidebar: data source ───────────────────────────────────────────────────────
st.sidebar.header("📁 Data Source")
b2_outputs_dir = st.sidebar.text_input(
    "B.2 outputs directory",
    value="../b2_outputs",
    help="Path to the folder produced by B2_Story_Module.ipynb (b2_outputs/)",
)

B2_DIR = Path(b2_outputs_dir)

# ── Load ───────────────────────────────────────────────────────────────────────
@st.cache_data
def load_data(b2_dir: str):
    d = Path(b2_dir)
    pn_path       = d / "pure_negative_rules.parquet"
    contrast_path = d / "contrast_rules.parquet"
    meta_path     = d / "b2_metadata.json"

    pn       = pd.read_parquet(pn_path) if pn_path.exists() else pd.DataFrame()
    contrast = pd.read_parquet(contrast_path) if contrast_path.exists() else pd.DataFrame()
    meta     = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    return pn, contrast, meta

try:
    pn_rules, contrast_rules, meta = load_data(b2_outputs_dir)
except Exception as e:
    st.error(f"❌ Failed to load data: {e}")
    st.info("Please run `B2_Story_Module.ipynb` first to generate the outputs.")
    st.stop()

# ── KPI Row ────────────────────────────────────────────────────────────────────
st.subheader("📊 Mining Overview")
kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Dislike Users",      f"{meta.get('n_dislike_users', '—'):,}" if meta.get('n_dislike_users') else "—")
kpi2.metric("Like Users",         f"{meta.get('n_like_users', '—'):,}"    if meta.get('n_like_users') else "—")
kpi3.metric("Pure Negative Rules", f"{meta.get('n_pure_negative_rules_clean', len(pn_rules)):,}")
kpi4.metric("Contrast Rules",      f"{meta.get('n_contrast_rules', len(contrast_rules)):,}")

if meta:
    st.caption(
        f"dislike_threshold ≤ {meta.get('dislike_threshold', '?')} · "
        f"min_support={meta.get('b2_min_support', '?')} · "
        f"min_confidence={meta.get('b2_min_confidence', '?')} · "
        f"min_lift={meta.get('b2_min_lift', '?')}"
    )

st.divider()

# ── Tabs ───────────────────────────────────────────────────────────────────────
tab_pn, tab_contrast, tab_about = st.tabs(
    ["🔴 Pure Negative Rules (¬A→¬B)", "⚡ Contrast Rules (A→¬B)", "ℹ️ About"]
)

# ── Tab 1: Pure Negative Rules ────────────────────────────────────────────────
with tab_pn:
    st.subheader("Pure Negative Rules — DISLIKES A → ALSO DISLIKES B")
    if pn_rules.empty:
        st.warning("No pure negative rules found. Run the notebook first.")
    else:
        col_filter, col_main = st.columns([1, 3])

        with col_filter:
            st.markdown("**Filters**")
            min_lift = st.slider("Min Lift", 1.0, float(pn_rules["lift"].max()), 1.1, 0.05)
            min_conf = st.slider("Min Confidence", 0.0, 1.0, 0.5, 0.05)
            min_sup  = st.slider("Min Support", 0.0, float(pn_rules["support"].max()), 0.0, 0.01)
            top_n    = st.number_input("Show top N", min_value=5, max_value=200, value=20)

        filtered = pn_rules[
            (pn_rules["lift"] >= min_lift)
            & (pn_rules["confidence"] >= min_conf)
            & (pn_rules["support"] >= min_sup)
        ].sort_values("lift", ascending=False).head(top_n)

        with col_main:
            st.write(f"**{len(filtered)} rules shown:**")
            if "rule" in filtered.columns:
                for _, r in filtered.iterrows():
                    st.markdown(
                        f"🚫 **{r['rule']}**  \n"
                        f"&nbsp;&nbsp;support=`{r['support']:.3f}` | "
                        f"confidence=`{r['confidence']:.3f}` | "
                        f"lift=`{r['lift']:.3f}`"
                    )
                    st.divider()
            else:
                st.dataframe(filtered[["antecedents", "consequents", "support", "confidence", "lift"]])

        # Scatter plot
        st.subheader("Confidence vs Lift (Pure Negative Rules)")
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.scatter(filtered["confidence"], filtered["lift"], alpha=0.7, c="#e74c3c", s=60)
        ax.set_xlabel("Confidence")
        ax.set_ylabel("Lift")
        ax.set_title("Pure Negative Rules: Confidence vs Lift")
        st.pyplot(fig)
        plt.close(fig)

# ── Tab 2: Contrast Rules ─────────────────────────────────────────────────────
with tab_contrast:
    st.subheader("Contrast Rules — LIKES A → RARELY LIKES B")
    if contrast_rules.empty:
        st.warning("No contrast rules found. Run the notebook first.")
    else:
        col_filter2, col_main2 = st.columns([1, 3])

        with col_filter2:
            st.markdown("**Filters**")
            min_absence = st.slider("Min Co-absence Rate", 0.0, 1.0, 0.70, 0.05)
            min_ant_sup = st.slider("Min Antecedent Support", 0.0, 1.0, 0.05, 0.01)
            top_n2      = st.number_input("Show top N ", min_value=5, max_value=200, value=20)

            # Optional: genre filter
            all_ants = sorted(contrast_rules["antecedent"].str.replace("genre:", "").unique())
            selected_genre = st.selectbox("Filter by antecedent genre", ["(all)"] + all_ants)

        filtered2 = contrast_rules[
            (contrast_rules["co_absence_rate"] >= min_absence)
            & (contrast_rules["support_antecedent"] >= min_ant_sup)
        ]
        if selected_genre != "(all)":
            filtered2 = filtered2[
                filtered2["antecedent"].str.replace("genre:", "") == selected_genre
            ]
        filtered2 = filtered2.sort_values("co_absence_rate", ascending=False).head(top_n2)

        with col_main2:
            st.write(f"**{len(filtered2)} rules shown:**")
            for _, r in filtered2.iterrows():
                ant = r["antecedent"].replace("genre:", "").replace("_", "-").title()
                con = r["consequent_absent"].replace("genre:", "").replace("_", "-").title()
                st.markdown(
                    f"⚡ **LIKES [{ant}] → RARELY LIKES [{con}]**  \n"
                    f"&nbsp;&nbsp;co_absence=`{r['co_absence_rate']:.3f}` | "
                    f"antecedent_support=`{r['support_antecedent']:.3f}`"
                )
                st.divider()

        # Bar chart: top contrast rules
        st.subheader("Top Contrast Rules by Co-absence Rate")
        chart_data = filtered2.head(15).copy()
        chart_data["label"] = (
            chart_data["antecedent"].str.replace("genre:", "")
            + " → ¬"
            + chart_data["consequent_absent"].str.replace("genre:", "")
        )
        fig2, ax2 = plt.subplots(figsize=(9, 5))
        ax2.barh(chart_data["label"][::-1], chart_data["co_absence_rate"][::-1],
                 color="#e67e22", alpha=0.85)
        ax2.set_xlabel("Co-absence Rate")
        ax2.set_title("Top Contrast Rules")
        ax2.axvline(0.75, color="red", linestyle="--", alpha=0.5, label="75% threshold")
        ax2.legend()
        plt.tight_layout()
        st.pyplot(fig2)
        plt.close(fig2)

# ── Tab 3: About ──────────────────────────────────────────────────────────────
with tab_about:
    st.subheader("About Story B.2 — Anti-Preference Rules")
    st.markdown("""
    ### 🎯 Goal
    Discover patterns of what users **do not like**, complementing the positive association
    rules mined in Story B.1.

    ### 🔬 Two Rule Types

    | Type | Form | Method |
    |------|------|--------|
    | **Pure Negative** | `DISLIKES A → ALSO DISLIKES B` | FP-Growth on dislike baskets |
    | **Contrast** | `LIKES A → RARELY LIKES B` | Co-absence mining on like baskets |

    ### 🛠️ How to Use This App
    1. Run the preprocessing pipeline to generate **`dislike_transactions_train.parquet`**
    2. Execute **`B2_Story_Module.ipynb`** to produce rule files in `b2_outputs/`
    3. Set the *Data Source* path in the sidebar to point at `b2_outputs/`

    ### 📦 Outputs
    - `pure_negative_rules.parquet` / `.csv`
    - `contrast_rules.parquet` / `.csv`
    - `b2_rule_summary.csv`
    - `b2_metadata.json`

    ### 📚 Reference
    - MovieLens dataset: [grouplens.org](https://grouplens.org/datasets/movielens/)
    - Story B.1 (positive rules): `story-module-b1/B1_Story_Module.ipynb`
    """)
