# Status

Build and evaluation are finished. Results, method and limitations are in `README.md`; raw test logs are in `results/`.

The test set has been used. Any further tuning needs new test scenarios (change the seed in `eval/scenarios.py`) before reporting new numbers.

Ideas: extract from the brief before the agent output, test a second model, run LongMemEval, compare against prompt caching.

Before every push: `./scripts/scan_secrets.sh`. The API key lives only in `.env` (git-ignored).
