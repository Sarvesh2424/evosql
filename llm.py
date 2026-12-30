import hashlib, json, sqlite3, time
from data import CFG
from groq import Groq, RateLimitError

C = CFG["llm"]
cache = sqlite3.connect(CFG["paths"]["cache"])
cache.execute("CREATE TABLE IF NOT EXISTS c(k TEXT PRIMARY KEY, text TEXT, tokens INT)")
client = None
last = {}

def ask(tier, system, user):
    global client
    model = CFG["models"][tier]["name"]
    key = hashlib.sha256(json.dumps([model, C["temperature"], C["reasoning_effort"], C["max_tokens"], system, user]).encode()).hexdigest()
    hit = cache.execute("SELECT text, tokens FROM c WHERE k=?", (key,)).fetchone()
    if hit:
        return hit
    client = client or Groq(max_retries=0)  # reads GROQ_API_KEY
    for attempt in range(C["retries"]):
        time.sleep(max(0, last.get(tier, 0) - time.time()))
        try:
            r = client.chat.completions.create(
                model=model, temperature=C["temperature"], reasoning_effort=C["reasoning_effort"],
                max_completion_tokens=C["max_tokens"],
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        except RateLimitError as e:
            wait = float(e.response.headers.get("retry-after", 20))
            if wait > C["max_wait"]:
                raise SystemExit("Daily limit hit. Rerun later; cached calls are free.")
            print(f"rate limited, waiting {wait:.0f}s", flush=True)
            time.sleep(wait + 1)
            continue
        text, tokens = r.choices[0].message.content or "", r.usage.total_tokens
        last[tier] = time.time() + max(C["min_interval"], tokens / C["tokens_per_minute"] * 60)
        cache.execute("INSERT INTO c VALUES(?,?,?)", (key, text, tokens))
        cache.commit()
        return text, tokens
    raise SystemExit("Still rate limited. Rerun in a few minutes.")
