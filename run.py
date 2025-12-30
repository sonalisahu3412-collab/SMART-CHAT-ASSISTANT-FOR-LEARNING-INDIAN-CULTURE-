# run.py
from flask import Flask, request, jsonify, render_template_string
import os, uuid, random, datetime, json, traceback
import psycopg2
import psycopg2.extras

app = Flask(__name__)

# ----------------- CONFIG - edit these -----------------
DB_CONFIG = {
    "dbname": "indian_culture_db",
    "user": "postgres",
    "password": "postgres",   # <-- change to your DB password
    "host": "localhost",
    "port": "5432"
}
HERITAGE_JSON_FILE = "heritage_dataset.json"
HISTORY_FILE = "chat_history.json"
# -------------------------------------------------------

# In-memory dataset
CULTURE_DATA = []

# ---------- DB helpers ----------
def get_db_connection():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print("DB connection error:", e)
        return None

def load_data_from_db():
    """
    Expects table heritage_data with columns:
      category (text), intent (text), item_name (text), details (jsonb or text)
    Returns: list of blocks: {category, intent, items: [ {...}, ... ]}
    """
    conn = get_db_connection()
    if not conn:
        raise RuntimeError("Unable to connect to DB")
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT category, intent, item_name, details FROM heritage_data;")
        rows = cur.fetchall()
        groups = {}
        for r in rows:
            cat = r.get("category") or "Misc"
            intent = r.get("intent") or ""
            key = (cat, intent)
            if key not in groups:
                groups[key] = {"category": cat, "intent": intent, "items": []}
            details = r.get("details")
            try:
                if isinstance(details, (str, bytes)):
                    item_obj = json.loads(details)
                elif isinstance(details, dict):
                    item_obj = details
                else:
                    item_obj = {}
            except Exception:
                item_obj = {}
            item_name = r.get("item_name") or item_obj.get("name") or "Unknown"
            item_obj["name"] = item_name
            groups[key]["items"].append(item_obj)
        return list(groups.values())
    finally:
        conn.close()

def load_data_from_json():
    try:
        with open(HERITAGE_JSON_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            return []
    except Exception as e:
        print("Failed to load JSON file:", e)
        return []

def reload_culture_data():
    global CULTURE_DATA
    try:
        CULTURE_DATA = load_data_from_db()
        print("Loaded CULTURE_DATA from PostgreSQL (heritage_data).")
    except Exception as e:
        print("Could not load from DB - falling back to JSON file. Error:", e)
        CULTURE_DATA = load_data_from_json()
        if CULTURE_DATA:
            print("Loaded CULTURE_DATA from JSON file.")
        else:
            print("No data loaded. Ensure DB or heritage_dataset.json exists.")

# initially load
reload_culture_data()

# ---------- History persistence ----------
def init_history():
    base = {"chats": [], "score": 0}
    if not os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "w", encoding="utf-8") as wf:
            json.dump(base, wf, indent=2, ensure_ascii=False)
    return base

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return init_history()
    with open(HISTORY_FILE, "r", encoding="utf-8") as rf:
        try:
            return json.load(rf)
        except:
            return init_history()

def save_history(data):
    with open(HISTORY_FILE, "w", encoding="utf-8") as wf:
        json.dump(data, wf, indent=2, ensure_ascii=False)

init_history()

