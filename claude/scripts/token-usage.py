"""Claude Code のトークンの使用量と、PR ごとに人間が呼ばれた回数を集計する（KAD-298。日付は UTC）。

使い方（<since> <until> は YYYY-MM-DD。until は含まない）:
  gh pr list --state merged --limit 1000 --json number,title,headRefName,mergedAt,additions,deletions > <prs.json>
  /usr/bin/python3 -I -B claude/scripts/token-usage.py usage <since> <until> <prs.json> [<checkout> <product-prs.json>]...
  /usr/bin/python3 -I -B claude/scripts/token-usage.py rework <since> <until> <prs.json> [<ref>]
  /usr/bin/python3 -I -B claude/scripts/token-usage.py product-rework <since> <until> <checkout> <product-prs.json> [<checkout> <product-prs.json>]...

プロダクトの一覧（<checkout> は、そのリポジトリを clone したディレクトリ）:
  gh pr list -R <owner/name> --state merged --limit 1000 --json number,title,headRefName,mergedAt,additions,deletions,changedFiles,files,mergeCommit > <product-prs.json>

usage: ~/.claude/projects の記録を読む。dotfiles とプロダクトの PR は一覧で、ほかのリポジトリは PR を作ったブランチで数える。
  products は、渡したすべてのプロダクトの合計。文書だけの PR は、docs_only_prs のほかでは数えない。
  by_size は、追加と削除の行数の合計で分けた、PR の大きさ別の値。
  main・worktree-* などの行は、同じセッションで次に使った（なければ最後に使った）作業ブランチの分にする。
  同じブランチ名の PR が複数あれば、記録の時刻の後に最初にマージした PR の分にする。
rework: 今のリポジトリの <ref>（既定は origin/main）の履歴で、変えた行の半分以上が直前 14 日以内の行である fix の PR を数える。
  文書だけの変更は除く。履歴にない PR があれば、割合を出さない（先に <ref> を更新する）。
product-rework: 渡したすべてのプロダクトの origin/HEAD の履歴で、rework と同じ条件の fix の PR を数える。
  先に <checkout> の origin を fetch する。履歴が浅い <checkout> は受け付けない。prs_not_in_history が 0 でなければ、履歴が足りず、割合を出さない。
  single_parent_prs が 0 でなければ、マージの方法を確認する。squash と rebase は区別できず、rebase の PR では最後のコミットの行だけを数える。

会話の中身・ブランチ名・リポジトリ名は出さない。スキルとツールの名前は出るので、業務のリポジトリのものは公開しない。金額は、公開のリポジトリに書かない（KAD-298 の D15）。
"""
import collections
import glob
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

