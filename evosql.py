import json, random, re, sys
import hashlib
from pathlib import Path
import data, llm
from data import CFG

E, P = CFG["evolve"], CFG["paths"]
CHAMPION = Path(P["champion"])
BASE = {"model": E["default_model"], "rules": [], "shots": 0}

def generate(g, q):
    system = f'{CFG["prompts"]["generate"]}\nSchema:\n{data.schema()}'
    system += "".join(f"\n- {x}" for x in g["rules"])
    system += "".join(f"\nQ: {a}\nSQL: {b}" for a, b in data.load_cases("train")[:g["shots"]] if a != q)
    text, tokens = llm.ask(g["model"], system, q)
    return re.sub(r"^```(?:sql)?|```$", "", text.strip()).strip(), tokens

def evaluate(g, cases):
    fails, tokens = [], 0
    for q, gold in cases:
        sql, t = generate(g, q)
        tokens += t
        if data.run_sql(sql) != data.run_sql(gold):
            fails.append((q, sql, gold))
    acc = 1 - len(fails) / len(cases)
    cost = tokens / len(cases) * CFG["models"][g["model"]]["cost_weight"]
    return {"acc": acc, "fitness": acc - cost * E["cost_penalty"], "fails": fails}

def mutate(g, fails, rng):
    g = json.loads(json.dumps(g))
    kind = rng.choice(E["mutations"] if fails else [m for m in E["mutations"] if m != "learn"])
    if kind == "learn":  # turn a verified failure into a general rule
        q, bad, gold = rng.choice(fails)
        rule, _ = llm.ask(E["reflect_model"], CFG["prompts"]["reflect"],
                  f"Question: {q}\nWrong: {bad}\nVerified: {gold}")
        g["rules"].append(" ".join(rule.split())[:E["max_rule_chars"]])
    elif kind == "drop" and g["rules"]:
        g["rules"].pop(rng.randrange(len(g["rules"])))
    elif kind == "shots":
        g["shots"] = rng.choice(E["shot_options"])
    else:
        g["model"] = rng.choice([m for m in CFG["models"] if m != g["model"]])
    g["rules"] = list(dict.fromkeys(g["rules"]))[-E["max_rules"]:]
    return g

def evolve():
    rng = random.Random(E["seed"])
    train, holdout = data.load_cases("train"), data.load_cases("holdout")
    champ = json.loads(CHAMPION.read_text()) if CHAMPION.exists() else BASE
    seen = evaluate(champ, train)
    pop = [champ] + [mutate(champ, seen["fails"], rng) for _ in range(E["population"] - 1)]
    for n in range(E["generations"]):
        scored = sorted(((evaluate(g, train), g) for g in pop), key=lambda x: -x[0]["fitness"])
        print(f"gen {n}: best train accuracy {scored[0][0]['acc']:.0%}  {scored[0][1]}")
        with open(P["lineage"], "a") as f:
            f.writelines(json.dumps({"gen": n, "acc": s["acc"], "genome": g}) + "\n" for s, g in scored)
        if n < E["generations"] - 1:
            (s1, a), (s2, b) = scored[:2]
            child = {**a, "rules": list(dict.fromkeys(a["rules"] + b["rules"]))[-E["max_rules"]:], "shots": b["shots"]}
            pop = [a, b, child] + [mutate(a, s1["fails"], rng) for _ in range(E["population"] - 3)]
    best = scored[0][1]
    old, new = evaluate(champ, holdout), evaluate(best, holdout)
    print(f"GATE holdout: champion {old['acc']:.0%} vs candidate {new['acc']:.0%}")
    if new["acc"] > old["acc"]:
        CHAMPION.write_text(json.dumps(best, indent=2))
        print("Promoted.")
    else:
        print("Rejected, champion kept.")

def read_traces():
    f = Path(P["traces"])
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []

if __name__ == "__main__":
    if sys.argv[1:2] == ["ask"] and len(sys.argv) > 2:
        g = json.loads(CHAMPION.read_text()) if CHAMPION.exists() else BASE
        sql, _ = generate(g, sys.argv[2])
        tid = len(read_traces()) + 1
        with open(P["traces"], "a") as f:
            f.write(json.dumps({"id": tid, "q": sys.argv[2], "sql": sql}) + "\n")
        print("trace", tid)
        print(sql, "\n", data.run_sql(sql))
    elif sys.argv[1:] == ["evolve"]:
        evolve()
    elif sys.argv[1:2] == ["fix"] and len(sys.argv) == 4:
        q = read_traces()[int(sys.argv[2]) - 1]["q"]
        if data.run_sql(sys.argv[3]) is None:
            sys.exit("That SQL does not run.")
        bucket = int(hashlib.sha256(q.encode()).hexdigest(), 16) % 100
        split = "holdout" if bucket < E["holdout_pct"] else "train"
        with open(P["cases"], "a") as f:
            f.write(json.dumps({"q": q, "sql": sys.argv[3], "split": split}) + "\n")
    else:
        print('Usage: python evosql.py evolve | python evosql.py ask "question"')