# ---------- Keyword detection (improved) ----------
def detect_key(query):
    q = query.lower()
    # special: request for all/detailed/full
    if any(w in q for w in ["all", "detailed", "detail", "full", "complete", "everything"]):
        return "all"
    if any(w in q for w in ["who built", "kisne", "banwaya", "banaya", "founder", "built by"]):
        return "built_by"
    if any(w in q for w in ["when", "kab", "year", "date", "bana tha", "when was", "year of"]):
        return "year"
    if any(w in q for w in ["where", "kaha", "location", "place", "located"]):
        return "location"
    if any(w in q for w in ["material", "kis se bana", "made of", "material"]):
        return "material"
    if any(w in q for w in ["birth", "born", "janm", "birthday"]):
        return "birth"
    if any(w in q for w in ["book", "books", "likhi", "written", "book by"]):
        return "books"
    if any(w in q for w in ["ritual", "manaye", "celebrate", "festival", "rituals"]):
        return "rituals"
    if any(w in q for w in ["script"]):
        return "script"
    if any(w in q for w in ["region", "state", "boli jati", "region"]):
        return "region"
    if any(w in q for w in ["origin", "kahase", "start hua", "origin"]):
        return "origin"
    if any(w in q for w in ["ingredient", "consist", "bana hai", "ingredients"]):
        return "ingredients"
    if any(w in q for w in ["fun fact", "funfact", "fun_fact", "fact", "interesting", "did you know"]):
        return "fun_fact"
    if any(w in q for w in ["contribution", "contributions", "major", "major contributions", "contributed"]):
        return "major_contributions"
    if any(w in q for w in ["legacy", "lagacy", "legacy of", "legacy."]):
        return "legacy"
    if any(w in q for w in ["about", "kya", "description", "tell me", "detail", "what is", "what's", "who is"]):
        return "description"
    # Taj Mahal Intent Detection Rules

    if any(w in q for w in ["history", "kab bana", "ka itihas", "past", "historical"]):
        return "history"
    if any(w in q for w in ["why built", "kyun", "kisliye", "purpose", "reason"]):
        return "why_built"
    if any(w in q for w in ["builder", "kisne banaya", "who built", "banwaya", "made by", "built by"]):
        return "builder"
    if any(w in q for w in ["start year", "kab shuru", "when start", "start"]):
        return "start_year"
    if any(w in q for w in ["construction time", "kitna time", "how long", "years taken"]):
        return "construction_time"
    if any(w in q for w in ["how many years", "years to build", "kitne saal lage"]):
        return "years_to_build"
    if any(w in q for w in ["chief architect", "designer", "architect"]):
        return "chief_architect"
    if any(w in q for w in ["artisans", "workers", "mazdoor", "kitne log"]):
        return "artisans"
    if any(w in q for w in ["workers origin", "craftsmen origin", "kahan se aaye"]):
        return "workers_origin"
    if any(w in q for w in ["purpose", "kyun banaya", "maqsad"]):
        return "purpose"
    if any(w in q for w in ["description", "about", "kya hai", "tell me", "detail", "what is"]):
        return "description"
    if any(w in q for w in ["marble", "kis pathar", "kis marble", "makrana"]):
        return "marble"
    if any(w in q for w in ["symmetry", "structure balance", "design balance"]):
        return "symmetry"
    if any(w in q for w in ["height", "uchai", "dome height"]):
        return "height"
    if any(w in q for w in ["minaret", "tower", "pillars"]):
        return "minarets"
    if any(w in q for w in ["charbagh", "garden layout", "garden"]):
        return "charbagh"
    if any(w in q for w in ["reflecting pool", "reflection", "water pool"]):
        return "reflecting_pool"
    if any(w in q for w in ["pietra dura", "inlay work", "stones art"]):
        return "pietra_dura"
    if any(w in q for w in ["calligraphy", "likhawat", "quran verses"]):
        return "calligraphy"
    if any(w in q for w in ["color change", "colour change", "shade change"]):
        return "color_change"
    if any(w in q for w in ["architecture", "design", "style"]):
        return "architecture"
    if any(w in q for w in ["platform", "base", "foundation"]):
        return "platform"
    if any(w in q for w in ["minaret tilt", "tilted towers"]):
        return "minaret_tilt"
    if any(w in q for w in ["interior", "inside", "chamber shape"]):
        return "chamber_shape"
    if any(w in q for w in ["cenotaph", "fake tomb"]):
        return "cenotaphs"
    if any(w in q for w in ["real grave", "actual tomb", "crypt"]):
        return "real_graves"
    if any(w in q for w in ["stones used", "semi precious stones"]):
        return "stones_used"
    if any(w in q for w in ["location", "kahan hai", "where"]):
        return "location"
    if any(w in q for w in ["city", "kaun sa city"]):
        return "city"
    if any(w in q for w in ["state", "kaun sa state"]):
        return "state"
    if any(w in q for w in ["built by", "banaya kisne"]):
        return "built_by"
    if any(w in q for w in ["which year", "kis year", "year built"]):
        return "year"
    if any(w in q for w in ["start", "starting time"]):
        return "start"
    if any(w in q for w in ["completion", "complete kab hua"]):
        return "completion"
    if any(w in q for w in ["significance", "importance", "ka mahatva"]):
        return "significance"
    if any(w in q for w in ["unesco", "world heritage"]):
        return "unesco_year"
    if any(w in q for w in ["world wonder", "7 wonders"]):
        return "world_wonder"
    if any(w in q for w in ["symbol of love", "love symbol"]):
        return "symbol_of_love"
    if any(w in q for w in ["famous", "why famous"]):
        return "famous"
    if any(w in q for w in ["fun fact", "interesting fact"]):
        return "fun_fact"
    if any(w in q for w in ["minaret reason", "tilt reason"]):
        return "minaret_reason"
    if any(w in q for w in ["construction details", "how constructed"]):
        return "construction_details"
    if any(w in q for w in ["elephants", "transport", "materials transport"]):
        return "elephants"
    if any(w in q for w in ["workshops", "on-site workshops"]):
        return "workshops"
    if any(w in q for w in ["craftsmen", "origin craftsmen"]):
        return "craftsmen_origin"
    if any(w in q for w in ["materials", "material used"]):
        return "materials"
    if any(w in q for w in ["stone types", "kis type ke stone"]):
        return "stone_types"
    if any(w in q for w in ["used marble", "marble type"]):
        return "used_marble"
    if any(w in q for w in ["sandstone"]):
        return "sandstone"
    if any(w in q for w in ["cultural importance", "culture"]):
        return "cultural_importance"
    if any(w in q for w in ["literature", "poetry", "writers"]):
        return "literature_importance"
    if any(w in q for w in ["tourism", "tourist", "visitors"]):
        return "tourism_importance"
    if any(w in q for w in ["visiting info", "visit details"]):
        return "visiting_info"
    if any(w in q for w in ["opening time", "kitne baje khulta"]):
        return "opening_time"
    if any(w in q for w in ["closing time", "kab band hota"]):
        return "closing_time"
    if any(w in q for w in ["closed day", "band kab hota", "friday closed"]):
        return "closed_day"
    if any(w in q for w in ["night view", "night seeing"]):
        return "night_viewing"
    if any(w in q for w in ["entry gate", "gate", "gate info"]):
        return "entry_gates"
    if any(w in q for w in ["myths", "rumors", "afsana"]):
        return "myths"
    if any(w in q for w in ["black taj", "kala taj"]):
        return "black_taj"
    if any(w in q for w in ["workers hands", "hands cut"]):
        return "workers_hands"
    if any(w in q for w in ["protection", "environment", "pollution"]):
        return "protection"
    if any(w in q for w in ["ttz", "taj trapezium zone"]):
        return "ttz"
    if any(w in q for w in ["pollution protection", "air quality"]):
        return "pollution_protection"
    if any(w in q for w in ["mud pack", "multani mitti"]):
        return "mud_pack"
    if any(w in q for w in ["marble cleaning", "cleaning process"]):
        return "marble_cleaning"