# 100 万トークンあたりのドル（入力・5 分の書き込み・1 時間の書き込み・読み取り・出力）。2026-12-23 の公式の価格。
# S10 でも同じ価格で比べる。新しいモデルは追加してよいが、今の値は変えない。
PRICES = {
    "claude-fable-5-2": (8, 10, 16, 0.2, 40),
    "claude-opus-5-6": (4, 5, 8, 0.2, 20),
    "claude-opus-5-5": (4, 5, 8, 0.2, 20),
    "claude-opus-4-8": (5, 6.25, 10, 0.5, 25),
    "claude-sonnet-5-6": (2, 2.5, 4, 0.1, 10),
    "claude-sonnet-5-5": (2, 2.5, 4, 0.1, 10),
    "claude-haiku-5-5": (0.1, 0.125, 0.2, 0.01, 0.5),
}
HAIKU_LONG = ("claude-haiku-5-5", 100000, 5)  # 入力が 10 万トークンを超えるリクエストは 5 倍
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
COMMANDS = (
    ("crit", re.compile(r"(?:^|[\s/])cc-crit review\s*$")),
    ("codex", re.compile(r"/codex-handoff prepare (?:review|full|challenge)(?: --(?:over-limit|ignore-usage-limit))*\s*$")),
    ("pr_create", re.compile(r"(?:^|[\s/])(?:cc-safe-pr|gh pr) create\b")),
)
CALLS = ("permission", "question", "crit", "codex", "chat")
WORKERS = min(7, max(1, (os.cpu_count() or 2) // 2))
DOCS = re.compile(r"(?:^|/)(?:docs/|README\.md$|SKILL_INVENTORY\.md$|skills-snapshot\.json$)")
PRODUCT_DOCS = re.compile(r"\.md\Z|\Adocs/")
PRODUCT_FIX = re.compile(r"fix[(:!]", re.I)
# 追加と削除の行数の合計（KAD-298 の D36）。0 行の PR は、いちばん小さい大きさに入れる。
SIZES = (("1-100", 0, 100), ("101-200", 101, 200), ("201-400", 201, 400), ("401-800", 401, 800), ("801-", 801, float("inf")))
REWORK_DAYS = 14


def transcripts():
    root = os.path.expanduser("~/.claude/projects")
    found = [(p, False) for p in glob.glob(f"{root}/*/*.jsonl")]
    found += [(p, True) for p in glob.glob(f"{root}/*/*/subagents/**/agent-*.jsonl", recursive=True)]
    # 大きい順に配ると、子の仕事の量がそろう。
    return sorted(((os.path.getsize(p), p, sub) for p, sub in found if os.path.isfile(p) and not os.path.islink(p)), reverse=True)


def repo_of(cwd, roots):
    """dotfiles は True、プロダクトは roots の番号の文字列、ほかは False。番号を文字列にするのは、1 == True のため。"""
    if "/dotfiles" in cwd:
        return True
    return next((str(i) for i, root in enumerate(roots) if cwd == root or cwd.startswith(root + "/")), False)


def scan(path, sub, since, until, roots, emit):
    """数える項目だけを emit する。項目は [種類, 重複を除くキー, 時刻, セッション, ブランチ, repo_of の値, サブエージェントか, …]。"""
    tools, codex = {}, set()
    first, branch = True, None
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if '"assistant"' not in line and '"user"' not in line:
                continue
            try:
                d = json.loads(line)
            except (ValueError, RecursionError):
                emit(["invalid"])
                continue
            if not isinstance(d, dict) or d.get("type") not in ("assistant", "user") or not isinstance(d.get("message"), dict):
                continue
            ts, message = d.get("timestamp") or "", d["message"]
            blocks = [b for b in message.get("content") or [] if isinstance(b, dict)] if isinstance(message.get("content"), list) else []
            in_period = since <= ts[:10] < until
            base = [ts, d.get("sessionId"), d.get("gitBranch") or "", repo_of(d.get("cwd") or "", roots), sub]
            # 改名した後のブランチ名が、数えない行にだけ残ることがある。
            if in_period and base[2] != branch:
                branch = base[2]
                emit(["branch", d.get("uuid"), *base])
            if d["type"] == "assistant":
                for b in blocks:
                    if b.get("type") == "tool_use":
                        tools[b.get("id")] = b.get("name")
                usage = message.get("usage") or {}
                if message.get("id") and message.get("model") != "<synthetic>":
                    created = usage.get("cache_creation") or {}
                    tokens = [usage.get("input_tokens") or 0, created.get("ephemeral_5m_input_tokens") or 0,
                              created.get("ephemeral_1h_input_tokens") or 0, usage.get("cache_read_input_tokens") or 0,
                              usage.get("output_tokens") or 0]
                    if in_period:
                        emit(["request", message["id"], *base, message.get("model"), d.get("effort"), tokens, first and not sub,
                              d.get("attributionSkill") or "(none)"])
                    first = False
                if not in_period or sub:
                    continue
                for b in blocks:
                    if b.get("type") != "tool_use":
                        continue
                    if b.get("name") == "AskUserQuestion":
                        emit(["question", b.get("id"), *base])
                    elif b.get("name") == "Bash":
                        command = str((b.get("input") or {}).get("command") or "")
                        for kind, pattern in COMMANDS:
                            if pattern.search(command):
                                emit([kind, b.get("id"), *base])
                                if kind == "codex":
                                    codex.add(b.get("id"))
            elif in_period:
                for b in blocks:
                    if b.get("type") == "tool_result" and b.get("is_error") and b.get("tool_use_id") in codex:
                        emit(["codex_failed", b["tool_use_id"], *base])
                decision = d.get("permissionDecision")
                if isinstance(decision, dict) and str(decision.get("source")).startswith("user"):
                    tool = next((tools.get(b.get("tool_use_id")) for b in blocks if b.get("type") == "tool_result"), None)
                    # AskUserQuestion への回答は question で数える。
                    if tool != "AskUserQuestion":
                        emit(["permission", d.get("uuid"), *base, f"{decision.get('reasonCode')} {tool}"])
                origin = d.get("origin")
                typed = (isinstance(origin, dict) and origin.get("kind") == "human") or d.get("promptSource") in ("typed", "queued")
                if typed and not d.get("isMeta") and not sub:
                    emit(["chat", d.get("uuid"), *base])


def worker(since, until, *roots):
    for path, sub in json.load(sys.stdin):
        try:
            scan(path, sub, since, until, roots, lambda row: print(json.dumps(row)))
        except OSError:
            print(json.dumps(["unreadable"]))


def collect(since, until, roots):
    """子のプロセスに分けて読む。multiprocessing は、sandbox がセマフォを拒否するので使わない。"""
    # 一覧は 1 回だけ作って渡す。子ごとに作ると、計測中に増えた記録で順序が変わり、読み落としと二重の読み取りが起きる。
    files = [(path, sub) for _, path, sub in transcripts()]
    children = []
    for i in range(WORKERS):
        out = tempfile.TemporaryFile("w+", encoding="utf-8")
        args = [sys.executable, "-I", "-B", os.path.abspath(__file__), "worker", since, until, *roots]
        with tempfile.TemporaryFile("w+", encoding="utf-8") as assigned:
            json.dump(files[i::WORKERS], assigned)
            assigned.seek(0)
            children.append((subprocess.Popen(args, stdin=assigned, stdout=out), out))
    if any([child.wait() for child, _ in children]):
        sys.exit("記録を読む子のプロセスが失敗しました")
    rows, problems = {}, collections.Counter()
    lines = []
    for _, out in children:
        out.seek(0)
        lines += out
        out.close()
    # 並べ替えてから重複を除く。複製はセッションとブランチが違うことがあり、読んだ順に残すと、同じ期間でも結果が変わる。
    for line in sorted(lines):
        row = json.loads(line)
        if len(row) == 1:
            problems[row[0]] += 1
            continue
        # 再開や fork で複製された記録は 1 回だけ数える。リクエストは、出力がいちばん多い行を使う。
        key = (row[0], row[1])
        old = rows.get(key)
        if old is None:
            rows[key] = row
        elif row[0] == "request":
            best = max(old, row, key=lambda r: r[9][4])
            rows[key] = best[:10] + [old[10] or row[10]] + best[11:]
    return sorted(rows.values(), key=lambda r: r[2]), problems


def price(model, tokens):
    model = re.sub(r"-[0-9]{8}$", "", model or "")
    if model not in PRICES:
        return None
    usd = sum(n * p for n, p in zip(tokens, PRICES[model])) / 1e6
    return usd * HAIKU_LONG[2] if model == HAIKU_LONG[0] and sum(tokens[:4]) > HAIKU_LONG[1] else usd


def assign_units(rows):
    """行ごとの (repo_of の値, 作業ブランチ) を返す。作業ブランチのないセッションは None。"""
    def work(row):
        return row[4] not in ("", "main", "master", "staging", "HEAD") and not row[4].startswith("worktree-")

    sessions = collections.defaultdict(list)
    for i, row in enumerate(rows):
        sessions[row[3]].append(i)
    units = [None] * len(rows)
    for indexes in sessions.values():
        unit = next(((rows[i][5], rows[i][4]) for i in reversed(indexes) if work(rows[i])), None)
        for i in reversed(indexes):
            if work(rows[i]):
                unit = (rows[i][5], rows[i][4])
            units[i] = unit
    return units


def summary(values):
    values = sorted(values)
    if not values:
        return {"mean": None, "median": None}
    return {"mean": round(statistics.mean(values), 2), "median": round(statistics.median(values), 2)}


def merged_prs(path, since, until):
    with open(path, encoding="utf-8") as f:
        return [p for p in json.load(f) if since <= (p.get("mergedAt") or "")[:10] < until]


def files_truncated(pr):
    return len(pr["files"]) < pr["changedFiles"]


def docs_only(pr):
    """変えたファイルのすべてが文書か。一覧が途中で切れた PR と、変えたファイルがない PR は、文書だけとみなさない。"""
    return bool(pr["files"]) and not files_truncated(pr) and all(PRODUCT_DOCS.search(f["path"]) for f in pr["files"])


def usage_report(since, until, prs_path, products):
    """products は (チェックアウト, PR の一覧のパス) のリスト。"""
    rows, problems = collect(since, until, [os.path.realpath(root) for root, _ in products])
    failed = {r[1] for r in rows if r[0] == "codex_failed"}
    prs = collections.defaultdict(list)
    listings = [(True, prs_path)] + [(str(i), path) for i, (_, path) in enumerate(products)]
    for repo, path in listings:
        with open(path, encoding="utf-8") as f:
            for p in sorted(json.load(f), key=lambda p: p.get("mergedAt") or ""):
                prs[(repo, p["headRefName"])].append(p)
    units = assign_units(rows)
    for i, unit in enumerate(units):
        if unit in prs:
            same = prs[unit]
            pr = next((p for p in same if p["mergedAt"] >= rows[i][2]), same[-1])
            units[i] = (*unit, pr["number"])
    per_unit = collections.defaultdict(collections.Counter)
    usd, share, skills = collections.Counter(), collections.Counter(), collections.Counter()
    reasons, unpriced, starts = collections.Counter(), collections.Counter(), []
    for row, unit in zip(rows, units):
        kind = row[0]
        if kind in ("branch", "codex_failed") or (kind == "codex" and row[1] in failed):
            continue
        if kind != "request":
            per_unit[unit][kind] += 1
            if kind == "permission":
                reasons[row[7]] += 1
            continue
        model, effort, tokens, first, skill = row[7:12]
        if first:
            starts.append(sum(tokens[:4]))
        cost = price(model, tokens)
        if cost is None:
            unpriced[str(model)] += 1
            per_unit[unit]["unpriced"] += 1
            continue
        usd["total"] += cost
        usd["subagent"] += cost if row[6] else 0
        usd["over_200k"] += cost if sum(tokens[:4]) > 200000 else 0
        share[f"{model} {effort}"] += cost
        skills[skill] += cost
        per_unit[unit]["usd"] += cost
    total = usd["total"]

    def portion(value):
        return round(value / total, 3) if total else 0

    def group(names):
        counted = [per_unit[n] for n in names]
        calls = {k: summary([c[k] for c in counted]) for k in CALLS}
        calls["total"] = summary([sum(c[k] for k in CALLS) for c in counted])
        return {"prs": len(counted), "usd": summary([c["usd"] for c in counted]), "human_calls": calls}

    def merged_group(merged):
        size = {u: p["additions"] + p["deletions"] for u, p in merged.items() if u in per_unit}

        def values(names):
            lines = sum(size[u] for u in names)
            calls = sum(per_unit[u][k] for u in names for k in CALLS)
            per_1000 = {"lines": lines, "usd": round(sum(per_unit[u]["usd"] for u in names) / lines * 1000, 2) if lines else None,
                        "human_calls": round(calls / lines * 1000, 2) if lines else None}
            return {**group(names), "per_1000_lines": per_1000}

        by_size = {name: values([u for u, n in size.items() if low <= n <= high]) for name, low, high in SIZES}
        return {**values(list(size)), "prs_without_records": len(merged) - len(size),
                "prs_with_unpriced_requests": sum(per_unit[u]["unpriced"] > 0 for u in size), "by_size": by_size}

    in_period = {(repo, p["headRefName"], p["number"]): p for repo, path in listings for p in merged_prs(path, since, until)}
    dotfiles = {u: p for u, p in in_period.items() if u[0] is True}
    product = {u: p for u, p in in_period.items() if u[0] is not True}
    # 文書だけの PR は、記録を PR に対応付けた後に除く。先に除くと、同じブランチ名の別の PR にその記録が入る。
    counted = {u: p for u, p in product.items() if not docs_only(p)}
    return {
        "period": [since, until], "requests": sum(r[0] == "request" for r in rows), "usd_total": round(total, 2),
        "subagent_share": portion(usd["subagent"]), "over_200k_share": portion(usd["over_200k"]),
        "model_effort_share": {k: portion(v) for k, v in share.most_common()},
        "skill_share": {k: portion(v) for k, v in skills.most_common(20)},
        "session_start_tokens": {"n": len(starts), "median": statistics.median(starts) if starts else None},
        "dotfiles": merged_group(dotfiles),
        **({"products": {"repositories": len(products), **merged_group(counted), "docs_only_prs": len(product) - len(counted),
                         "prs_with_truncated_files": sum(map(files_truncated, product.values()))}} if products else {}),
        "other": group([u for u, c in per_unit.items() if u and not u[0] and c["pr_create"]]),
        "permission_reasons": dict(reasons.most_common(10)),
        "unpriced_requests": dict(unpriced), "invalid_lines": problems["invalid"], "unreadable_files": problems["unreadable"],
    }


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", check=True).stdout


def is_rework(sha, merged_at, docs=DOCS):
    """マージしたコミットが 1 つ目の親から変えた・削除した行のうち、半分以上が REWORK_DAYS 日以内の行か。docs のパスは除く。"""
    changed = recent = 0
    fields = iter(git("diff", "--name-status", "-z", "-M", "--diff-filter=MDR", f"{sha}^1", sha).split("\0"))
    for status in fields:
        if not status:
            continue
        name = next(fields)
        paths = [name, next(fields)] if status[0] == "R" else [name]
        if docs.search(paths[-1]):
            continue
        for start, count in re.findall(r"^@@ -(\d+)(?:,(\d+))? ", git("diff", "-U0", "-M", f"{sha}^1", sha, "--", *paths), re.M):
            if count == "0":
                continue
            blame = git("blame", "--line-porcelain", "-L", f"{start},+{count or 1}", f"{sha}^1", "--", name)
            for committed in re.findall(r"^committer-time (\d+)", blame, re.M):
                changed += 1
                recent += merged_at - int(committed) <= REWORK_DAYS * 86400
    return changed > 0 and recent * 2 >= changed


def rework_report(since, until, prs_path, ref):
    merges = {}
    for line in git("log", "--first-parent", "--merges", "--format=%H %ct %s", ref, "--").splitlines():
        m = re.match(r"(\w+) (\d+) Merge pull request #(\d+) ", line)
        if m:
            merges[int(m[3])] = (m[1], int(m[2]))
    prs = merged_prs(prs_path, since, until)
    # git diff が出すパスはルートからの相対なので、ルートで動かす。サブディレクトリのままだと、どのパスにもマッチしない。
    os.chdir(git("rev-parse", "--show-toplevel").rstrip("\n"))
    fixes = [p["number"] for p in prs if re.match(r"fix[(:!]", p["title"])]
    found = [merges[n] for n in fixes if n in merges]
    with ThreadPoolExecutor(WORKERS) as pool:
        rework = sum(pool.map(lambda m: is_rework(*m), found))
    missing = sum(p["number"] not in merges for p in prs)
    return {"merged_prs": len(prs), "prs_not_in_history": missing, "fix_prs": len(fixes), "rework_prs": rework,
            "rework_share": round(rework / len(prs), 3) if prs and not missing else None}


def product_rework_report(since, until, products):
    """products は (チェックアウト, PR の一覧のパス) のリスト。"""
    # 相対パスで渡せるように、ディレクトリを移動する前にすべて読む。
    loaded = [(os.path.realpath(root), merged_prs(path, since, until)) for root, path in products]
    total = collections.Counter()
    for i, (root, prs) in enumerate(loaded, 1):
        os.chdir(root)
        os.chdir(git("rev-parse", "--show-toplevel").rstrip("\n"))
        # 浅い履歴では、境界より前の行がすべて境界のコミットの日付になり、手戻りを誤って数える。
        if git("rev-parse", "--is-shallow-repository").strip() == "true":
            sys.exit(f"{i} 番目の <checkout> の履歴が浅いので、手戻りを数えられません。git fetch --unshallow で履歴をすべて取得してください")
        history = {}
        for line in git("log", "--first-parent", "--format=%H %ct %P", "origin/HEAD", "--").splitlines():
            sha, committed, *parents = line.split()
            history[sha] = (int(committed), len(parents))
        counted = [p for p in prs if not docs_only(p)]
        found = [(p["title"], p["mergeCommit"]["oid"]) for p in counted if p["mergeCommit"] and p["mergeCommit"]["oid"] in history]
        fixes = [sha for title, sha in found if PRODUCT_FIX.match(title)]
        with ThreadPoolExecutor(WORKERS) as pool:
            total["rework"] += sum(pool.map(lambda sha: is_rework(sha, history[sha][0], PRODUCT_DOCS), fixes))
        total["prs"] += len(counted)
        total["missing"] += len(counted) - len(found)
        total["fixes"] += sum(bool(PRODUCT_FIX.match(p["title"])) for p in counted)
        total["docs_only"] += len(prs) - len(counted)
        total["single_parent"] += sum(history[sha][1] == 1 for _, sha in found)
    return {"merged_prs": total["prs"], "prs_not_in_history": total["missing"], "fix_prs": total["fixes"],
            "rework_prs": total["rework"],
            "rework_share": round(total["rework"] / total["prs"], 3) if total["prs"] and not total["missing"] else None,
            "docs_only_prs": total["docs_only"], "single_parent_prs": total["single_parent"]}


def main(argv):
    if argv[:1] == ["worker"]:
        worker(*argv[1:])
        return 0
    command = argv[0] if argv else ""
    size = {"usage": len(argv) >= 4 and len(argv) % 2 == 0, "rework": len(argv) in (4, 5),
            "product-rework": len(argv) >= 5 and len(argv) % 2 == 1}.get(command, False)
    pairs = {"usage": argv[4:], "product-rework": argv[3:]}.get(command, [])
    products = list(zip(pairs[::2], pairs[1::2]))
    if (not size or not all(DATE.fullmatch(a) for a in argv[1:3]) or argv[1] >= argv[2]
            or not all(os.path.isdir(root) and os.path.isfile(path) for root, path in products)):
        print("使い方: token-usage.py usage <since> <until> <prs.json> [<checkout> <product-prs.json>]...\n"
              "        token-usage.py rework <since> <until> <prs.json> [<ref>]\n"
              "        token-usage.py product-rework <since> <until> <checkout> <product-prs.json> [<checkout> <product-prs.json>]...\n"
              "（日付は UTC の YYYY-MM-DD、until は含まない。<checkout> は存在するディレクトリ、<product-prs.json> は存在するファイル）", file=sys.stderr)
        return 2
    if command == "usage":
        report = usage_report(*argv[1:4], products)
    elif command == "product-rework":
        report = product_rework_report(*argv[1:3], products)
    else:
        report = rework_report(*argv[1:4], argv[4] if len(argv) == 5 else "origin/main")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
