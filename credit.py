"""Credit scoring on the German Credit data: would a bank lend to this person? No website code here.

Data: Statlog (German Credit Data), Hans Hofmann, 1994, UCI Machine Learning Repository, CC BY 4.0.
1,000 past borrowers, 20 facts each, and whether each one repaid (good) or defaulted (bad).
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).parent / "data" / "german_credit.csv"
TARGET, BAD = "Outcome", "Bad"
SOURCE = "Statlog (German Credit Data), Hans Hofmann, 1994. UCI Machine Learning Repository. CC BY 4.0."

# The UCI file uses short codes. These are the meanings from the file's own documentation (german.doc).
COLUMNS = [
    ("Checking account", {"A11": "Below 0 DM", "A12": "0 to 200 DM", "A13": "200 DM or more",
                          "A14": "No checking account"}),
    ("Duration (months)", None),
    ("Credit history", {"A30": "No credits taken, or all repaid", "A31": "All credits at this bank repaid",
                        "A32": "Current credits repaid on time so far", "A33": "Delays in paying in the past",
                        "A34": "Critical account, or credits at other banks"}),
    ("Purpose", {"A40": "New car", "A41": "Used car", "A42": "Furniture or equipment", "A43": "Radio or TV",
                 "A44": "Home appliances", "A45": "Repairs", "A46": "Education", "A47": "Vacation",
                 "A48": "Retraining", "A49": "Business", "A410": "Other"}),
    ("Credit amount (DM)", None),
    ("Savings", {"A61": "Below 100 DM", "A62": "100 to 500 DM", "A63": "500 to 1,000 DM", "A64": "1,000 DM or more",
                 "A65": "Unknown or no savings account"}),
    ("Employed for", {"A71": "Unemployed", "A72": "Under 1 year", "A73": "1 to 4 years", "A74": "4 to 7 years",
                      "A75": "7 years or more"}),
    ("Instalment (% of income)", None),
    ("Personal status and sex", {"A91": "Male, divorced or separated",
                                 "A92": "Female, divorced, separated or married", "A93": "Male, single",
                                 "A94": "Male, married or widowed", "A95": "Female, single"}),
    ("Other debtors", {"A101": "None", "A102": "Co-applicant", "A103": "Guarantor"}),
    ("Years at current home", None),
    ("Property", {"A121": "Real estate", "A122": "Savings agreement or life insurance", "A123": "Car or other",
                  "A124": "Unknown or no property"}),
    ("Age (years)", None),
    ("Other instalment plans", {"A141": "Bank", "A142": "Stores", "A143": "None"}),
    ("Housing", {"A151": "Rent", "A152": "Own", "A153": "For free"}),
    ("Credits at this bank", None),
    ("Job", {"A171": "Unemployed or unskilled, non-resident", "A172": "Unskilled, resident",
             "A173": "Skilled employee or official", "A174": "Management, self-employed or highly qualified"}),
    ("People supported", None),
    ("Telephone", {"A191": "None", "A192": "Yes, registered"}),
    ("Foreign worker", {"A201": "Yes", "A202": "No"}),
]
# Using these to decide a loan would be discrimination, so they are left out unless the user adds them back.
SENSITIVE_WORDS = ("sex", "gender", "personal status", "foreign", "marital", "religion", "caste")
COST_BAD, COST_GOOD = 5, 1  # the UCI cost matrix: approving a bad borrower costs 5, rejecting a good one costs 1
MODELS = ["Logistic regression", "Decision tree", "Random forest"]


def decode_uci(path):
    """Turn the coded UCI file (german.data) into a table in plain words."""
    raw = pd.read_csv(path, sep=r"\s+", header=None)
    table = pd.DataFrame({name: raw[i].map(codes) if codes else raw[i] for i, (name, codes) in enumerate(COLUMNS)})
    table[TARGET] = raw[20].map({1: "Good", 2: BAD})
    if table.isna().any().any():
        raise ValueError("Unknown codes in the file")
    return table


NA = ["", "NA", "N/A", "NaN", "nan", "null", "NULL", "#N/A"]  # not "None": here it is an answer (no other debtors)


UCI_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data"
UCI_PAGE = "https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data"


def download():
    """The data straight from the UCI Machine Learning Repository."""
    import io

    import requests

    text = requests.get(UCI_URL, timeout=15).text
    table = decode_uci(io.StringIO(text))
    if len(table) != 1000:
        raise ValueError("UCI file looks incomplete")
    return table


def load_saved():
    return pd.read_csv(DATA, keep_default_na=False, na_values=NA)


def load():
    """(data, live?) from UCI, or the copy saved with the app if UCI cannot be reached."""
    try:
        return download(), True
    except Exception:
        return load_saved(), False


def sensitive(columns):
    return [c for c in columns if any(w in c.lower() for w in SENSITIVE_WORDS)]


def kinds(data, features):
    """Numbers go in as numbers, everything else as categories."""
    numbers = [c for c in features if pd.api.types.is_numeric_dtype(data[c]) and data[c].nunique() > 2]
    return numbers, [c for c in features if c not in numbers]


def _pipeline(name, numbers, categories, depth, trees, seed):
    from sklearn.compose import ColumnTransformer
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    # Only logistic regression needs numbers on one scale. Trees keep real values, so their rules stay readable.
    scale = StandardScaler() if name == "Logistic regression" else "passthrough"
    prep = ColumnTransformer([("num", scale, numbers),
                              ("cat", OneHotEncoder(handle_unknown="ignore"), categories)])
    model = {"Logistic regression": LogisticRegression(max_iter=2000),
             "Decision tree": DecisionTreeClassifier(max_depth=depth, min_samples_leaf=10, random_state=seed),
             "Random forest": RandomForestClassifier(trees, max_depth=depth + 4, min_samples_leaf=3,
                                                     random_state=seed)}[name]
    return Pipeline([("prep", prep), ("model", model)])


def cost(actual_bad, approve):
    """Total cost of the decisions: 5 for each bad borrower approved, 1 for each good one rejected."""
    actual_bad, approve = np.asarray(actual_bad, bool), np.asarray(approve, bool)
    return int(COST_BAD * (actual_bad & approve).sum() + COST_GOOD * (~actual_bad & ~approve).sum())


def train(data, features, target=TARGET, bad=BAD, test_share=0.3, depth=4, trees=300, seed=42):
    """Fit the three models on part of the borrowers and score them on the rest (stratified split)."""
    from sklearn.inspection import permutation_importance
    from sklearn.metrics import roc_auc_score, roc_curve
    from sklearn.model_selection import train_test_split

    x = data[features]
    y = (data[target].astype(str) == str(bad)).astype(int)  # 1 = defaulted
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=test_share, stratify=y, random_state=seed)
    numbers, categories = kinds(data, features)
    out = {"models": {}, "chance": {}, "scores": {}, "roc": {}, "importance": {},
           "y_test": y_test.to_numpy(), "x_test": x_test, "numbers": numbers, "categories": categories,
           "train_days": len(x_train), "bad_share": float(y.mean())}
    for name in MODELS:
        pipe = _pipeline(name, numbers, categories, depth, trees, seed).fit(x_train, y_train)
        p = pipe.predict_proba(x_test)[:, 1]
        fpr, tpr, _ = roc_curve(y_test, p)
        out["models"][name], out["chance"][name] = pipe, p
        out["roc"][name] = (fpr, tpr)
        out["scores"][name] = {"Accuracy": float(((p >= 0.5) == y_test).mean()), "AUC": float(roc_auc_score(y_test, p))}
        imp = permutation_importance(pipe, x_test, y_test, scoring="roc_auc", n_repeats=4, random_state=seed)
        out["importance"][name] = pd.Series(imp.importances_mean, index=features).sort_values()
    return out


def decide(chance, cutoff):
    """Approve when the chance of default is below the cut-off."""
    return np.asarray(chance) < cutoff


def confusion(y_bad, approve):
    y_bad, approve = np.asarray(y_bad, bool), np.asarray(approve, bool)
    return pd.DataFrame({"Approved": [int((~y_bad & approve).sum()), int((y_bad & approve).sum())],
                         "Rejected": [int((~y_bad & ~approve).sum()), int((y_bad & ~approve).sum())]},
                        index=["Repaid (good)", "Defaulted (bad)"])


def cost_curve(y_bad, chance):
    cutoffs = np.round(np.arange(0.02, 0.99, 0.01), 2)
    return pd.Series([cost(y_bad, decide(chance, c)) for c in cutoffs], index=cutoffs)


def tree_rules(pipe, depth=3):
    """The decision tree's first questions, in words: one line per question, indented like the tree."""
    tree = pipe.named_steps["model"].tree_
    prep = pipe.named_steps["prep"]
    # Read names from the encoder itself, so column names with underscores ("checking_status") stay whole
    names = [("num", c, None) for c in prep.transformers_[0][2]]
    encoder, columns = prep.named_transformers_["cat"], prep.transformers_[1][2]
    if len(columns):
        names += [("cat", c, v) for c, values in zip(columns, encoder.categories_) for v in values]
    lines = []

    def question(node, left):
        kind, name, value = names[tree.feature[node]]
        if kind == "cat":
            return f"{name} is {'not ' if left else ''}“{value}”"
        limit = tree.threshold[node]
        return f"{name} {'≤' if left else '>'} {limit:,.0f}" if abs(limit) >= 10 else \
            f"{name} {'≤' if left else '>'} {limit:,.1f}"

    def leaf(node):
        good, bad = tree.value[node][0] / tree.value[node][0].sum()
        verdict = "mostly defaulted" if bad > 0.5 else "mostly repaid"
        return f"→ {verdict}: {bad * 100:.0f}% defaulted, {int(tree.n_node_samples[node])} borrowers"

    def walk(node, level):
        if tree.children_left[node] == -1 or level == depth:
            lines[-1] += f"   {leaf(node)}"
            return
        for child, left in ((tree.children_left[node], True), (tree.children_right[node], False)):
            lines.append("    " * level + ("If " if left else "Else, if ") + question(node, left))
            walk(child, level + 1)

    walk(0, 0)
    return "\n".join(lines)


def by_group(data, x_test, y_test, approve, column):
    """Approval and default rates for each group in one column, on the test borrowers."""
    groups = data.loc[x_test.index, column]
    frame = pd.DataFrame({"group": groups.to_numpy(), "bad": y_test, "approve": approve})
    table = frame.groupby("group").agg(Borrowers=("bad", "size"), **{"Defaulted": ("bad", "mean")},
                                       **{"Approved by the model": ("approve", "mean")})
    return table.sort_values("Borrowers", ascending=False)


if __name__ == "__main__":  # rebuild data/german_credit.csv from the UCI file: python credit.py german.data
    import sys

    decode_uci(sys.argv[1]).to_csv(DATA, index=False)
    print("saved", DATA)