# ---------- Searching and reply generation ----------
def format_all_fields(item):
    # Return a labeled, ordered string of all non-empty fields
    parts = []
    order = ["name","birth","year","history","description","architecture_details","location","built_by","significance","fun_fact",
             "ingredients","origin","cooking_notes","major_contributions","legacy","script","region","fact","description"]
    seen = set()
    # include all string fields
    for k in order:
        if k in item and item.get(k):
            val = item.get(k)
            if isinstance(val, list):
                val = ", ".join(val)
            parts.append(f"{k.replace('_',' ').title()}: {val}")
            seen.add(k)
    # include remaining keys
    for k, v in item.items():
        if k in seen: continue
        if isinstance(v, str) and v.strip():
            parts.append(f"{k.replace('_',' ').title()}: {v}")
        elif isinstance(v, list):
            parts.append(f"{k.replace('_',' ').title()}: {', '.join(map(str,v))}")
        elif isinstance(v, dict):
            parts.append(f"{k.replace('_',' ').title()}: {json.dumps(v, ensure_ascii=False)}")
    return "\n".join(parts) if parts else "No detailed info available."

def get_culture_info_from_memory(user_query):
    """
    Improved strategy:
      - detect target key (detect_key)
      - try exact name substring match (case-insensitive)
      - if 'all' requested -> return all labeled fields
      - if explicit key requested and exists -> return that field
      - else search across fields by tokens
      - fallback message
    """
    key = detect_key(user_query)
    ql = user_query.lower()

    # 1) Exact name substring match (prefer longest matching name)
    matched_item = None
    matched_name_len = 0
    for block in CULTURE_DATA:
        for item in block.get("items", []):
            name = (item.get("name") or "").strip()
            if not name: continue
            if name.lower() in ql and len(name) > matched_name_len:
                matched_item = item
                matched_name_len = len(name)
    # 2) If not matched by full name, try token matching (words >3 chars)
    if not matched_item:
        tokens = [t for t in ql.split() if len(t) > 3]
        best = None
        best_score = 0
        for block in CULTURE_DATA:
            for item in block.get("items", []):
                item_text = " ".join([str(x) for x in item.values() if isinstance(x, (str, int))]).lower()
                score = sum(1 for tok in tokens if tok in item_text)
                if score > best_score:
                    best_score = score
                    best = item
        if best_score > 0:
            matched_item = best

    # If matched item found
    if matched_item:
        # if 'all' requested -> return full labeled info
        if key == "all":
            return format_all_fields(matched_item)

        # Normalize some known alternative keys
        map_keys = {
            "fun_fact": ["fun_fact","fun fact","funfact","funFact","funFact"],
            "built_by": ["built_by","built by","builtby","built"],
            "year": ["year","years","date","built"],
            "birth": ["birth","born","birth date"],
            "major_contributions": ["major_contributions","major contributions","contributions","major"],
            "legacy": ["legacy"],
            "description": ["description","about","details","detail"],
            "ingredients": ["ingredients"],
            "history": ["history"],
            "location": ["location"],
            "script": ["script"],
            "origin": ["origin"]
        }
        # direct match
        if key in matched_item and matched_item.get(key):
            val = matched_item.get(key)
            if isinstance(val, list):
                val = ", ".join(val)
            return f"{matched_item.get('name')}: {val}"
        # try alias lookup
        for canonical, aliases in map_keys.items():
            if key == canonical:
                if canonical in matched_item and matched_item.get(canonical):
                    return f"{matched_item.get('name')}: {matched_item.get(canonical)}"
        # Try some common fields
        for prefer in ["description","history","significance","architecture_details","description"]:
            if prefer in matched_item and matched_item.get(prefer):
                return f"{matched_item.get('name')}: {matched_item.get(prefer)}"
        # As last resort, return all fields
        return format_all_fields(matched_item)

    # If no matched item at all, attempt small-keyword answers (like "what is taj"?)
    # Attempt to find items whose any string field contains any long token
    tokens = [t for t in ql.split() if len(t) > 3]
    if tokens:
        for block in CULTURE_DATA:
            for item in block.get("items", []):
                for v in item.values():
                    if isinstance(v, str):
                        for tok in tokens:
                            if tok in v.lower():
                                # return description if present
                                if item.get("description"):
                                    return f"{item.get('name')}: {item.get('description')}"
                                return format_all_fields(item)
    return "Sorry — I don't have data for that exact request. Try using the name or a different phrasing."

