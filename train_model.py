
import json, os, re, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import joblib
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier

DATA_DIR = "data"
MODEL_DIR = "model"
FLOOD_CSV = os.path.join(DATA_DIR, "India_Flood_Inventory_v3__2_.csv")
RAIN_CSV = os.path.join(DATA_DIR, "Sub_Division_IMD_2017.csv")
RANDOM_STATE = 42

# ----------------------------------------------------------------------------
# 1. Clean the flood inventory
# ----------------------------------------------------------------------------
STATE_FIX = {'jammu & kashmir': 'Jammu and Kashmir', 'jammu and kashmir': 'Jammu and Kashmir',
             'new delhi': 'Delhi', 'madras': 'Tamil Nadu', 'parts of maharashtra': 'Maharashtra',
             'dadar&nagar haveli': 'Dadra and Nagar Haveli', 'orissa': 'Odisha',
             'uttaranchal': 'Uttarakhand', 'chattisgarh': 'Chhattisgarh'}

def clean_state(s):
    s = re.sub(r'\s+', ' ', str(s)).strip()
    if s.lower() in STATE_FIX:
        return STATE_FIX[s.lower()]
    return s.title().replace(' And ', ' and ')

def cause_group(c):
    if pd.isna(c):
        return 'unspecified'
    c = c.lower()
    if 'cloud' in c:     return 'cloudburst'
    if 'landslide' in c: return 'landslide'
    if 'flash' in c:     return 'flash flood'
    if re.search('cyclone|depression|storm', c): return 'cyclone/depression'
    if 'rain' in c:      return 'heavy rain'
    return 'unspecified'          # 'severe', 'moderate', 'flood' ... (no real cause given)

def to_number(s):
    return pd.to_numeric(s.astype(str).str.replace(',', '').str.extract(r'(\d+\.?\d*)')[0], errors='coerce')

def clean(raw):
    df = raw.copy()
    df.columns = [c.strip() for c in df.columns]
    df = df.drop(columns=['Unnamed: 0', 'Location', 'Latitude', 'Longitude', 'Severity',
                          'Area Affected', 'Event Souce ID', 'Event Source'])
    df['start'] = pd.to_datetime(df['Start Date'], format='%d-%m-%Y %H:%M', errors='coerce')
    df['end']   = pd.to_datetime(df['End Date'],   format='%d-%m-%Y %H:%M', errors='coerce')
    df = df.dropna(subset=['start']).copy()
    df['duration'] = (df['Duration(Days)'].fillna((df['end'] - df['start']).dt.days + 1)).clip(1, 60)
    df['state_raw'] = df['State'].map(clean_state)
    df['multi_state'] = df['state_raw'].str.contains(',')
    df['cause'] = df['Main Cause'].map(cause_group)
    df['severity_word'] = df['Main Cause'].fillna('').str.lower().str.contains('severe|moderate|minor|major|extreme')
    df['fatalities'] = df['Human fatality']
    df['displaced'] = to_number(df['Human Displaced'])
    df['animal_deaths'] = to_number(df['Animal Fatality'])
    df['n_districts'] = df['Districts'].fillna('').apply(lambda s: len([x for x in s.split(',') if x.strip()]))
    df['year'], df['month'] = df['start'].dt.year, df['start'].dt.month
    df = df.drop_duplicates(subset=['start', 'end', 'state_raw', 'Districts'])
    return df.reset_index(drop=True)


raw = pd.read_csv(FLOOD_CSV)
df = clean(raw)
print(f"flood events: {len(raw):,} -> {len(df):,} after cleaning")

# ----------------------------------------------------------------------------
# 2. Rainfall: wide -> long, region -> state, rain compared with normal
# ----------------------------------------------------------------------------
rain_raw = pd.read_csv(RAIN_CSV)
rain_raw.columns = [c.strip() for c in rain_raw.columns]
SUBDIV_TO_STATES = {
 'Arunachal Pradesh': ['Arunachal Pradesh'], 'Assam & Meghalaya': ['Assam', 'Meghalaya'],
 'Naga Mani Mizo Tripura': ['Tripura'], 'Sub Himalayan West Bengal & Sikkim': ['West Bengal', 'Sikkim'],
 'Gangetic West Bengal': ['West Bengal'], 'Orissa': ['Odisha'], 'Bihar': ['Bihar'],
 'East Uttar Pradesh': ['Uttar Pradesh'], 'West Uttar Pradesh': ['Uttar Pradesh'], 'Uttarakhand': ['Uttarakhand'],
 'Haryana Delhi & Chandigarh': ['Haryana', 'Delhi'], 'Punjab': ['Punjab'], 'Himachal Pradesh': ['Himachal Pradesh'],
 'Jammu & Kashmir': ['Jammu and Kashmir'], 'West Rajasthan': ['Rajasthan'], 'East Rajasthan': ['Rajasthan'],
 'West Madhya Pradesh': ['Madhya Pradesh'], 'East Madhya Pradesh': ['Madhya Pradesh'],
 'Gujarat Region': ['Gujarat'], 'Saurashtra & Kutch': ['Gujarat'],
 'Konkan & Goa': ['Maharashtra'], 'Madhya Maharashtra': ['Maharashtra'], 'Matathwada': ['Maharashtra'], 'Vidarbha': ['Maharashtra'],
 'Chhattisgarh': ['Chhattisgarh'], 'Coastal Andhra Pradesh': ['Andhra Pradesh'], 'Rayalseema': ['Andhra Pradesh'],
 'Telangana': ['Telangana'], 'Tamil Nadu': ['Tamil Nadu'], 'Coastal Karnataka': ['Karnataka'],
 'North Interior Karnataka': ['Karnataka'], 'South Interior Karnataka': ['Karnataka'], 'Kerala': ['Kerala']}
MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']

# 1) wide -> long: one row per region, year, month
rl = rain_raw.melt(id_vars=['SUBDIVISION', 'YEAR'], value_vars=MON, var_name='mon', value_name='rain')
rl['month'] = rl['mon'].map({m: i + 1 for i, m in enumerate(MON)})
# fill the few blank cells with that region's average for that month
rl['rain'] = rl.groupby(['SUBDIVISION', 'month'])['rain'].transform(lambda s: s.fillna(s.mean()))
# 2) region -> state(s), then average the regions inside each state
rl['state'] = rl['SUBDIVISION'].map(SUBDIV_TO_STATES)
rl = rl.explode('state').dropna(subset=['state'])
sr = (rl.groupby(['state', 'YEAR', 'month'])['rain'].mean().reset_index().rename(columns={'YEAR': 'year'})
        .sort_values(['state', 'month', 'year']))
# 3) normal rain = average of EARLIER years for the same state and month; ratio = this month / normal
sr['normal'] = sr.groupby(['state', 'month'])['rain'].transform(lambda s: s.shift(1).expanding().mean())
sr['ratio'] = ((sr['rain'] + 5) / (sr['normal'] + 5)).clip(0, 4)      # +5 mm keeps dry months from exploding
sr = sr.sort_values(['state', 'year', 'month'])
sr['ratio_prev'] = sr.groupby('state')['ratio'].shift(1)

print(f"rainfall: {sr['state'].nunique()} states, {len(sr):,} state-month rows")

# ----------------------------------------------------------------------------
# 3. State x month table with features
# ----------------------------------------------------------------------------
ev = df.assign(state=df['state_raw'].str.split(',')).explode('state')
ev['state'] = ev['state'].map(clean_state)
ev['ym'] = ev['start'].dt.to_period('M')
counts = ev.groupby(['state', 'ym']).size().rename('n').reset_index()
sc = ev['state'].value_counts()
STATES = sc[sc >= 40].index.tolist()                      # 25 states with enough events (ordered by event count)
months = pd.period_range('1978-01', '2017-12', freq='M')  # rainfall ends in 2017
panel = (pd.MultiIndex.from_product([STATES, months], names=['state', 'ym']).to_frame(index=False)
           .merge(counts, how='left', on=['state', 'ym']).fillna({'n': 0}))
panel['y'] = (panel['n'] > 0).astype(int)
panel = panel.sort_values(['state', 'ym']).reset_index(drop=True)

g = panel.groupby('state')
for k in (1, 2, 3, 12):
    panel[f'lag{k}'] = g['y'].shift(k)
panel['roll12'] = g['y'].transform(lambda s: s.shift(1).rolling(12, min_periods=1).sum())
panel['month'], panel['year'] = panel['ym'].dt.month, panel['ym'].dt.year
panel['msin'] = np.sin(2 * np.pi * panel['month'] / 12)
panel['mcos'] = np.cos(2 * np.pi * panel['month'] / 12)
panel['clim'] = panel.groupby(['state', 'month'])['y'].transform(lambda s: s.shift(1).expanding().mean())
panel = panel.merge(sr[['state', 'year', 'month', 'rain', 'normal', 'ratio', 'ratio_prev']], on=['state', 'year', 'month'], how='left')
panel = panel[panel['year'] >= 1980].dropna(subset=['lag12', 'clim', 'ratio', 'ratio_prev']).reset_index(drop=True)

ST = pd.get_dummies(panel['state'], dtype=float)
y = panel['y']
print(f"state-month table: {len(panel):,} rows, {panel.state.nunique()} states, flood rate {y.mean():.1%}")

# ----------------------------------------------------------------------------
# 4. Train the what-if model on all years (1980-2017)
#    monotonic constraints: more rain / flood last month / higher usual rate can only RAISE the chance
# ----------------------------------------------------------------------------
SIMPLE = ["msin", "mcos", "lag1", "clim", "ratio"]
X = pd.concat([panel[SIMPLE], ST], axis=1)
mono = [1 if c in ("ratio", "lag1", "clim") else 0 for c in X.columns]
model = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=300,
                                       random_state=RANDOM_STATE, monotonic_cst=mono).fit(X, y)

# ----------------------------------------------------------------------------
# 5. Save the model + the lookup tables the Flask app needs
# ----------------------------------------------------------------------------
clim_all = panel.groupby(["state", "month"])["y"].mean()                  # usual flood rate per state & month
normal_mm = sr.groupby(["state", "month"])["rain"].mean().round(0).unstack()   # normal rain in mm
meta = {
    "states": STATES,
    "columns": list(X.columns),                  # exact column order the model expects
    "clim": {s: [float(clim_all.get((s, m), 0)) for m in range(1, 13)] for s in STATES},
    "normal_mm": {s: [float(v) for v in normal_mm.loc[s].tolist()] for s in STATES},
    "trained_on": "1980-2017",
    "rows": int(len(panel)),
    "sklearn_version": sklearn.__version__,
}
os.makedirs(MODEL_DIR, exist_ok=True)
joblib.dump(model, os.path.join(MODEL_DIR, "flood_model.joblib"))
with open(os.path.join(MODEL_DIR, "meta.json"), "w") as f:
    json.dump(meta, f)
print("saved model/flood_model.joblib and model/meta.json")
