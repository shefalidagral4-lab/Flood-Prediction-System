"""
app.py  -  Flask backend for the India Flood Risk Explorer.

Flask serves two things:
  1. the dashboard web page (files in the static/ folder)
  2. a small API. The dashboard sends your choices (state, month, rain, flood last month)
     to the API, and the API runs the REAL trained model and sends back the answer.

Start it with:   python app.py      then open  http://127.0.0.1:5000
(Run  python train_model.py  first so that model/flood_model.joblib exists.)
"""
import json
import os

import joblib
import numpy as np
import pandas as pd
from flask import Flask, jsonify, request

BASE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE, "model", "flood_model.joblib")
META_PATH = os.path.join(BASE, "model", "meta.json")
SUMMARY_PATH = os.path.join(BASE, "data", "dashboard_data.json")

app = Flask(__name__, static_folder="static", static_url_path="/static")
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ---------------------------------------------------------------- load once at start-up
def load_artifacts():
    for path, hint in [(MODEL_PATH, "python train_model.py"), (META_PATH, "python train_model.py"),
                       (SUMMARY_PATH, "copy dashboard_data.json (made by the notebook) into the data/ folder")]:
        if not os.path.exists(path):
            raise SystemExit(f"Missing file: {path}\nFix: {hint}")
    model = joblib.load(MODEL_PATH)
    with open(META_PATH) as f:
        meta = json.load(f)
    with open(SUMMARY_PATH) as f:
        summary = json.load(f)
    summary.pop("grid", None)          # the live model replaces the pre-computed grid
    return model, meta, summary


MODEL, META, SUMMARY = load_artifacts()
STATES, COLUMNS, CLIM, NORMAL = META["states"], META["columns"], META["clim"], META["normal_mm"]


# ---------------------------------------------------------------- helpers
class ApiError(Exception):
    """A problem with the request (wrong state, bad number...). Sent back as JSON."""
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


@app.errorhandler(ApiError)
def handle_api_error(err):
    return jsonify({"error": err.message}), err.status


def read_inputs():
    """Read state, month, rain (% of normal) and lag1 from the URL (?state=..) or from a JSON body."""
    data = request.get_json(silent=True) or request.args
    state = str(data.get("state", "")).strip()
    if state not in STATES:
        raise ApiError(f"Unknown state '{state}'. Use one of: {', '.join(STATES)}")
    try:
        month = int(data.get("month", 0))
        rain_pct = float(data.get("rain", 100))
        lag1 = int(data.get("lag1", 0))
    except (TypeError, ValueError):
        raise ApiError("month and lag1 must be whole numbers and rain must be a number.")
    if not 1 <= month <= 12:
        raise ApiError("month must be between 1 and 12.")
    if lag1 not in (0, 1):
        raise ApiError("lag1 must be 0 (no flood last month) or 1 (flood last month).")
    if not 0 <= rain_pct <= 400:
        raise ApiError("rain must be between 0 and 400 (percent of normal).")
    return state, month, rain_pct / 100.0, lag1


def probabilities(rows):
    """rows = list of (state, month, rain_ratio, lag1). Returns the model's flood probability for each."""
    df = pd.DataFrame(rows, columns=["state", "month", "ratio", "lag1"])
    df["msin"] = np.sin(2 * np.pi * df["month"] / 12)
    df["mcos"] = np.cos(2 * np.pi * df["month"] / 12)
    df["clim"] = [CLIM[s][m - 1] for s, m in zip(df["state"], df["month"])]
    for s in STATES:                                     # one-hot encode the state
        df[s] = (df["state"] == s).astype(float)
    return MODEL.predict_proba(df[COLUMNS])[:, 1]


def risk_label(p):
    return "Low" if p < 0.15 else "Moderate" if p < 0.40 else "High" if p < 0.65 else "Very high"


# ---------------------------------------------------------------- pages
@app.route("/")
def home():
    return app.send_static_file("index.html")


# ---------------------------------------------------------------- API
@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "states": len(STATES), "trained_on": META["trained_on"],
                    "sklearn_version_used_for_training": META["sklearn_version"]})


@app.route("/api/meta")
def meta():
    return jsonify({"states": STATES, "months": MONTH_NAMES})


@app.route("/api/summary")
def summary():
    """History, rainfall links and model scores (made by the notebook) for the other dashboard tabs."""
    return jsonify(SUMMARY)


@app.route("/api/predict", methods=["GET", "POST"])
def predict():
    state, month, ratio, lag1 = read_inputs()
    p = float(probabilities([(state, month, ratio, lag1)])[0])
    normal = NORMAL[state][month - 1]
    return jsonify({
        "state": state, "month": month, "rain_percent": round(ratio * 100), "flood_last_month": lag1,
        "probability": round(p, 4), "label": risk_label(p),
        "normal_rain_mm": normal, "rain_mm": round(normal * ratio),
        "typical_probability": CLIM[state][month - 1],
    })


@app.route("/api/curve", methods=["GET", "POST"])
def curve():
    """Flood probability for rain levels 0%..300% (same state, month, lag1)."""
    state, month, _, lag1 = read_inputs()
    xs = list(range(0, 301, 10))
    ps = probabilities([(state, month, x / 100.0, lag1) for x in xs])
    return jsonify({"rain_percent": xs, "probability": [round(float(p), 4) for p in ps]})


@app.route("/api/rank", methods=["GET", "POST"])
def rank():
    """The 10 riskiest states for this month, rain level and lag1."""
    _, month, ratio, lag1 = read_inputs()
    ps = probabilities([(s, month, ratio, lag1) for s in STATES])
    top = sorted(zip(STATES, ps), key=lambda x: -x[1])[:10]
    return jsonify([{"state": s, "probability": round(float(p), 4), "label": risk_label(p)} for s, p in top])


if __name__ == "__main__":
    # debug=True reloads the server when you edit code. Use gunicorn for real deployment (see README).
    app.run(host="127.0.0.1", port=5000, debug=True)
