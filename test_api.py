
import app as A

c = A.app.test_client()

def check(name, condition):
    print(("PASS  " if condition else "FAIL  ") + name)
    assert condition, name

r = c.get("/api/health").get_json();                             check("health endpoint works", r["status"] == "ok")
r = c.get("/api/predict?state=Assam&month=7&rain=100&lag1=0").get_json()
check("probability is between 0 and 1", 0 <= r["probability"] <= 1)
dry = c.get("/api/predict?state=Assam&month=7&rain=0&lag1=0").get_json()["probability"]
wet = c.get("/api/predict?state=Assam&month=7&rain=200&lag1=0").get_json()["probability"]
check("more rain never lowers the chance (monotonic)", wet >= dry)
curve = c.get("/api/curve?state=Kerala&month=6&rain=100&lag1=0").get_json()["probability"]
check("curve never goes down as rain rises", all(b >= a - 1e-9 for a, b in zip(curve, curve[1:])))
rank = c.get("/api/rank?state=Assam&month=7&rain=150&lag1=0").get_json()
check("ranking returns 10 states, highest first", len(rank) == 10 and rank[0]["probability"] >= rank[-1]["probability"])
check("unknown state gives a 400 error", c.get("/api/predict?state=Mars&month=7").status_code == 400)
check("month 13 gives a 400 error", c.get("/api/predict?state=Assam&month=13").status_code == 400)
check("POST with JSON works", c.post("/api/predict", json={"state": "Kerala", "month": 6, "rain": 120, "lag1": 1}).status_code == 200)
check("home page loads", c.get("/").status_code == 200)
print("\nAll tests passed.")