# ---------------- Chat APIs ----------------
@app.route("/api/new_chat", methods=["POST"])
def api_new_chat():
    data = load_history()
    chat_id = str(uuid.uuid4())
    now = datetime.datetime.now().isoformat()
    new_chat = {"id": chat_id, "created_at": now, "first_question": "", "messages": []}
    data["chats"].insert(0, new_chat)
    save_history(data)
    return jsonify({"status":"ok","chat_id":chat_id})

@app.route("/api/post_message", methods=["POST"])
def api_post_message():
    body = request.json or {}
    chat_id = body.get("chat_id")
    message = (body.get("message") or "").strip()
    if not chat_id or not message:
        return jsonify({"status":"error","reply":"Invalid request."})
    data = load_history()
    for chat in data["chats"]:
        if chat["id"] == chat_id:
            try:
                chat["messages"].append({"sender":"user","text":message,"ts":datetime.datetime.now().isoformat()})
                if not chat["first_question"]:
                    chat["first_question"] = message
                reply = get_culture_info_from_memory(message)
                chat["messages"].append({"sender":"bot","text":reply,"ts":datetime.datetime.now().isoformat()})
                save_history(data)
                return jsonify({"status":"ok","reply":reply})
            except Exception:
                traceback.print_exc()
                return jsonify({"status":"error","reply":"Internal error while searching. Try again."})
    return jsonify({"status":"error","reply":"Chat not found."})

@app.route("/api/get_chats", methods=["GET"])
def api_get_chats():
    data = load_history()
    chats = [{"id":c["id"], "created_at":c["created_at"], "first_question":c.get("first_question","(no question yet)")} for c in data["chats"]]
    return jsonify({"chats":chats, "score": data.get("score",0)})

@app.route("/api/get_chat/<chat_id>", methods=["GET"])
def api_get_chat(chat_id):
    data = load_history()
    for chat in data["chats"]:
        if chat["id"] == chat_id:
            return jsonify({"chat":chat})
    return jsonify({"chat":None})

@app.route("/api/clear_history", methods=["POST"])
def api_clear_history():
    data = load_history()
    data["chats"] = []
    save_history(data)
    return jsonify({"status":"ok","score": data.get("score",0)})

