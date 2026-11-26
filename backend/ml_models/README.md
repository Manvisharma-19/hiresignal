# Trained models live here

- `ranker.txt` + `ranker_meta.json`: made by `python -m scripts.train_ranker`
- `scam_model.joblib` + `scam_metrics.json`: made by `python -m scripts.train_scam`

Commit these files so your deployed server uses them. If a file is missing, the app still works (fallback scoring / rules-only scam check).
