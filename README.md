# EvoSQL
A text-to-SQL pipeline that evolves from its failures.

    pip install -r requirements.txt
    export GROQ_API_KEY=your_key      # PowerShell: $env:GROQ_API_KEY="your_key"
    python evosql.py evolve
    python evosql.py ask "Revenue by city"

Loop: evaluate -> learn rules from failures -> mutate/crossover -> holdout gate -> champion.json.
History is in lineage.jsonl. Calls are cached in cache.db.
