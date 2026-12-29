import json, random, re, sys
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
        rule, _ = llm.ask("strong", "Compare the wrong SQL with the verified SQL. State ONE short, general "
                          "business rule that prevents this mistake. Reply with the rule only.",
                          f"Question: {q}\nWrong: {bad}\nVerified: {gold}")
        g["rules"].append(" ".join(rule.split())[:200])
    elif kind == "drop" and g["rules"]:
        g["rules"].pop(rng.randrange(len(g["rules"])))
    elif kind == "shots":
        g["shots"] = rng.choice(E["shot_options"])
    else:
        g["model"] = "strong" if g["model"] == "cheap" else "cheap"
    g["rules"] = list(dict.fromkeys(g["rules"]))[-6:]
    return g

def evolve(generations=3, size=4):
    rng = random.Random(1)
    champ = json.loads(CHAMPION.read_text()) if CHAMPION.exists() else BASE
    pop = [champ]
    seen = evaluate(champ, data.TRAIN)
    pop += [mutate(champ, seen["fails"], rng) for _ in range(size - 1)]
    for n in range(generations):
        scored = sorted(((evaluate(g, data.TRAIN), g) for g in pop), key=lambda x: -x[0]["fitness"])
        print(f"gen {n}: best train accuracy {scored[0][0]['acc']:.0%}  {scored[0][1]}")
        with open("lineage.jsonl", "a") as f:
            f.writelines(json.dumps({"gen": n, "acc": s["acc"], "genome": g}) + "\n" for s, g in scored)
        if n < generations - 1:
            (s1, a), (s2, b) = scored[:2]
            child = {**a, "rules": list(dict.fromkeys(a["rules"] + b["rules"]))[-6:], "shots": b["shots"]}
            pop = [a, b, child, mutate(a, s1["fails"], rng)]
    best = scored[0][1]
    old, new = evaluate(champ, data.HOLDOUT), evaluate(best, data.HOLDOUT)
    print(f"GATE holdout: champion {old['acc']:.0%} vs candidate {new['acc']:.0%}")
    if new["acc"] > old["acc"]:
        CHAMPION.write_text(json.dumps(best, indent=2))
        print("Promoted.")
    else:
        print("Rejected, champion kept.")

if __name__ == "__main__":
    data.build()
    if sys.argv[1:2] == ["ask"] and len(sys.argv) > 2:
        g = json.loads(CHAMPION.read_text()) if CHAMPION.exists() else BASE
        sql, _ = generate(g, sys.argv[2])
        print(sql, "\n", data.run_sql(sql))
    elif sys.argv[1:] == ["evolve"]:
        evolve()
    else:
        print('Usage: python evosql.py evolve | python evosql.py ask "question"')
