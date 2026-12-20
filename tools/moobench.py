"""MooBench runner: asks models on OpenRouter to explain something to a cow, and stores the raw answers in
hobby/moobench/results.json. The page scores them itself (scoring lives in hobby/moobench/index.html only), so a
change to the scoring rule never needs a re-run.

    set OPENROUTER_API_KEY=sk-or-...           (or --key-file path\to\file holding the key)
    python tools/moobench.py openai/gpt-6.3-astra x-ai/grok-4.7      # add models (both levels, 2 runs each)
    python tools/moobench.py --runs 5 qwen/qwen3.8-max-prime          # top a model up to 5 runs per level
    python tools/moobench.py --levels L1 --dry-run some/model          # show what would be sent, send nothing
    python tools/moobench.py --budget 1 a/model b/model ...            # in order, until results.json has cost $1 in all

Runs that are already in results.json are skipped, so re-running the same command only fills the gaps.
"""
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "hobby", "moobench", "results.json")
URL = "https://openrouter.ai/api/v1/chat/completions"


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def save(d):
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, DATA)


def ask(key, model, prompt, settings):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    body.update(settings)
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Authorization": "Bearer " + key, "Content-Type": "application/json",
                                  "HTTP-Referer": "https://vahidbaghi.ir/hobby/moobench/", "X-Title": "MooBench"})
    t = time.time()
    try:
        r = json.load(urllib.request.urlopen(req, timeout=180))
        ch = r["choices"][0]
        text = ch["message"].get("content") or ""
        # an empty answer (a reasoning model that spent max_tokens thinking) is kept as an error, so a re-run retries it
        err = None if text.strip() else "empty answer (finish_reason=%s)" % ch.get("finish_reason")
        return {"text": text, "finish": ch.get("finish_reason"),
                "cost": (r.get("usage") or {}).get("cost"), "seconds": round(time.time() - t, 1), "error": err}
    except Exception as e:  # noqa: BLE001 - one failed call must not lose the others
        msg = str(e)
        if hasattr(e, "read"):
            try:
                msg += " " + e.read().decode("utf-8", "replace")[:300]
            except Exception:  # noqa: BLE001
                pass
        return {"text": "", "finish": None, "cost": None, "seconds": round(time.time() - t, 1), "error": msg[:400]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="+")
    ap.add_argument("--runs", type=int, default=2, help="runs per model and level (default 2)")
    ap.add_argument("--levels", default="L1,L2")
    ap.add_argument("--key-file")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--budget", type=float, help="stop when the total cost in results.json reaches this many dollars; "
                                                 "a model whose worst case does not fit is skipped")
    a = ap.parse_args()
    # a pipe on Windows is cp1252: one non-Latin error text must not crash the print and lose paid answers
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    a.models = list(dict.fromkeys(a.models))  # a model named twice is not paid for twice

    d = load()
    levels = [x.strip() for x in a.levels.split(",") if x.strip()]
    for lv in levels:
        if lv not in d["prompts"]:
            sys.exit("unknown level %s (results.json has %s)" % (lv, ", ".join(d["prompts"])))
    have = {(r["model"], r["level"], r["run"]) for r in d["runs"] if not r.get("error")}
    jobs = [(m, lv, n) for m in a.models for lv in levels for n in range(1, a.runs + 1) if (m, lv, n) not in have]
    if not jobs:
        print("nothing to do: every requested run is already in results.json")
        return
    if a.dry_run:
        for m, lv, n in jobs:
            print(m, lv, n, repr(d["prompts"][lv]))
        return

    key = os.environ.get("OPENROUTER_API_KEY", "")
    if a.key_file:
        with open(a.key_file, encoding="utf-8-sig") as f:
            key = f.read().strip()
    if not key:
        sys.exit("no key: set OPENROUTER_API_KEY or pass --key-file")

    today = datetime.date.today().isoformat()
    out_price = {}
    if a.budget is not None:
        # worst case of one call = max_tokens at the model's output price (reasoning tokens count inside max_tokens)
        with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=60) as f:
            for x in json.load(f)["data"]:
                out_price[x["id"]] = float((x.get("pricing") or {}).get("completion") or 0)

    def spent():
        return sum(r.get("cost") or 0 for r in d["runs"])

    # one model at a time, in the order given, so a budget stops at a clean model boundary
    for model in a.models:
        mj = [j for j in jobs if j[0] == model]
        if not mj:
            continue
        if a.budget is not None:
            worst = len(mj) * (d["settings"].get("max_tokens") or 4000) * out_price.get(model.lstrip("~"), 0.0001)
            if spent() >= a.budget:
                print("budget reached ($%.4f of $%.2f): stopping before %s" % (spent(), a.budget, model))
                break
            if spent() + worst > a.budget:
                print("SKIP %s: worst case $%.3f does not fit in the $%.4f left" % (model, worst, a.budget - spent()))
                continue
        with cf.ThreadPoolExecutor(12) as ex:
            futs = {ex.submit(ask, key, m, d["prompts"][lv], d["settings"]): (m, lv, n) for m, lv, n in mj}
            for fu in cf.as_completed(futs):
                m, lv, n = futs[fu]
                res = fu.result()
                # a failed run is replaced by the next attempt, a good one is kept
                d["runs"] = [r for r in d["runs"] if (r["model"], r["level"], r["run"]) != (m, lv, n)]
                d["runs"].append(dict({"model": m, "level": lv, "run": n, "date": today}, **res))
                d["runs"].sort(key=lambda r: (r["model"], r["level"], r["run"]))
                d["updated"] = today
                save(d)  # after every answer, so an interrupted run keeps everything it paid for
                print("%-40s %s #%d  %s" % (m, lv, n, "ERROR " + res["error"][:80] if res["error"] else
                                            "%ss $%s" % (res["seconds"], res["cost"])), flush=True)
    print("saved %s (%d runs, $%.4f spent in total)" % (os.path.relpath(DATA, ROOT), len(d["runs"]), spent()))


if __name__ == "__main__":
    main()
