from flask import Flask, request, render_template, send_from_directory, redirect, url_for, flash
import pandas as pd
from collections import defaultdict
import os
import uuid
import json
import tempfile
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.urandom(24)

OUT_DIR = os.path.join(tempfile.gettempdir(), "assignments_results")
os.makedirs(OUT_DIR, exist_ok=True)


# === Core algorithm ===
def process_dataframe(df: pd.DataFrame, workers: list):
    df = df.copy()

    # === Clean and sort ===
    if "№ п/п" in df.columns:
        df["№ п/п"] = pd.to_numeric(df["№ п/п"], errors="coerce")
        df = df.sort_values(by="№ п/п", ignore_index=True)

    # === Normalize time ===
    time_col = "Затрати часу, хв"
    if time_col not in df.columns:
        df[time_col] = 0.0
    else:
        df[time_col] = (
            df[time_col]
            .astype(str)
            .str.replace('\xa0', '', regex=False)
            .str.replace(' ', '', regex=False)
            .str.replace(',', '.', regex=False)
        )
        df[time_col] = pd.to_numeric(df[time_col], errors="coerce").fillna(0.0).round(2)

    equipments = df.get("Обладнання", pd.Series(dtype=object)).unique()

    # === Default workers if none provided ===
    if not workers:
        workers = []
        wid = 1
        for eq in equipments:
            if pd.isna(eq):
                continue
            workers.append({"id": wid, "grade": 4, "equipment": str(eq)})
            wid += 1

    # === Assignment algorithm ===
    assignments = defaultdict(list)
    worker_loads = defaultdict(float)

    for equipment, group in df.groupby("Обладнання"):
        available = [w for w in workers if w["equipment"] == equipment]
        for _, row in group.iterrows():
            try:
                op_grade = int(float(row["Розряд"]))
            except Exception:
                op_grade = 0
            eligible = [w for w in available if w["grade"] >= op_grade]
            if not eligible:
                assignments[-1].append(row)
                continue
            chosen = min(eligible, key=lambda w: worker_loads[w["id"]])
            assignments[chosen["id"]].append(row)
            worker_loads[chosen["id"]] += float(row[time_col])

    # === Output dataframe ===
    rows_out = []
    for w in workers:
        wid = w["id"]
        total_time = worker_loads.get(wid, 0.0)
        assigned_ops = pd.DataFrame(assignments.get(wid, []))
        if not assigned_ops.empty and "№ п/п" in assigned_ops.columns:
            assigned_ops["№ п/п"] = pd.to_numeric(assigned_ops["№ п/п"], errors="coerce")
            assigned_ops = assigned_ops.sort_values(by="№ п/п", ignore_index=True)

        for _, r in assigned_ops.iterrows():
            rows_out.append({
                "Робітник": wid,
                "Розряд": w["grade"],
                "Обладнання": w["equipment"],
                "№ п/п": r.get("№ п/п", ""),
                "№ тех.оп.": r.get("№ тех.оп.", ""),
                "Назва технологічної операції": r.get("Назва технологічної операції", ""),
                "Затрати часу, хв": round(float(r[time_col]), 2),
                "Технічні умови": r.get("Технічні умови", "")
            })

        rows_out.append({
            "Робітник": wid,
            "Розряд": w["grade"],
            "Обладнання": w["equipment"],
            "№ п/п": "-",
            "№ тех.оп.": "-",
            "Назва технологічної операції": "ВСЬОГО ДЛЯ РОБІТНИКА",
            "Затрати часу, хв": round(total_time, 2),
            "Технічні умови": ""
        })

    # Unassigned operations
    if assignments.get(-1):
        for r in assignments[-1]:
            rows_out.append({
                "Робітник": "UNASSIGNED",
                "Розряд": r.get("Розряд", ""),
                "Обладнання": r.get("Обладнання", ""),
                "№ п/п": r.get("№ п/п", ""),
                "№ тех.оп.": r.get("№ тех.оп.", ""),
                "Назва технологічної операції": r.get("Назва технологічної операції", ""),
                "Затрати часу, хв": r.get(time_col, 0.0),
                "Технічні умови": r.get("Технічні умови", "")
            })

    result_df = pd.DataFrame(rows_out)
    if "№ п/п" in result_df.columns:
        result_df["№ п/п"] = pd.to_numeric(result_df["№ п/п"], errors="coerce")
        result_df = result_df.sort_values(by=["№ п/п"], ignore_index=True)

    total_sum = round(df[time_col].sum(), 2)
    makespan = round(max(worker_loads.values()) if worker_loads else 0.0, 2)
    return result_df, {"total_sum": total_sum, "makespan": makespan}


# === Routes ===
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/process', methods=['POST'])
def process():
    if 'csvfile' not in request.files:
        flash("Файл не вибрано")
        return redirect(url_for('index'))

    f = request.files['csvfile']
    filename = secure_filename(f.filename)
    path = os.path.join(OUT_DIR, f"upload_{uuid.uuid4().hex}_{filename}")
    f.save(path)

    workers_json = request.form.get('workers_json', '[]')
    try:
        workers = json.loads(workers_json)
    except Exception:
        workers = []

    try:
        df = pd.read_csv(path, encoding='windows-1251')
    except Exception:
        df = pd.read_csv(path)

    result_df, stats = process_dataframe(df, workers)
    out_fname = f"rozpodil_{uuid.uuid4().hex}.csv"
    out_path = os.path.join(OUT_DIR, out_fname)
    result_df.to_csv(out_path, index=False, encoding='utf-8-sig')

    table_html = result_df.to_html(index=False, classes='table table-bordered', border=0)
    return render_template('result.html', table=table_html, filename=out_fname, stats=stats)


@app.route('/download/<path:fname>')
def download(fname):
    return send_from_directory(OUT_DIR, fname, as_attachment=True)


if __name__ == '__main__':
    app.run(debug=True, port=5000)