# ---------- Quiz logic (now 5 questions per round) ----------
def generate_quiz_round(num_questions=5):
    pool = []
    for block in CULTURE_DATA:
        for it in block.get("items", []):
            pool.append((block.get("category",""), it))
    if not pool:
        return []
    # if pool small, duplicate
    if len(pool) < num_questions:
        pool = pool * ((num_questions // len(pool)) + 2)

    questions = []
    used = set()
    attempt = 0
    while len(questions) < num_questions and attempt < 1000:
        attempt += 1
        cat, item = random.choice(pool)
        identifier = (item.get("name",""), cat)
        if identifier in used:
            continue
        # choose a key that has a short-ish string value
        candidate_keys = []
        for k, v in item.items():
            if k == "name": continue
            if isinstance(v, str) and 5 < len(v) < 120:
                candidate_keys.append(k)
        # prefer some keys
        prefer = ["birth","year","location","script","origin","built_by","fun_fact"]
        chosen_key = None
        for p in prefer:
            if p in candidate_keys:
                chosen_key = p
                break
        if not chosen_key and candidate_keys:
            chosen_key = random.choice(candidate_keys)
        if not chosen_key:
            continue
        correct = item.get(chosen_key)
        if not correct:
            continue
        # prepare wrong options
        wrongs = []
        candidates = []
        for c2, other in pool:
            if other is item: continue
            val = other.get(chosen_key, "")
            if isinstance(val, str) and val and val != correct:
                candidates.append(val)
        random.shuffle(candidates)
        for w in candidates:
            if len(wrongs) >= 3:
                break
            # shorten wrong option if too long
            if len(w) > 80:
                w = w[:70] + "..."
            wrongs.append(w)
        # fabricate short plausible wrongs if not enough
        while len(wrongs) < 3:
            fake = "Unknown"
            if isinstance(correct, str) and len(correct) > 20:
                fake = correct[:18] + "..."
            wrongs.append(fake)
        options = wrongs[:3] + [correct]
        # ensure options trimmed
        options = [ (o if len(o) <= 80 else o[:77] + "...") for o in options ]
        random.shuffle(options)
        q_text = f"What is the {chosen_key.replace('_',' ')} of '{item.get('name')}'?"
        questions.append({
            "id": str(uuid.uuid4()),
            "question": q_text,
            "options": options,
            "answer": correct,
            "meta": {"name": item.get("name"), "category": cat, "key": chosen_key}
        })
        used.add(identifier)
    return questions

@app.route("/api/quiz_round", methods=["GET"])
def api_quiz_round():
    round_qs = generate_quiz_round(5)
    data = load_history()
    data["_last_quiz"] = round_qs
    save_history(data)
    questions_for_client = [{"id":q["id"], "question":q["question"], "options": q["options"]} for q in round_qs]
    return jsonify({"questions": questions_for_client})

@app.route("/api/quiz_submit", methods=["POST"])
def api_quiz_submit():
    body = request.json or {}
    answers = body.get("answers", {})
    data = load_history()
    round_qs = data.get("_last_quiz", [])
    correct_count = 0
    per_question = {}
    for q in round_qs:
        qid = q["id"]
        correct = q["answer"]
        selected = answers.get(qid)
        ok = (selected == correct)
        per_question[qid] = {"selected": selected, "correct": correct, "ok": ok}
        if ok:
            correct_count += 1
    points_awarded = correct_count
    data["score"] = data.get("score",0) + points_awarded
    if "_last_quiz" in data:
        del data["_last_quiz"]
    save_history(data)
    return jsonify({"correct": correct_count, "points_awarded": points_awarded, "total_score": data["score"], "per_question": per_question})

# ---------- Admin reload ----------
@app.route("/api/reload_data", methods=["POST"])
def api_reload_data():
    try:
        reload_culture_data()
        return jsonify({"status":"ok", "message":"CULTURE_DATA reloaded."})
    except Exception as e:
        return jsonify({"status":"error", "message": str(e)}), 500

# ---------- UI Templates (single-page) ----------
PAGE_HTML = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SmartIndian Cultural — Chatboot</title>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;500;700&display=swap" rel="stylesheet">
<style>
:root{
  --bg:#f3f6fb;
  --card:#ffffff;
  --accent:#0b5ed7;
  --muted:#6b7280;
  --bot:#e8f3ff;
  --user:#0b5ed7;
}
*{box-sizing:border-box}
body{font-family:'Poppins',sans-serif;margin:0;background:var(--bg);min-height:100vh}
.container{max-width:1000px;margin:28px auto;padding:18px;display:grid;grid-template-columns:320px 1fr;gap:18px}
.sidebar{background:var(--card);padding:16px;border-radius:12px;box-shadow:0 6px 22px rgba(10,25,56,0.06)}
.header{font-weight:700;color:var(--accent);font-size:1.05rem;margin-bottom:6px}
.small{font-size:0.9rem;color:var(--muted);margin-bottom:12px}
.list{height:350px;overflow:auto;border-radius:10px;padding:8px;background:#fbfdff;border:1px solid #eef5ff}
.chat-item{padding:10px;border-radius:8px;margin-bottom:8px;cursor:pointer}
.chat-item:hover{background:#f5f9ff}
.controls{display:flex;gap:8px;margin-top:12px}
.btn{background:var(--accent);color:white;border:none;padding:8px 10px;border-radius:8px;cursor:pointer}
.btn.secondary{background:#eef6ff;color:var(--accent);border:1px solid #d7e3ff}
.score-badge{background:#fff;color:var(--accent);border:1px solid rgba(11,94,215,0.12);padding:6px 10px;border-radius:10px;font-weight:700}
.main{display:flex;flex-direction:column;gap:12px}
.headerbar{background:linear-gradient(90deg,var(--accent),#0667c6);color:white;padding:12px 16px;border-radius:12px;display:flex;justify-content:space-between;align-items:center}
.chatbox{display:flex;flex-direction:column;height:80vh;background:var(--card);border-radius:12px;box-shadow:0 6px 20px rgba(13,38,76,0.06)}
#messages{flex:1;padding:18px;overflow-y:auto;scroll-behavior:smooth}
.msg{max-width:78%;padding:10px 14px;border-radius:12px;margin:8px 0;line-height:1.4;white-space:pre-wrap}
.msg.user{background:var(--user);color:white;margin-left:auto;border-bottom-right-radius:4px}
.msg.bot{background:var(--bot);color:#072a5b;border-bottom-left-radius:4px}
.input-row{display:flex;padding:12px;border-top:1px solid #f0f3fa;gap:8px;align-items:center;background:#fff;position:sticky;bottom:0;}
#userInput{flex:1;padding:10px;border-radius:10px;border:1px solid #e6e9ef}
.icon-btn{background:#fff;border:1px solid #e6e9ef;padding:8px;border-radius:8px;cursor:pointer}
@media (max-width:980px){.container{grid-template-columns:1fr; padding:10px}}
</style>
</head>
<body>
  <div class="container">
    <div class="sidebar">
      <div class="header">Chat History</div>
      <div class="small">Only first question of each chat is shown.</div>
      <div style="display:flex;gap:8px;align-items:center;margin-bottom:8px">
        <div style="flex:1"><div class="score-badge">Score: <span id="scoreSmall">0</span></div></div>
      </div>
      <div class="list" id="chatsList"></div>
      <div class="controls">
        <button id="newChatBtn" class="btn">➕ New Chat</button>
        <button id="clearHistory" class="btn secondary">🧹 Clear</button>
        <button id="reloadData" class="btn secondary">🔁 Reload</button>
      </div>
      <div style="margin-top:10px" class="small">Data loads from PostgreSQL or JSON fallback.</div>
    </div>

    <div class="main">
      <div class="headerbar">
        <div style="font-weight:700">SmartIndian Cultural — Chatboot</div>
        <div style="display:flex;gap:12px;align-items:center">
          <div class="score-badge">Score: <span id="scoreTop">0</span></div>
          <a href="/quiz" target="_blank"><button class="btn secondary">▶ Play Quiz</button></a>
        </div>
      </div>

      <div class="chatbox">
        <div id="messages"></div>
        <form id="chatForm" class="input-row" onsubmit="return false;">
          <button id="ttsBtn" title="Toggle Voice" class="icon-btn">🔊</button>
          <input id="userInput" autocomplete="off" placeholder="Type your question here..." />
          <button id="sendBtn" class="btn" type="submit">Send</button>
        </form>
      </div>
    </div>
  </div>

<script>
let currentChatId=null,chats=[],lastBotReply="",speech=null,speaking=false;
const MSGS=document.getElementById('messages');

function escapeHtml(s){return s?String(s).replaceAll('<','&lt;').replaceAll('>','&gt;'):''}

async function fetchChats(){
  const r=await fetch('/api/get_chats');const d=await r.json();
  chats=d.chats||[];document.getElementById('scoreTop').textContent=d.score||0;
  document.getElementById('scoreSmall').textContent=d.score||0;
  renderChats();
  if(chats.length>0)loadChat(chats[0].id);
  else{
    const r2=await fetch('/api/new_chat',{method:'POST'});const d2=await r2.json();
    currentChatId=d2.chat_id;clearMessages();
    appendBot("👋 Hello! Ask me anything about Indian heritage, festivals or personalities.");
    fetchChats();
  }
}

function renderChats(){
  const el=document.getElementById('chatsList');el.innerHTML="";
  if(chats.length===0){el.innerHTML="<div style='color:#6b7280'>No chats yet.</div>";return;}
  chats.forEach(c=>{
    const div=document.createElement('div');div.className='chat-item';
    div.innerHTML=`<div style="font-weight:600">${escapeHtml(c.first_question||"(new chat)")}</div>
    <div style="font-size:0.8rem;color:#6b7280">${new Date(c.created_at).toLocaleString()}</div>`;
    div.onclick=()=>loadChat(c.id);el.appendChild(div);
  });
}

async function loadChat(id){
  currentChatId=id;const r=await fetch('/api/get_chat/'+id);const d=await r.json();
  clearMessages();const chat=d.chat;
  if(!chat||!chat.messages.length){appendBot("👋 Hello! Ask me anything.");return;}
  for(const m of chat.messages){if(m.sender==='user')appendUser(m.text);else appendBot(m.text);}
}

async function createNewChat(){
  const r=await fetch('/api/new_chat',{method:'POST'});const d=await r.json();
  if(d.chat_id){currentChatId=d.chat_id;clearMessages();
    appendBot("👋 Hello! Ask me anything about Indian heritage.");fetchChats();}
}
function clearMessages(){MSGS.innerHTML="";}
function appendUser(t){const d=document.createElement('div');d.className='msg user';d.textContent=t;MSGS.appendChild(d);MSGS.scrollTop=MSGS.scrollHeight;}
function appendBot(t){lastBotReply=t;const d=document.createElement('div');d.className='msg bot';d.textContent=t;MSGS.appendChild(d);MSGS.scrollTop=MSGS.scrollHeight;}

async function sendMessage(text){
  if(!currentChatId){alert('Start a new chat.');return;}
  appendUser(text);document.getElementById('userInput').value="";appendBot("⏳ Thinking...");
  const r=await fetch('/api/post_message',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({chat_id:currentChatId,message:text})});
  const d=await r.json();const bots=document.querySelectorAll('.msg.bot');if(bots.length)bots[bots.length-1].textContent=d.reply;lastBotReply=d.reply;fetchChats();
}

// Text-to-Speech toggle
document.getElementById('ttsBtn').addEventListener('click',()=>{
  if(!('speechSynthesis'in window)){alert('TTS not supported');return;}
  if(speaking){window.speechSynthesis.cancel();speaking=false;document.getElementById('ttsBtn').textContent='🔊';return;}
  if(!lastBotReply){alert('No reply to speak');return;}
  const utter=new SpeechSynthesisUtterance(lastBotReply);
  utter.onend=()=>{speaking=false;document.getElementById('ttsBtn').textContent='🔊';};
  speaking=true;document.getElementById('ttsBtn').textContent='🔇';
  window.speechSynthesis.speak(utter);
});

// DOM actions
document.getElementById('chatForm').addEventListener('submit',async e=>{
  e.preventDefault();const t=document.getElementById('userInput').value.trim();if(!t)return;await sendMessage(t);
});
document.getElementById('newChatBtn').addEventListener('click',createNewChat);
document.getElementById('clearHistory').addEventListener('click',async()=>{
  if(!confirm('Clear all chat history?'))return;
  await fetch('/api/clear_history',{method:'POST'});fetchChats();clearMessages();
});
document.getElementById('reloadData').addEventListener('click',async()=>{
  const r=await fetch('/api/reload_data',{method:'POST'});const j=await r.json();alert(j.message||JSON.stringify(j));
});

fetchChats();
</script>
</body>
</html>
"""

# ---------- QUIZ PAGE ----------
QUIZ_HTML = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SmartIndian Cultural Quiz — Play</title>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;500;700&display=swap" rel="stylesheet">
<style>
:root{--bg:#f4f6fb;--accent:#0b5ed7;--accent2:#14b8a6}
*{box-sizing:border-box}
body{font-family:'Poppins',sans-serif;margin:0;background:var(--bg);display:flex;justify-content:center;align-items:flex-start;padding:32px}
.container{width:880px;background:#fff;border-radius:14px;box-shadow:0 10px 40px rgba(2,6,23,0.08);overflow:hidden}
.header{background:linear-gradient(90deg,var(--accent),#0667c6);color:white;padding:18px 22px;display:flex;justify-content:space-between;align-items:center}
.title{font-weight:700;font-size:1.1rem}
.score-box{background:rgba(255,255,255,0.08);padding:8px 12px;border-radius:10px;font-weight:700}
.content{padding:22px}
.card{border:1px solid #f0f3fb;padding:14px;border-radius:10px;margin-bottom:12px;background:#fcfeff}
.options label{display:block;padding:8px;border-radius:8px;margin-bottom:6px;border:1px solid transparent;cursor:pointer}
.options input{margin-right:10px}
.submit-btn{background:var(--accent2);color:white;border:none;padding:10px 18px;border-radius:10px;font-weight:700;cursor:pointer}
.quit-btn{background:#ef4444;color:white;border:none;padding:10px 14px;border-radius:10px;font-weight:700;cursor:pointer}
.result{padding:12px;border-radius:10px;background:#f7fff5;border:1px solid #e6f6e6;font-weight:700}
.option-correct{background:#e6f2ff;border-color:#b6d9ff;color:#073763}
.option-wrong{background:#fff0f0;border-color:#ffc7c7;color:#6b1515}
</style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div class="title">SmartIndian Cultural — Quiz</div>
      <div style="display:flex;gap:10px;align-items:center">
        <div class="score-box">Score: <span id="scoreTop">0</span></div>
        <a href="/"><button class="quit-btn">Quit to Chat</button></a>
      </div>
    </div>

    <div class="content">
      <div id="quizArea">
        <div style="padding:12px;border-radius:10px;background:#fbfdff;border:1px dashed #eef5ff">
          Click <b>Start Quiz</b> to play 5-question rounds.
        </div>
      </div>

      <div style="margin-top:12px;display:flex;gap:12px;align-items:center">
        <button id="startBtn" class="submit-btn">Start Quiz</button>
        <button id="submitBtn" class="submit-btn" style="display:none">Submit</button>
        <div id="statusMsg" style="font-weight:600;margin-left:12px"></div>
      </div>
    </div>
  </div>

<script>
let lastRound=[];

async function fetchScore(){
  const res=await fetch('/api/get_chats');
  const data=await res.json();
  document.getElementById('scoreTop').textContent=data.score||0;
}
fetchScore();

document.getElementById('startBtn').addEventListener('click',startQuiz);

async function startQuiz(){
  const res=await fetch('/api/quiz_round');
  const data=await res.json();
  const qs=data.questions||[];
  lastRound=qs;
  renderQuestions(qs);
  document.getElementById('submitBtn').style.display='inline-block';
}

function renderQuestions(qs){
  const area=document.getElementById('quizArea');
  area.innerHTML="";
  const form=document.createElement('form');
  form.id='quizForm';
  qs.forEach((q,idx)=>{
    const card=document.createElement('div');
    card.className='card';
    const qdiv=document.createElement('div');
    qdiv.style.fontWeight='600';
    qdiv.innerText='Q'+(idx+1)+'. '+q.question;
    card.appendChild(qdiv);
    const opts=document.createElement('div');
    opts.className='options';
    q.options.forEach(op=>{
      const label=document.createElement('label');
      const rad=document.createElement('input');
      rad.type='radio';rad.name=q.id;rad.value=op;rad.required=true;
      label.appendChild(rad);
      label.appendChild(document.createTextNode(' '+op));
      opts.appendChild(label);
    });
    card.appendChild(opts);
    form.appendChild(card);
  });
  area.appendChild(form);
}

document.getElementById('submitBtn').addEventListener('click',async()=>{
  const frm=document.getElementById('quizForm');
  if(!frm||!frm.checkValidity()){alert('Answer all questions first.');return;}
  const formData=new FormData(frm);
  const answers={};
  lastRound.forEach(q=>{answers[q.id]=formData.get(q.id);});
  const resp=await fetch('/api/quiz_submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({answers})});
  const res=await resp.json();
  showResult(res);
});

function showResult(res){
  const area=document.getElementById('quizArea');
  area.innerHTML='<div class="result">You scored '+res.correct+' / '+lastRound.length+' | Points: '+res.points_awarded+'</div>';
  lastRound.forEach((q,idx)=>{
    const card=document.createElement('div');
    card.className='card';
    const qdiv=document.createElement('div');
    qdiv.style.fontWeight='600';
    qdiv.innerText='Q'+(idx+1)+'. '+q.question;
    card.appendChild(qdiv);
    const opts=document.createElement('div');
    opts.className='options';
    const per=res.per_question[q.id]||{};
    q.options.forEach(op=>{
      const label=document.createElement('label');
      label.innerText=op;
      if(op===per.correct)label.classList.add('option-correct');
      if(per.selected===op && op!==per.correct)label.classList.add('option-wrong');
      opts.appendChild(label);
    });
    card.appendChild(opts);
    area.appendChild(card);
  });
  fetchScore();
}
</script>
</body>
</html>
"""


# ---------- Routes ----------
@app.route("/")
def home():
    return render_template_string(PAGE_HTML)

@app.route("/quiz")
def quiz_page():
    return render_template_string(QUIZ_HTML)

if __name__ == "__main__":
    # Local dev; set debug False in production
    app.run(debug=True, host="0.0.0.0", port=5001)