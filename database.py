import sqlite3
import json

DB_PATH = 'kozmetik_analiz.db'


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            ocr_text TEXT,
            safety_score INTEGER DEFAULT 0,
            ingredients_json TEXT DEFAULT '[]',
            summary TEXT DEFAULT '',
            recommendation TEXT DEFAULT '',
            product_type TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


def save_analysis(filename, ocr_text, result):
    params = (
        ocr_text,
        result.get('safety_score', 0),
        json.dumps(result.get('ingredients', []), ensure_ascii=False),
        result.get('summary', ''),
        result.get('recommendation', ''),
        result.get('product_type', ''),
    )
    conn = get_connection()
    existing = conn.execute(
        'SELECT id FROM analyses WHERE filename = ? ORDER BY id DESC LIMIT 1', (filename,)
    ).fetchone()
    if existing:
        conn.execute('''
            UPDATE analyses
               SET ocr_text=?, safety_score=?, ingredients_json=?,
                   summary=?, recommendation=?, product_type=?,
                   created_at=CURRENT_TIMESTAMP
             WHERE id=?
        ''', (*params, existing['id']))
        conn.commit()
        analysis_id = existing['id']
    else:
        cursor = conn.execute('''
            INSERT INTO analyses
                (filename, ocr_text, safety_score, ingredients_json, summary, recommendation, product_type)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (filename, *params))
        conn.commit()
        analysis_id = cursor.lastrowid
    conn.close()
    return analysis_id


def get_ocr_text_by_filename(filename):
    conn = get_connection()
    row = conn.execute(
        'SELECT ocr_text FROM analyses WHERE filename = ? ORDER BY id DESC LIMIT 1', (filename,)
    ).fetchone()
    conn.close()
    return row['ocr_text'] if row else None


def get_analysis_by_id(analysis_id):
    conn = get_connection()
    row = conn.execute('SELECT * FROM analyses WHERE id = ?', (analysis_id,)).fetchone()
    conn.close()
    if not row:
        return None
    analysis = dict(row)
    analysis['ingredients'] = json.loads(analysis['ingredients_json'] or '[]')
    return analysis


def get_all_analyses():
    conn = get_connection()
    rows = conn.execute('SELECT * FROM analyses ORDER BY created_at DESC').fetchall()
    conn.close()
    analyses = []
    for row in rows:
        a = dict(row)
        a['ingredients'] = json.loads(a['ingredients_json'] or '[]')
        analyses.append(a)
    return analyses


def delete_analysis(analysis_id):
    conn = get_connection()
    affected = conn.execute('DELETE FROM analyses WHERE id = ?', (analysis_id,)).rowcount
    conn.commit()
    conn.close()
    return affected > 0
