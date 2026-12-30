import json, sqlite3, tomllib
from pathlib import Path

CFG = tomllib.loads(Path("config.toml").read_text())
DB = Path(CFG["paths"]["db"])

def load_cases(split):
    lines = Path(CFG["paths"]["cases"]).read_text().splitlines()
    return [(c["q"], c["sql"]) for c in map(json.loads, lines) if c["split"] == split]

def schema():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    return "\n".join(r[0] for r in c.execute("SELECT sql FROM sqlite_master WHERE type='table'"))

def run_sql(sql):
    """Read-only execution. Returns normalised rows, or None on any error."""
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    steps = [0]
    def stop():
        steps[0] += 1
        return steps[0] > CFG["sql"]["max_steps"]
    c.set_progress_handler(stop, 1000)
    try:
        if not sql.lstrip().lower().startswith(("select", "with")):
            return None
        rows = c.execute(sql).fetchmany(CFG["sql"]["max_rows"])
        return sorted((tuple(round(v, 2) if isinstance(v, float) else v for v in row) for row in rows), key=repr)
    except sqlite3.Error:
        return None
    finally:
        c.close()
