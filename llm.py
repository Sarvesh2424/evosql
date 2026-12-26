import hashlib, json, sqlite3, time
from groq import Groq, RateLimitError

MODELS = {"cheap": "openai/gpt-oss-20b", "strong": "openai/gpt-oss-120b"}
cache = sqlite3.connect("cache.db")
cache.execute("CREATE TABLE IF NOT EXISTS c(k TEXT PRIMARY KEY, text TEXT, tokens INT)")
client = None
last = {}

def ask(tier, system, user):
    global client
    key = hashlib.sha256(json.dumps([MODELS[tier], system, user]).encode()).hexdigest()
    hit = cache.execute("SELECT text, tokens FROM c WHERE k=?", (key,)).fetchone()
    if hit:
        return hit
    client = client or Groq(max_retries=0)  # reads GROQ_API_KEY
    for attempt in range(6):
        time.sleep(max(0, last.get(tier, 0) - time.time()))
        try:
            r = client.chat.completions.create(
                model=MODELS[tier], temperature=0, reasoning_effort="low",
                max_completion_tokens=1000,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        except RateLimitError as e:
            wait = float(e.response.headers.get("retry-after", 20))
            if wait > 300:
                raise SystemExit("Daily limit hit. Rerun later; cached calls are free.")
            time.sleep(wait + 1)
            continue
        text, tokens = r.choices[0].message.content or "", r.usage.total_tokens
        last[tier] = time.time() + max(2.1, tokens / 7000 * 60)  # stay under RPM and TPM
        cache.execute("INSERT INTO c VALUES(?,?,?)", (key, text, tokens))
        cache.commit()
        return text, tokens
    raise SystemExit("Still rate limited. Rerun in a few minutes.")
