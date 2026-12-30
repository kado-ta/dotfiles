"""token-usage.py の単体テスト。

偽のトランスクリプトを HOME（一時ディレクトリ）に、偽の履歴を一時的な git リポジトリに作る。

実行: python3 -B claude/scripts/test-token-usage.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "token-usage.py"
SECRET = "do-not-print-this-message-body"
DAY = "2026-12-05T00:00:%02d.000Z"


class TokenUsageTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="token-usage-test."))
        self.projects = self.home / ".claude" / "projects"
        (self.projects / "p").mkdir(parents=True)
        self.prs = self.home / "prs.json"
        self.n = 0
        self.write_prs([(1, "feat: a", "feat/a")])

    def tearDown(self):
        shutil.rmtree(self.home)

    def write_prs(self, prs, merged="2026-12-06T00:00:00Z"):
        self.prs.write_text(json.dumps([{"number": n, "title": t, "headRefName": b, "mergedAt": merged,
                                         "additions": 300, "deletions": 200} for n, t, b in prs]))

    def row(self, kind, message=None, branch="feat/a", cwd="/x/dotfiles", ts=None, **extra):
        self.n += 1
        return {"type": kind, "uuid": f"u{self.n}", "timestamp": ts or DAY % self.n, "sessionId": "s1", "gitBranch": branch,
                "cwd": cwd, "message": message or {}, **extra}

    def req(self, mid="m1", model="claude-opus-5-5", read=0, out=0, w5=0, w1=0, inp=0, content=(), **extra):
        usage = {"input_tokens": inp, "cache_read_input_tokens": read, "output_tokens": out,
                 "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}
        return self.row("assistant", {"id": mid, "model": model, "usage": usage, "content": list(content)}, **extra)

    def bash(self, tid, command, **extra):
        return self.req(f"m-{tid}", content=[{"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": command}}], **extra)

    def write(self, rows, name="s1.jsonl"):
        path = self.projects / "p" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def run_script(self, *args, cwd=None):
        env = dict(os.environ, HOME=str(self.home), GIT_CONFIG_SYSTEM=os.devnull)
        return subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *args], env=env, cwd=cwd,
                              capture_output=True, text=True, check=False)

    def checkout(self, name):
        path = self.home / name
        path.mkdir(exist_ok=True)
        return str(path.resolve())

    def product_pr(self, number, branch="feat/a", files=("src/a.ts",), **extra):
        return {"number": number, "title": "feat: x", "headRefName": branch, "mergedAt": "2026-12-06T00:00:00Z", "additions": 300,
                "deletions": 200, "changedFiles": len(files), "files": [{"path": p} for p in files], **extra}

    def product(self, name, *prs):
        """プロダクトのチェックアウトと PR の一覧を作り、引数の組を返す。"""
        listing = self.home / f"{name}.json"
        listing.write_text(json.dumps(prs))
        return [self.checkout(name), str(listing)]

    def usage(self, *products, since="2026-12-01", until="2026-12-10"):
        r = self.run_script("usage", since, until, str(self.prs), *products)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(SECRET, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_prices_each_token_kind(self):
        m = 1000000
        self.write([self.req(inp=m, w5=m, w1=m, read=m, out=m)])
        self.assertAlmostEqual(self.usage()["usd_total"], 4 + 5 + 8 + 0.2 + 20)

    def test_haiku_costs_more_over_100k_prompt_tokens(self):
        self.write([self.req("a", "claude-haiku-5-5", inp=100000), self.req("b", "claude-haiku-5-5", inp=100001)])
        self.assertAlmostEqual(self.usage()["usd_total"], round(0.01 + 0.0500005, 2))

    def test_skill_share(self):
        self.write([self.req("a", out=30000, attributionSkill="review"), self.req("b", out=10000)])
        self.assertEqual(self.usage()["skill_share"], {"review": 0.75, "(none)": 0.25})

    def test_unknown_model_is_reported_not_priced(self):
        self.write([self.req(model="claude-new-9", out=1000000)])
        d = self.usage()
        self.assertEqual((d["usd_total"], d["unpriced_requests"]), (0, {"claude-new-9": 1}))

    def test_one_request_is_counted_once_with_its_largest_output(self):
        a = self.req(out=1)
        b = self.req(out=1000000)
        self.write([a, b])
        self.write([a, b], "copy.jsonl")
        d = self.usage()
        self.assertEqual((d["requests"], d["usd_total"]), (1, 20))

    def test_until_is_exclusive_and_since_is_inclusive(self):
        self.write([self.req("a", ts="2026-12-01T00:00:00.000Z"), self.req("b", ts="2026-12-10T00:00:00.000Z"),
                    self.req("c", ts="2026-11-30T23:59:59.000Z")])
        self.assertEqual(self.usage()["requests"], 1)

    def test_subagent_share_and_large_context_share(self):
        self.write([self.req("a", read=300000, out=47000)])  # 0.06 + 0.94 = 1 ドル
        self.write([self.req("b", out=50000)], "s1/subagents/agent-1.jsonl")
        d = self.usage()
        self.assertEqual((d["subagent_share"], d["over_200k_share"]), (0.5, 0.5))

    def test_counts_each_kind_of_human_call(self):
        ask = {"type": "tool_use", "id": "q", "name": "AskUserQuestion", "input": {"questions": []}}
        result = lambda tid: {"content": [{"type": "tool_result", "tool_use_id": tid, "content": SECRET}]}
        human = {"decision": "accept", "source": "user_temporary", "reasonCode": "rule:projectSettings"}
        self.write([
            self.row("user", {"content": SECRET}, origin={"kind": "human"}, promptSource="typed"),
            self.row("user", {"content": SECRET}, origin={"kind": "human"}, isMeta=True),
            self.row("user", {"content": SECRET}, origin={"kind": "task-notification"}, promptSource="system"),
            self.req("m2", content=[ask]),
            self.row("user", result("q"), permissionDecision={"decision": "accept", "source": "user_temporary", "reasonCode": "unknown"}),
            self.req("m3", content=[{"type": "tool_use", "id": "e", "name": "Edit", "input": {}}]),
            self.row("user", result("e"), permissionDecision=human),
            self.row("user", result("x"), permissionDecision={"decision": "accept", "source": "config"}),
            self.bash("c1", "/usr/local/libexec/claude-crit/cc-crit review"),
            self.bash("c2", "grep -n 'cc-crit review' README.md"),
            self.bash("c3", "~/.claude/skills/codex-handoff/scripts/codex-handoff prepare review"),
        ])
        d = self.usage()["dotfiles"]
        self.assertEqual(d["prs"], 1)
        self.assertEqual({k: v["mean"] for k, v in d["human_calls"].items()},
                         {"permission": 1, "question": 1, "crit": 1, "codex": 1, "chat": 1, "total": 5})
        self.assertEqual(self.usage()["permission_reasons"], {"rule:projectSettings Edit": 1})

    def test_refused_codex_handoff_is_not_counted(self):
        result = lambda tid, error: self.row("user", {"content": [{"type": "tool_result", "tool_use_id": tid, "is_error": error}]})
        prepare = "~/.claude/skills/codex-handoff/scripts/codex-handoff prepare review"
        self.write([self.bash("a", prepare), result("a", True), self.bash("b", prepare), result("b", False),
                    self.bash("c", prepare + " --over-limit"), result("c", False)])
        self.assertEqual(self.usage()["dotfiles"]["human_calls"]["codex"]["mean"], 2)
        for args in (" --ignore-usage-limit", " --over-limit --ignore-usage-limit", " --ignore-usage-limit --over-limit"):
            with self.subTest(args=args):
                self.write([self.bash("a", prepare + args), result("a", False)])
                self.assertEqual(self.usage()["dotfiles"]["human_calls"]["codex"]["mean"], 1)
        self.write([self.bash("a", prepare), result("a", True)])
        self.assertEqual(self.usage()["dotfiles"]["human_calls"]["codex"]["mean"], 0)

    def test_default_branch_rows_go_to_the_next_work_branch_of_the_session(self):
        self.write([self.req("a", branch="worktree-x", out=50000), self.req("b", branch="feat/a", out=50000)])
        self.assertEqual(self.usage()["dotfiles"]["usd"]["mean"], 2)

    def test_branch_renamed_before_a_row_that_is_not_counted(self):
        self.write([self.req("a", branch="worktree-x", out=50000), self.row("user", {"content": []}, branch="feat/a")])
        self.assertEqual(self.usage()["dotfiles"]["usd"]["mean"], 1)

    def test_prs_that_reuse_a_branch_name_are_separated_by_merge_time(self):
        self.write_prs([(1, "feat: a", "feat/a"), (2, "feat: b", "feat/a")])
        prs = json.loads(self.prs.read_text())
        prs[0]["mergedAt"] = "2026-12-04T00:00:00Z"
        self.prs.write_text(json.dumps(prs))
        self.write([self.req("a", out=50000, ts="2026-12-03T00:00:00.000Z"), self.req("b", out=150000)])
        d = self.usage()["dotfiles"]
        self.assertEqual((d["prs"], d["usd"]), (2, {"mean": 2, "median": 2}))

    def test_values_per_1000_lines_use_only_prs_with_records(self):
        self.write_prs([(1, "feat: a", "feat/a"), (2, "feat: b", "feat/b")])
        self.write([self.req(out=50000), self.bash("c", "cc-crit review")])
        self.assertEqual(self.usage()["dotfiles"]["per_1000_lines"], {"lines": 500, "usd": 2, "human_calls": 2})

    def test_pr_with_only_unpriced_requests_has_records(self):
        self.write([self.req(model="claude-new-9", out=1)])
        d = self.usage()["dotfiles"]
        self.assertEqual((d["prs"], d["prs_without_records"], d["prs_with_unpriced_requests"]), (1, 0, 1))

    def test_merged_pr_without_records_is_reported(self):
        self.write_prs([(1, "feat: a", "feat/a"), (2, "feat: b", "feat/b")])
        self.write([self.req(out=50000)])
        d = self.usage()["dotfiles"]
        self.assertEqual((d["prs"], d["prs_without_records"]), (1, 1))

    def test_other_repositories_are_counted_without_names(self):
        self.write([self.bash("p", "gh pr create --head secret-branch", branch="secret-branch", cwd="/x/secret-repo")])
        r = self.run_script("usage", "2026-12-01", "2026-12-10", str(self.prs))
        self.assertEqual(json.loads(r.stdout)["other"]["prs"], 1)
        self.assertNotIn("secret-", r.stdout + r.stderr)

    def test_product_prs_are_pooled_across_repositories(self):
        app = self.product("app", self.product_pr(1))
        web = self.product("app-web", self.product_pr(1))
        self.write([self.req("a", out=50000, cwd=app[0]), self.req("b", out=150000, cwd=web[0])])
        d = self.usage(*app, *web)["products"]
        self.assertEqual((d["repositories"], d["prs"], d["usd"]), (2, 2, {"mean": 2, "median": 2}))
        self.assertEqual(d["per_1000_lines"], {"lines": 1000, "usd": 4, "human_calls": 0})

    def test_same_branch_name_in_dotfiles_and_product_is_separate(self):
        app = self.product("app", self.product_pr(1))
        self.write([self.req("a", out=50000), self.req("b", out=150000, cwd=app[0])])
        d = self.usage(*app)
        self.assertEqual((d["dotfiles"]["usd"]["mean"], d["products"]["usd"]["mean"]), (1, 3))

    def test_worktree_is_counted_but_sibling_prefix_is_not(self):
        app = self.product("app", self.product_pr(1))
        self.write([self.req("a", out=50000, cwd=app[0] + "/.claude/worktrees/x"),
                    self.req("b", out=150000, cwd=self.checkout("app-web"))])
        self.assertEqual(self.usage(*app)["products"]["usd"]["mean"], 1)

    def test_symlinked_checkout_is_resolved(self):
        app = self.product("app", self.product_pr(1))
        (self.home / "link").symlink_to(app[0])
        self.write([self.req("a", out=50000, cwd=app[0])])
        self.assertEqual(self.usage(str(self.home / "link"), app[1])["products"]["prs"], 1)

    def test_docs_only_product_prs_are_excluded(self):
        app = self.product("app", self.product_pr(1, "feat/a", ["README.md", "docs/a.png"]),
                           self.product_pr(2, "feat/b", ["docs/a.md", "src/a.ts"]), self.product_pr(3, "feat/c", ["app/docs/page.tsx"]))
        self.write([self.req(b, branch=b, out=50000, cwd=app[0]) for b in ("feat/a", "feat/b", "feat/c")])
        d = self.usage(*app)["products"]
        self.assertEqual((d["prs"], d["docs_only_prs"]), (2, 1))

    def test_docs_only_records_do_not_move_to_another_pr(self):
        app = self.product("app", self.product_pr(1, files=["a.md"], mergedAt="2026-12-04T00:00:00Z"), self.product_pr(2))
        self.write([self.req("a", out=50000, cwd=app[0], ts="2026-12-03T00:00:00.000Z"), self.req("b", out=150000, cwd=app[0])])
        self.assertEqual(self.usage(*app)["products"]["usd"]["mean"], 3)

    def test_truncated_file_list_is_not_docs_only(self):
        app = self.product("app", self.product_pr(1, files=["a.md"], changedFiles=101))
        self.write([self.req("a", out=50000, cwd=app[0])])
        d = self.usage(*app)["products"]
        self.assertEqual((d["prs"], d["docs_only_prs"], d["prs_with_truncated_files"]), (1, 0, 1))

    def test_values_by_size_use_the_five_ranges(self):
        sizes = (0, 100, 101, 200, 201, 400, 401, 800, 801)
        prs = [self.product_pr(i, f"feat/{i}", additions=size - size // 3, deletions=size // 3) for i, size in enumerate(sizes)]
        app = self.product("app", *prs)
        self.prs.write_text(json.dumps(prs))
        self.write([self.req(f"{cwd}{i}", branch=f"feat/{i}", out=50000, cwd=cwd) for cwd in ("/x/dotfiles", app[0]) for i in range(9)])
        d = self.usage(*app)
        for repo in ("dotfiles", "products"):
            by_size = d[repo]["by_size"]
            self.assertEqual({k: v["prs"] for k, v in by_size.items()},
                             {"1-100": 2, "101-200": 2, "201-400": 2, "401-800": 2, "801-": 1}, repo)
            self.assertEqual(by_size["801-"]["usd"]["mean"], 1, repo)

    def test_products_key_is_absent_without_products(self):
        self.write([self.req()])
        self.assertNotIn("products", self.usage())

    def test_session_start_context(self):
        self.write([self.req("a", read=100000, w1=7000), self.req("b", read=300000)])
        self.assertEqual(self.usage()["session_start_tokens"], {"n": 1, "median": 107000})

    def test_broken_lines_are_counted(self):
        self.write([self.req()])
        with open(self.projects / "p" / "s1.jsonl", "a", encoding="utf-8") as f:
            f.write('{"type":"assistant", broken\n')
        self.assertEqual(self.usage()["invalid_lines"], 1)

    def test_result_does_not_depend_on_the_order_of_copied_records(self):
        # fork で複製された記録は、セッションとブランチだけが違う。どちらを数えるかを、ファイルの大きさで変えない。
        a = self.req("m", out=50000)
        b = dict(a, gitBranch="feat/b", sessionId="s2")
        pad = {"type": "progress", "text": "x" * 5000}
        prs = []
        for first, second in (([a, pad], [b]), ([a], [b, pad])):
            self.write(first, "a.jsonl")
            self.write(second, "b.jsonl")
            prs.append(self.usage()["dotfiles"]["prs"])
        self.assertEqual(prs[0], prs[1])

    def test_worker_reads_only_the_files_the_parent_assigned(self):
        # 子が一覧を作り直すと、計測中に増えた記録で順序が変わり、読み落としと二重の読み取りが起きる。
        self.write([self.req("a")], "a.jsonl")
        self.write([self.req("b")], "b.jsonl")
        assigned = json.dumps([[str(self.projects / "p" / "b.jsonl"), False]])
        r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), "worker", "2026-12-01", "2026-12-10"], input=assigned,
                           env=dict(os.environ, HOME=str(self.home)), capture_output=True, text=True, check=False)
        rows = [json.loads(line) for line in r.stdout.splitlines()]
        self.assertEqual([row[1] for row in rows if row[0] == "request"], ["b"], r.stderr)

    def test_bad_arguments(self):
        self.write([self.req()])
        app, period = self.product("app", self.product_pr(1)), ("2026-12-01", "2026-12-10")
        for args in ((), ("usage", "2026-12-1", "2026-12-10", "x"), ("usage", "2026-12-10", "2026-12-01", "x"), ("other",),
                     ("usage", *period, str(self.prs), app[0]), ("usage", *period, str(self.prs), app[0] + "-missing", app[1]),
                     ("product-rework", *period), ("product-rework", *period, app[0]),
                     ("product-rework", *period, app[0] + "-missing", app[1])):
            r = self.run_script(*args)
            self.assertEqual((r.returncode, r.stdout), (2, ""), args)

    def test_missing_product_list_is_refused_without_its_name(self):
        app, period = self.checkout("app"), ("2026-12-01", "2026-12-10")
        for args in (("usage", *period, str(self.prs)), ("product-rework", *period)):
            r = self.run_script(*args, str(app), str(self.home / "secret-name.json"))
            self.assertEqual((r.returncode, r.stdout, "secret-name" in r.stderr), (2, "", False), args)

    def git(self, repo, *args, day=1):
        date = f"2026-12-{day:02d}T00:00:00Z"
        env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "GIT_CONFIG_SYSTEM": os.devnull, "GIT_AUTHOR_DATE": date,
               "GIT_COMMITTER_DATE": date}
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=repo, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, repo, day, **files):
        """files は、名前の / と . を __ と _ で書いたもの。コミットの ID を返す。"""
        for name, text in files.items():
            path = Path(repo) / name.replace("__", "/").replace("_", ".")
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
        self.git(repo, "add", ".", day=day)
        self.git(repo, "commit", "-m", "x", day=day)
        return self.git(repo, "rev-parse", "HEAD")

    def merge(self, repo, day, **files):
        self.git(repo, "switch", "-c", "work", day=day)
        self.commit(repo, day, **files)
        self.git(repo, "switch", "main", day=day)
        self.git(repo, "merge", "--no-ff", "-m", "merge", "work", day=day)
        self.git(repo, "branch", "-D", "work", day=day)
        return self.git(repo, "rev-parse", "HEAD")

    def merged_pr(self, number, title, oid, files=("a.sh",)):
        return self.product_pr(number, files=files, title=title, mergedAt="2026-12-20T00:00:00Z", mergeCommit=oid and {"oid": oid})

    def product_rework(self, *products):
        r = self.run_script("product-rework", "2026-12-20", "2026-12-21", *products, cwd=self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_product_rework_counts_merge_and_squash(self):
        app, web = self.checkout("app"), self.checkout("app-web")
        for repo in (app, web):
            self.git(repo, "init", "-b", "main")
        self.commit(app, 1, notes_md="old\n" * 5)
        self.commit(app, 10, a_sh="new\n", b_sh="new\n")
        self.commit(web, 10, c_sh="new\n", docs__a_md="new\n")
        # notes.md の 19 日前の行は、文書なので数えない。数えると、手戻りの行が半分に届かない。
        a = self.merge(app, 20, a_sh="fixed\n", notes_md="fixed\n" * 5)
        b = self.commit(app, 20, b_sh="fixed\n")
        c = self.merge(web, 20, c_sh="more\n")
        d = self.merge(web, 20, docs__a_md="fixed\n")
        for repo in (app, web):
            self.git(repo, "update-ref", "refs/remotes/origin/HEAD", "HEAD")
        self.product("app", self.merged_pr(1, "fix: a", a), self.merged_pr(2, "Fix(api)!: b", b))
        self.product("app-web", self.merged_pr(1, "feat: c", c), self.merged_pr(2, "fix: d", d, files=["docs/a.md"]))
        self.assertEqual(self.product_rework("app", "app.json", "app-web", "app-web.json"),
                         {"merged_prs": 3, "prs_not_in_history": 0, "fix_prs": 2, "rework_prs": 2, "rework_share": 0.667,
                          "docs_only_prs": 1, "single_parent_prs": 1})

    def test_product_rework_needs_every_merge_commit(self):
        app = self.checkout("app")
        self.git(app, "init", "-b", "main")
        self.commit(app, 10, a_sh="new\n")
        self.git(app, "update-ref", "refs/remotes/origin/HEAD", "HEAD")
        d = self.product_rework(*self.product("app", self.merged_pr(1, "fix: a", "0" * 40), self.merged_pr(2, "fix: b", None)))
        self.assertEqual((d["prs_not_in_history"], d["rework_share"]), (2, None))

    def test_product_rework_refuses_a_shallow_checkout(self):
        app = self.checkout("app")
        self.git(app, "init", "-b", "main")
        self.commit(app, 10, a_sh="new\n")
        a = self.merge(app, 20, a_sh="fixed\n")
        self.git(self.home, "clone", "--depth", "1", f"file://{app}", "shallow")
        listing = self.product("app", self.merged_pr(1, "fix: a", a))[1]
        r = self.run_script("product-rework", "2026-12-20", "2026-12-21", str(self.home / "shallow"), listing)
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn("1 番目の <checkout> の履歴が浅い", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_rework_counts_fixes_of_recent_lines(self):
        repo = self.home / "repo"
        repo.mkdir()
        self.git(repo, "init", "-b", "main")
        long = "".join(f"line {i}\n" for i in range(19))

        def pr(number, day, name, text, remove=None):
            self.git(repo, "switch", "-c", f"b{number}", day=day)
            (repo / name).parent.mkdir(exist_ok=True)
            (repo / name).write_text(text)
            if remove:
                (repo / remove).unlink()
            self.git(repo, "add", ".", day=day)
            self.git(repo, "commit", "-m", "x", day=day)
            self.git(repo, "switch", "main", day=day)
            self.git(repo, "merge", "--no-ff", "-m", f"Merge pull request #{number} from t/b{number}", f"b{number}", day=day)

        self.git(repo, "commit", "--allow-empty", "-m", "init")
        pr(1, 1, "a.sh", "old\n")
        pr(2, 10, "b.sh", "new\n")
        pr(3, 10, "docs/c.md", "new\n")
        pr(9, 10, "long.sh", long + "new\n")
        pr(4, 20, "b.sh", "fixed\n")       # 10 日前の行を直す
        pr(5, 20, "a.sh", "fixed\n")       # 19 日前の行を直す
        pr(6, 20, "docs/c.md", "fixed\n")  # 文書だけ
        pr(8, 20, "renamed.sh", long + "fixed\n", remove="long.sh")  # 改名と同時に、10 日前の行を直す
        self.write_prs([(4, "fix: b", "b4"), (5, "fix: a", "b5"), (6, "fix(docs): c", "b6"), (8, "fix: d", "b8")],
                       merged="2026-12-20T00:00:00Z")
        for cwd in (repo, repo / "docs"):
            r = self.run_script("rework", "2026-12-20", "2026-12-21", str(self.prs), "main", cwd=cwd)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout), {"merged_prs": 4, "prs_not_in_history": 0, "fix_prs": 4,
                                                    "rework_prs": 2, "rework_share": 0.5}, cwd)
        # 履歴が古くて足りない PR があれば、割合を出さない。
        self.write_prs([(4, "fix: b", "b4"), (7, "feat: e", "b7")], merged="2026-12-20T00:00:00Z")
        r = self.run_script("rework", "2026-12-20", "2026-12-21", str(self.prs), "main", cwd=repo)
        d = json.loads(r.stdout)
        self.assertEqual((d["prs_not_in_history"], d["rework_share"]), (1, None))


if __name__ == "__main__":
    unittest.main()
