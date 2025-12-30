import psycopg2
import json

# ✅ Step 1: PostgreSQL connection setup
conn = psycopg2.connect(
    dbname="indian_culture_db",   # apne DB ka naam
    user="postgres",              # apna username
    password="1234",          # apna actual password
    host="localhost",
    port="5432"
)
cur = conn.cursor()

# ✅ Step 2: Agar table pehle se hai to use hatao (optional)
cur.execute("DROP TABLE IF EXISTS heritage_data;")

# ✅ Step 3: Nayi table create karo
cur.execute("""
CREATE TABLE heritage_data (
    id SERIAL PRIMARY KEY,
    category TEXT,
    intent TEXT,
    item_name TEXT,
    details JSONB
);
""")
conn.commit()

print("✅ Table 'heritage_data' created successfully.\n")

# ✅ Step 4: JSON file load karo
try:
    with open("heritage_dataset.json", "r", encoding="utf-8") as file:
        data = json.load(file)
except Exception as e:
    print("❌ JSON load karne me error:", e)
    cur.close()
    conn.close()
    exit()

# ✅ Step 5: Data insert karo database me
for block in data:
    category = block.get("category", "")
    intent = block.get("intent", "")

    for item in block.get("items", []):
        cur.execute("""
            INSERT INTO heritage_data (category, intent, item_name, details)
            VALUES (%s, %s, %s, %s)
        """, (
            category,
            intent,
            item.get("name", ""),
            json.dumps(item, ensure_ascii=False)  # emoji safe insertion
        ))

# ✅ Step 6: Save aur close
conn.commit()
cur.close()
conn.close()

print("🎉 All heritage data inserted successfully into PostgreSQL!")