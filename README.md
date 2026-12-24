# India Flood Risk Explorer: Flask version

The dashboard now has a real **Python backend**. When you move the rain slider, the page asks the Flask server, the server runs the trained model, and the answer comes back. No pre-computed grid is used for the Predict tab any more.

```
Colab notebook ──> dashboard_data.json ──┐
(analysis, scores)                       ├──> Flask app (app.py) ──> API ──> dashboard in the browser
CSVs ──> train_model.py ──> flood model ─┘
```

## Folder
| Path | What it is |
|---|---|
| `app.py` | The Flask server: serves the page and the API |
| `train_model.py` | Cleans the data, builds the state-month table, trains the model, saves it |
| `test_api.py` | Quick self-test of the API |
| `requirements.txt` | Python libraries to install |
| `static/index.html`, `static/style.css`, `static/dashboard.js` | The dashboard (HTML, CSS, JavaScript) |
| `data/` | The two CSVs and `dashboard_data.json` (made by the notebook; feeds the Explore, Rain and Model tabs) |
| `model/` | Created by `train_model.py` (`flood_model.joblib`, `meta.json`) |
| `notebook/flood_prediction_project.ipynb` | The full analysis (run it in Colab) |

## Run it (first time)
Open a terminal in this folder, then:

```
python -m venv venv
venv\Scripts\activate            # Windows
source venv/bin/activate         # Mac / Linux

pip install -r requirements.txt
python train_model.py            # about a minute, creates the model/ folder
python test_api.py               # optional: should end with "All tests passed."
python app.py
```
Open **http://127.0.0.1:5000**. The green badge "Live model (Flask)" at the top means the page is talking to the server.

Next time you only need to activate the venv and run `python app.py`.

## API
All answers are JSON. Rain is in percent of normal; `lag1` is 1 if a flood was reported last month.

| URL | Returns |
|---|---|
| `/api/health` | Server status |
| `/api/meta` | State and month names |
| `/api/predict?state=Assam&month=7&rain=100&lag1=0` | Flood probability, risk label, normal rain in mm |
| `/api/curve?state=Assam&month=7&lag1=0` | Probability for rain 0% to 300% |
| `/api/rank?month=7&rain=150&lag1=0&state=Assam` | The 10 riskiest states |
| `/api/summary` | Flood history, rainfall link and model scores for the other tabs |

`/api/predict` also accepts a POST with a JSON body, for example `{"state": "Kerala", "month": 6, "rain": 120, "lag1": 1}`.
Wrong input (unknown state, month 13...) gives a 400 error with a clear message.

## Update with new data
1. Run the notebook in Colab and download the new `dashboard_data.json` into `data/`.
2. Put any new CSVs in `data/` and run `python train_model.py` again.
3. Restart `python app.py`.

## Put it online (example: Render, free tier)
1. Push this folder to GitHub (add the `model/` folder only if you trained it with the same scikit-learn version the server will use; otherwise let the server build it with the build command below).
2. On render.com create a **Web Service** from the repository.
3. Build command: `pip install -r requirements.txt && python train_model.py`
4. Start command: `gunicorn app:app`

## Troubleshooting
| Message | Fix |
|---|---|
| `Missing file: model/flood_model.joblib` | Run `python train_model.py` |
| `Missing file: data/dashboard_data.json` | Copy the file from the notebook into `data/` |
| Page loads but the badge is red | Look at the terminal where `app.py` runs for the error |
| Warning about scikit-learn versions when loading the model | Run `python train_model.py` again on this computer |
| `Address already in use` | Another program uses port 5000; change `port=5000` at the bottom of `app.py` |

## Limits (same as the project)
"No flood" means no reported flood. Monthly rain hides single storms. The rain level you choose is treated as already known (a nowcast). It is a statistical estimate, not an official flood warning.
