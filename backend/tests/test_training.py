"""Make sure the training scripts actually run (on tiny data)."""
import random

import numpy as np
import pandas as pd

from scripts.train_ranker import mean_ndcg, split_groups
from scripts.train_scam import build_pipeline


def test_ndcg_helper_prefers_correct_order():
    y = np.array([3, 0, 0, 2, 0, 1])
    groups = [3, 3]
    assert mean_ndcg(y, np.array([0.9, 0.1, 0.2, 0.9, 0.1, 0.5]), groups) > mean_ndcg(y, -y.astype(float), groups)


def test_split_groups_keeps_queries_together():
    X = np.arange(20).reshape(10, 2)
    y = np.zeros(10)
    (Xa, _, ga), (Xb, _, gb) = split_groups(X, y, [5, 5], 0.5, random.Random(0))
    assert sum(ga) + sum(gb) == 10 and len(Xa) + len(Xb) == 10


def test_scam_pipeline_trains():
    real = ["Backend engineer to build python APIs with our team in Pune. Health insurance."] * 30
    fake = ["Pay registration fee now, earn 5000 per day from home, whatsapp us"] * 30
    df = pd.DataFrame({"text": real + fake, "y": [0] * 30 + [1] * 30})
    model = build_pipeline().fit(df.text, df.y)
    assert model.predict(["registration fee earn per day whatsapp"])[0] == 1
