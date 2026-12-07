
import os
import re
import sqlite3
from datetime import datetime, timezone

from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

APP_NAME = "GRF SMART FOOTBALL"
VERSION = "1.0.0"

DB_PATH = os.environ.get("DATABASE_PATH", "grf.db")

HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GRF SMART FOOTBALL</title>
<script src="https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js"></script>
<style>
*{box-sizing:border-box}
body{margin:0;background:#070b12;color:#e8edf5;font-family:Arial,sans-serif}
header{padding:22px;background:#101a29;border-bottom:1px solid #24334a}
header h1{margin:0;color:#10b981;font-size:23px}
header p{color:#9aabc1;font-size:13px}
main{max-width:850px;margin:auto;padding:16px}
.card{background:#131c2e;border:1px solid #26354c;border-radius:13px;padding:17px;margin-bottom:16px}
h2{font-size:17px;margin-top:0}
label{display:block;margin:12px 0 6px;color:#b9c7d9;font-size:13px}
input,textarea,select{width:100%;padding:12px;background:#091321;color:white;border:1px solid #34445d;border-radius:8px;font-size:15px}
input[type=file]{padding:10px}
button{background:#10b981;color:#04140e;border:0;border-radius:8px;padding:13px 16px;font-weight:bold;width:100%;margin-top:12px;font-size:14px}
button.secondary{background:#26364c;color:white}
button:disabled{opacity:.5}
#preview{width:100%;max-height:350px;object-fit:contain;margin-top:12px;border-radius:9px;display:none;background:#080e18}
#status{color:#10b981;font-size:13px;margin-top:12px}
small{color:#93a4bb}
.record{padding:12px;border-bottom:1px solid #29384e;font-size:14px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.tag{display:inline-block;background:#173b34;color:#63e6b0;padding:5px 9px;border-radius:20px;font-size:11px}
</style>
</head>
<body>
<header>
<h1>GRF SMART FOOTBALL</h1>
<p>VIRTUAL EDITION • LIVE SCREENSHOT SCANNER</p>
<span class="tag">ENGINE VERSION 1.0.0</span>
</header>
<main>

<div class="card">
<h2>01 — Screenshot Scanner</h2>
<p><small>Upload a SportyBet screenshot. GRF will attempt to read the visible text.</small></p>
<input type="file" id="photo" accept="image/png,image/jpeg,image/webp">
<img id="preview">
<button id="scan" onclick="scanImage()">SCAN SCREENSHOT</button>
<div id="status">Scanner ready.</div>
<label>Extracted visible text</label>
<textarea id="ocrText" rows="7" placeholder="Scanned text will appear here..."></textarea>
</div>

<div class="card">
<h2>02 — Verify Match Information</h2>
<p><small>Check the information yourself and correct any OCR mistakes.</small></p>
<div class="grid">
<div>
<label>Home team</label>
<input id="home" placeholder="Example: COV">
</div>
<div>
<label>Away team</label>
<input id="away" placeholder="Example: MUN">
</div>
<div>
<label>Home goals</label>
<input id="hg" type="number" min="0" max="99" placeholder="0">
</div>
<div>
<label>Away goals</label>
<input id="ag" type="number" min="0" max="99" placeholder="0">
</div>
</div>
<label>Observation stage</label>
<select id="stage">
<option value="early">Early animation</option>
<option value="middle">Middle animation</option>
<option value="late">Late animation</option>
<option value="full_time">Full time</option>
<option value="pre_match">Pre-match</option>
</select>
<label>Visible odds (optional)</label>
<div class="grid">
<input id="oh" type="number" step="0.01" placeholder="Home odds">
<input id="od" type="number" step="0.01" placeholder="Draw odds">
</div>
<input id="oa" type="number" step="0.01" placeholder="Away odds" style="margin-top:10px">
<label>Additional notes</label>
<textarea id="notes" rows="2" placeholder="Visible events or other information"></textarea>
<button onclick="saveRecord()">SAVE OBSERVATION</button>
<div id="saveStatus"></div>
</div>

<div class="card">
<h2>03 — Research History</h2>
<button class="secondary" onclick="loadHistory()">REFRESH HISTORY</button>
<div id="history"><small>No observations loaded yet.</small></div>
</div>

<div class="card">
<h2>About this scanner</h2>
<p><small>GRF records visible match information and evaluates observations. OCR results must be checked manually. A live score is not necessarily a final score. The scanner does not access SportyBet's private systems or reveal hidden outcomes.</small></p>
</div>
</main>

<script>
const photo = document.getElementById("photo");
const preview = document.getElementById("preview");

photo.addEventListener("change", () => {
    const file = photo.files[0];
    if (!file) return;
    preview.src = URL.createObjectURL(file);
    preview.style.display = "block";
});

async function scanImage(){
    const file = photo.files[0];
    const status = document.getElementById("status");
    const button = document.getElementById("scan");

    if(!file){
        status.textContent = "Please choose a screenshot first.";
        return;
    }

    if(!window.Tesseract){
        status.textContent = "OCR library could not load. Check your internet connection.";
        return;
    }

    button.disabled = true;
    status.textContent = "Reading screenshot. Please wait...";

    try{
        const result = await Tesseract.recognize(
            file,
            "eng",
            {
                logger: m => {
                    if(m.status){
                        status.textContent = m.status +
                            (m.progress ? " " + Math.round(m.progress*100) + "%" : "");
                    }
                }
            }
        );

        document.getElementById("ocrText").value = result.data.text;
        status.textContent = "Scan finished. Verify the extracted text below.";
    }catch(error){
        status.textContent = "Scan failed. Try another screenshot.";
    }

    button.disabled = false;
}

async function saveRecord(){
    const payload = {
        home: document.getElementById("home").value,
        away: document.getElementById("away").value,
        home_goals: document.getElementById("hg").value,
        away_goals: document.getElementById("ag").value,
        stage: document.getElementById("stage").value,
        home_odds: document.getElementById("oh").value,
        draw_odds: document.getElementById("od").value,
        away_odds: document.getElementById("oa").value,
        notes: document.getElementById("notes").value,
        extracted_text: document.getElementById("ocrText").value
    };

    const result = document.getElementById("saveStatus");

    try{
        const response = await fetch("/api/observations",{
            method:"POST",
            headers:{"Content-Type":"application/json"},
            body:JSON.stringify(payload)
        });

        const data = await response.json();
        result.textContent = data.message || data.error;

        if(response.ok){
            loadHistory();
        }
    }catch(error){
        result.textContent = "Could not save. Check your connection.";
    }
}

async function loadHistory(){
    const box = document.getElementById("history");

    try{
        const response = await fetch("/api/observations");
        const data = await response.json();

        if(!data.records.length){
            box.innerHTML = "<small>No saved observations yet.</small>";
            return;
        }

        box.innerHTML = data.records.map(r =>
            `<div class="record">
            <b>${escapeText(r.home)} ${r.home_goals} - ${r.away_goals} ${escapeText(r.away)}</b>
            <br><small>${escapeText(r.stage)} • ${escapeText(r.created_at)}</small>
            </div>`
        ).join("");
    }catch(error){
        box.textContent = "Unable to load history.";
    }
}

function escapeText(value){
    return String(value ?? "").replace(/[&<>"']/g, c => ({
        "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
    })[c]);
}

loadHistory();
</script>
</body>
</html>
"""


def connect_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with connect_db() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS observations(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            home TEXT NOT NULL,
            away TEXT NOT NULL,
            home_goals INTEGER NOT NULL,
            away_goals INTEGER NOT NULL,
            stage TEXT NOT NULL,
            home_odds REAL,
            draw_odds REAL,
            away_odds REAL,
            notes TEXT,
            extracted_text TEXT,
            created_at TEXT NOT NULL
        )
        """)


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/api/status")
def status():
    return jsonify({
        "app": APP_NAME,
        "version": VERSION,
        "status": "running",
        "features": [
            "Screenshot upload",
            "Browser OCR",
            "Manual match verification",
            "Observation database",
            "Research history"
        ]
    })


@app.route("/api/observations", methods=["POST"])
def save_observation():
    data = request.get_json(silent=True) or {}

    home = str(data.get("home", "")).strip()
    away = str(data.get("away", "")).strip()

    if not home or not away:
        return jsonify({"error": "Enter both team names."}), 400

    try:
        hg = int(data.get("home_goals"))
        ag = int(data.get("away_goals"))
        if hg < 0 or ag < 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Enter valid non-negative scores."}), 400

    stage = str(data.get("stage", "early"))
    allowed = ["early", "middle", "late", "full_time", "pre_match"]

    if stage not in allowed:
        return jsonify({"error": "Invalid observation stage."}), 400

    def optional_number(key):
        value = data.get(key)
        if value in (None, ""):
            return None
        number = float(value)
        if number <= 0:
            raise ValueError()
        return number

    try:
        oh = optional_number("home_odds")
        od = optional_number("draw_odds")
        oa = optional_number("away_odds")
    except (ValueError, TypeError):
        return jsonify({"error": "Odds must be positive numbers."}), 400

    created = datetime.now(timezone.utc).isoformat()

    with connect_db() as db:
        db.execute("""
        INSERT INTO observations(
            home, away, home_goals, away_goals, stage,
            home_odds, draw_odds, away_odds,
            notes, extracted_text, created_at
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """, (
            home, away, hg, ag, stage,
            oh, od, oa,
            str(data.get("notes", ""))[:2000],
            str(data.get("extracted_text", ""))[:10000],
            created
        ))

    return jsonify({"message": "Observation saved successfully."})


@app.route("/api/observations")
def observations():
    with connect_db() as db:
        rows = db.execute("""
            SELECT * FROM observations ORDER BY id DESC LIMIT 100
        """).fetchall()

    return jsonify({"records": [dict(row) for row in rows]})


@app.errorhandler(413)
def too_large(error):
    return jsonify({"error": "Screenshot is too large. Maximum size is 8 MB."}), 413


init_db()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
                   
