"""
Train the fake-job classifier on Kaggle's "Real or Fake Job Posting Prediction" dataset.

1. Download fake_job_postings.csv from:
   https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction
2. Put it in backend/data/
3. Run:  python -m scripts.train_scam --data data/fake_job_postings.csv

Model: TF-IDF (word 1-2 grams) + Logistic Regression with class_weight="balanced"
(only ~5% of postings are fake, so we tell the model to care about the rare class).
"""
import argparse
import json

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from app.services.scam_detector import MODEL_PATH

TEXT_COLS = ["title", "company_profile", "description", "requirements", "benefits"]


def build_pipeline() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=50_000,
                                  sublinear_tf=True, stop_words="english")),
        ("clf", LogisticRegression(max_iter=2000, class_weight="balanced", C=4.0)),
    ])


def load(path: str):
    df = pd.read_csv(path)
    for c in TEXT_COLS:
        if c not in df.columns:
            df[c] = ""
    text = df[TEXT_COLS].fillna("").astype(str).agg(" ".join, axis=1)
    return text, df["fraudulent"].astype(int)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/fake_job_postings.csv")
    args = ap.parse_args()

    X, y = load(args.data)
    print(f"Loaded {len(X)} postings ({y.sum()} fake = {y.mean():.1%})")
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
    model = build_pipeline().fit(Xtr, ytr)
    pred = model.predict(Xte)
    print(classification_report(yte, pred, target_names=["real", "fake"], digits=3))

    metrics = {"precision_fake": round(precision_score(yte, pred), 3),
               "recall_fake": round(recall_score(yte, pred), 3),
               "f1_fake": round(f1_score(yte, pred), 3),
               "test_size": int(len(yte))}
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_PATH, compress=3)
    MODEL_PATH.with_name("scam_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"Saved model to {MODEL_PATH}\n{metrics}")


if __name__ == "__main__":
    main()
