import importlib.machinery
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("judge_gh_api", str(HOOKS / "judge-gh-api.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
judge_gh_api = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = judge_gh_api
loader.exec_module(judge_gh_api)
judge = judge_gh_api.judge


def run_main(stdin_text):
    out = io.StringIO()
    # main() は時間制限の SIGALRM を設定する。同じプロセスで動くテストが後で止められないよう、ここでは差し替える。
    with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)), mock.patch.object(sys, "stdout", out), \
            mock.patch.object(judge_gh_api.signal, "alarm"):
        code = judge_gh_api.main()
    return code, out.getvalue()


class RestJudgeTest(unittest.TestCase):
    def test_auto(self):
        # 記録で多かった GET の形。承認が出ると使い勝手が後退する。
        for cmd in (
            "gh api user",
            "gh api 'repos/o/r/actions/runs?branch=main' --jq '.workflow_runs[0].status'",
            "gh api 'repos/{owner}/{repo}/git/ref/heads/main' --jq .object.sha",
            "gh api repos/o/r/contents/a.rb -H 'Accept: application/vnd.github.raw'",
            "gh api -X get search/issues -f q=repo:o/r",
            "gh api --method=GET search/issues -F per_page=5",
            "gh api repos/o/r/pulls --paginate --slurp",
            "cd sub && gh api user 2>&1 | head -5",
            "/opt/homebrew/bin/gh api user",
            # 引用符の中の波括弧・[・; は展開も区切りもされない。
            "gh api user --jq '{a: .login, b: .id}'",
            "gh api repos/o/r/pulls --jq '[.[] | .number]'",
            "gh api user --jq '.login; .id'",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd), ("auto", ""))

    def test_ask_shell_expansion(self):
        # 引用符の外の展開と区切りは、bash が別の引数にする。gh に書き込みのオプションが渡りうる。
        for cmd in (
            "gh api {user,-XDELETE}",
            "gh api user --jq {.a,-XDELETE}",
            "gh api user --jq ';' -X DELETE",
            "gh api *",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_ask(self):
        # 自動の条件を 1 つずつ破った形と、分け方の限界に当たる形。どれも承認に回す。
        for cmd in (
            "gh api repos/o/r/pulls/1 -X PATCH -f title=x",
            "gh api repos/o/r/issues -f title=x",
            "gh api markdown -F text=@a.md",
            "gh api --input body.json repos/o/r/issues",
            "gh api --hostname h.example user",
            "gh api https://example.com/x",
            'gh api "repos/$R/pulls"',
            "gh api --verbose user",
            "gh api --allow-escape-sequences user",
            "gh api -XPOST repos/o/r/issues",
            'gh api -X GET search/issues -f q="$Q"',
            "gh -R o/r api user",
            "GH_HOST=h.example gh api user",
            "export GH_HOST=h.example; gh api user",
            'echo "$(gh api user)"',
            "bash -c 'gh api user'",
            "gh api user <<EOF\nx\nEOF",
            "gh api 'user",
            "gh api repos/o/r -H 'X-HTTP-Method-Override: DELETE'",
            "gh api user extra",
            "gh api graphql -f query='{ viewer { login } }'",
            "gh api user\ngh api -X DELETE repos/o/r/git/refs/heads/x",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_main_exit_codes(self):
        # フックとの受け渡し: 0 は自動（自動の印を 1 行）、3 は承認（説明を 1 行）、2 は読めない入力。
        self.assertEqual(judge_gh_api.AUTO_MARK, "judge-gh-api: auto")
        code, out = run_main(json.dumps({"tool_input": {"command": "gh api user"}}))
        self.assertEqual((code, out), (0, "judge-gh-api: auto\n"))
        code, out = run_main(json.dumps({"tool_input": {"command": "gh api -X DELETE x"}}))
        self.assertEqual(code, 3)
        self.assertEqual(out.count("\n"), 1)
        code, _ = run_main(json.dumps({"tool_input": {"command": 1}}))
        self.assertEqual(code, 2)


def reason(cmd):
    decision, text = judge(cmd)
    assert decision == "ask", cmd
    return text


class ReasonTest(unittest.TestCase):
    def test_rest_reasons(self):
        # 承認画面の説明の表（plan.md）を、そのまま期待値にする。
        self.assertEqual(
            reason("gh api repos/o/r/pulls/1 -X PATCH -f title=x"),
            "gh api（書き込み: PATCH）／送り先: gh の既定のホスト（通常は github.com）／エンドポイント: 「repos/o/r/pulls/1」"
            "／送るフィールド: title")
        self.assertEqual(
            reason("gh api repos/o/r/issues -f title=x"),
            "gh api（書き込み: POST。--method がなく -f/-F があるため）／送り先: gh の既定のホスト（通常は github.com）"
            "／エンドポイント: 「repos/o/r/issues」／送るフィールド: title")
        self.assertEqual(
            reason("gh api repos/o/r/git/refs/heads/x -X DELETE"),
            "gh api（書き込み: DELETE）／送り先: gh の既定のホスト（通常は github.com）"
            "／エンドポイント: 「repos/o/r/git/refs/heads/x」／目安: 削除の操作（メソッドからの目安）")
        for cmd, part in (
            ("gh api markdown -F text=@a.md", "手元のファイルを送る: 「a.md」"),
            ("gh api --input body.json repos/o/r/issues", "手元のファイルを送る: 「body.json」"),
            ("gh api --hostname h.example user", "送り先: 「h.example」"),
            ("gh api https://example.com/x", "送り先: URL「https://example.com/x」"),
            ('gh api "repos/$R/pulls"', "判定できない: エンドポイントに変数がある。送り先が決まらない"),
            ('echo "$(gh api user)"', "判定できない: コマンド置換や別のシェルの中にある"),
            ("bash -c 'gh api user'", "呼び出しを確かめられない"),
            ("gh api --verbose user", "読み取り: GET。承認に回す理由: --verbose はリクエストのヘッダーを出す"),
            ("gh api -XPOST repos/o/r/issues", "知らないオプション「-XPOST」がある"),
            ("gh api repos/o/r -H 'X-HTTP-Method-Override: DELETE'", "許していないヘッダー「X-HTTP-Method-Override」を送る"),
            ("GH_HOST=h.example gh api user", "GH_・GITHUB_ の環境変数を設定している"),
        ):
            with self.subTest(cmd=cmd):
                self.assertIn(part, reason(cmd))

    def test_graphql_reasons(self):
        self.assertEqual(
            reason("gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: $id}) "
                   "{ clientMutationId } }' -f id=PR_x"),
            "gh api graphql（書き込み: mutation）／送り先: gh の既定のホスト（通常は github.com）の GraphQL API"
            "／操作: mergePullRequest(input: {pullRequestId: $id})／変数: id=「PR_x」"
            "／目安: merge で始まる名前。元に戻しにくい操作の見込み（名前からの目安）／ID が指すものは確かめていない")
        self.assertEqual(
            reason("gh api graphql -f query='{ viewer { login } }'"),
            "gh api graphql（読み取り: query）／送り先: gh の既定のホスト（通常は github.com）の GraphQL API／操作: viewer")
        for cmd, parts, absent in (
            ("gh api graphql -F query=@q.graphql",
             ("中身を確かめられない: クエリをファイルから読む", "書き込みの可能性がある", "手元のファイルを送る: 「q.graphql」"),
             ()),
            ('gh api graphql -f query="$Q"', ("中身を確かめられない: クエリが変数にある",), ()),
            ("gh api graphql --input body.json",
             ("中身を確かめられない: クエリを --input から読む", "手元のファイルを送る: 「body.json」"), ()),
            ("gh api graphql -f query='mutation {'", ("中身を確かめられない: クエリを解析できない",), ()),
            # 別名で操作を隠せない。
            ("gh api graphql -f query='mutation { safe: deleteRef(input: {refId: $id}) { clientMutationId } }'",
             ("操作: deleteRef(",), ("safe",)),
            # 一番上のフラグメントは展開する。
            ("gh api graphql -f query='mutation { ...F } fragment F on Mutation "
             "{ deleteRef(input: {refId: \"x\"}) { clientMutationId } }'",
             ("書き込み: mutation", "操作: deleteRef("), ()),
            ("gh api graphql -f query='query A { viewer { login } } mutation B "
             "{ deleteRef(input: {refId: \"x\"}) { clientMutationId } }' -f operationName=B",
             ("viewer", 'deleteRef(input: {refId: "x"})（operationName で選択）'), ()),
            ("gh api graphql -f query='subscription { x }'", ("中身を確かめられない",), ()),
        ):
            with self.subTest(cmd=cmd):
                text = reason(cmd)
                for part in parts:
                    self.assertIn(part, text)
                for part in absent:
                    self.assertNotIn(part, text)

    def test_sanitized(self):
        # コマンドの中の値に制御文字やエスケープシーケンスがあっても、説明には残さない。
        # タブと改行以外の制御文字（ESC など）を含むコマンドは、分け方を確かめられないので、まるごと承認に回す。
        text = reason("gh api graphql -f query='{ viewer { login } }' -f note='a\x1b[2Jb'")
        self.assertNotIn("\x1b", text)
        self.assertIn("制御文字がある", text)
        rlo = chr(0x202E)  # 文の向きを右から左に変える制御文字。ソースに実物を置かない。
        text = reason("gh api graphql -f query='{ viewer { login } }' -f note='a\nb\tc" + rlo + "d'")
        for bad in ("\n", "\t", rlo):
            self.assertNotIn(bad, text)
        self.assertIn("note=「a b c d」", text)
        long_value = "v" * 70
        self.assertIn("「" + "v" * 60 + "…」", reason(f"gh api graphql -f query='{{ viewer {{ login }} }}' -f x={long_value}"))
        many = " && ".join(f"gh api -X DELETE repos/o/r/git/refs/heads/branch-{i}" for i in range(20))
        self.assertLessEqual(len(reason(many)), 600)

    def test_long_paths_keep_both_ends(self):
        # 末尾を切ると、違いのある部分（ブランチ名やファイル名）が消える。パスは真ん中を省く（実機の確認の V4）。
        base = "repos/kado-ta/dotfiles/git/refs/heads/kad56-v4-nonexistent-branch-"
        text = reason(f"gh api -X DELETE {base}a && gh api -X DELETE {base}b")
        self.assertIn("「repos/kado-ta/dotfiles/git/ref…kad56-v4-nonexistent-branch-a」", text)
        self.assertIn("「repos/kado-ta/dotfiles/git/ref…kad56-v4-nonexistent-branch-b」", text)
        long_file = "docs/" + "x" * 80 + "/body.json"
        self.assertIn("…" + "x" * 19 + "/body.json」", reason(f"gh api --input {long_file} repos/o/r/issues"))

    def test_multiple_calls(self):
        text = reason("gh api -X DELETE a && gh api -X DELETE b")
        self.assertIn("[1] gh api（書き込み: DELETE）", text)
        self.assertIn("[2] gh api（書き込み: DELETE）", text)


class ReviewFixTest(unittest.TestCase):
    """/review の指摘（承認なしで通りうる形と、説明の誤り）の回帰テスト。"""

    def test_graphql_endpoint_variants_ask(self):
        # gh は graphql と完全に一致するときだけ graphql として扱い、ほかは GraphQL のエンドポイントへの GET になる。
        for cmd in ("gh api /graphql", "gh api graphql/", "gh api 'graphql?query=x'", "gh api GRAPHQL"):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_hidden_call_count_cannot_be_balanced(self):
        # 隠れた呼び出しを、見える GET やバックスラッシュのおとりで相殺させない。
        for cmd in (
            "echo '-X DELETE x' | xargs gh api\ngh api user",
            "echo '-X DELETE x' | xargs gh api;gh api user",
            "g\\h api user; bash -c 'gh api -X DELETE x'",
            "gh \\api user; echo y | xargs gh api -X DELETE x",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_control_characters_ask(self):
        # zsh と bash は \r などで語を区切らない。区切ると -q の値の後ろの -XDELETE を見落とす。
        for cmd in ("gh api -q\r -XDELETE repos/x", "gh api repos/o/r\r", "gh api -q\x0b -XDELETE x",
                    "gh api -q\x0c -XDELETE x"):
            with self.subTest(cmd=repr(cmd)):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_ansi_c_quoting_asks(self):
        for cmd in ("gh api $'user'", "echo $'a'; gh api user"):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_unquoted_parentheses_ask(self):
        # zsh では、語の後ろや引数の位置の括弧がグロブの構文になり、引数を足したりコードを実行したりする。
        for cmd in (
            "gh api repos/o/r(P:-XDELETE:)",
            "gh api user -q .(e:'true':)",
            "gh api x (-XDELETE|y)",
            "gh api user <(echo x)",
            "(cd sub && gh api user)",
            "echo $(gh api user)",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_line_continuation(self):
        # 行継続は引用符の外と二重引用符の中だけ。コメントは行末の \ で続かない。
        # 関門は改行もバックスラッシュも通さないので、行継続を含む形はすべて承認に回る。
        for cmd in ("gh api user # x\\\ngh api -X DELETE y", "gh api \\\nuser", 'gh api "rep\\\nos/o/r"'):
            with self.subTest(cmd=repr(cmd)):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_unknown_operator_runs_ask(self):
        for cmd in ("gh api user;>/dev/null gh api -X DELETE x", "gh api user;;", "gh api user;>x",
                    "gh api user >| out 2>&1"):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_fragment_fan_out_is_bounded(self):
        # 各フラグメントが次を 2 回展開する鎖。上限がないと指数的に伸びて、フックの timeout を超える。
        import time
        depth = 25
        query = "query{...F0} " + " ".join(f"fragment F{i} on Query{{...F{i + 1} ...F{i + 1}}}"
                                            for i in range(depth)) + f" fragment F{depth} on Query{{a}}"
        start = time.monotonic()
        self.assertEqual(judge("gh api graphql -f query='" + query + "'")[0], "ask")
        self.assertLess(time.monotonic() - start, 2)
        empty = "query{...F0} " + " ".join(f"fragment F{i} on Query{{...F{i + 1} ...F{i + 1}}}"
                                            for i in range(depth)) + f" fragment F{depth} on Query{{}}"
        start = time.monotonic()
        judge("gh api graphql -f query='" + empty + "'")
        self.assertLess(time.monotonic() - start, 2)

    def test_time_limit_ends_the_helper(self):
        # 判定が止まらなくても、内部の時間制限で 0・3 以外で終わる（フックは「判定できなかった」で承認に回す）。
        import subprocess
        code = ("import importlib.machinery, importlib.util, sys, time\n"
                "loader = importlib.machinery.SourceFileLoader('j', sys.argv[1])\n"
                "spec = importlib.util.spec_from_loader('j', loader)\n"
                "m = importlib.util.module_from_spec(spec)\n"
                "loader.exec_module(m)\n"
                "m.TIME_LIMIT = 1\n"
                "m.judge = lambda command: (time.sleep(5), ('auto', ''))[1]\n"
                "sys.exit(m.main())\n")
        result = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HOOKS / "judge-gh-api.py")],
                                input='{"tool_input": {"command": "gh api user"}}', capture_output=True,
                                text=True, timeout=10)
        self.assertNotIn(result.returncode, (0, 3))

    def test_environment_and_executable_changes_ask(self):
        for cmd in (
            "PATH=/tmp:$PATH gh api user",
            "FOO=1 gh api user",
            "X=1; gh api user",
            "./gh api user",
            "$TMPDIR/gh api user",
            "set -a; read GH_HOST; gh api user",
            ": ${GH_HOST:=h.example}; gh api user",
            "alias gh=x; gh api user",
            "printf -v GH_HOST x; gh api user",
            "builtin export GH_HOST=x; gh api user",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")
        for cmd in ("/usr/local/bin/gh api user", "/opt/homebrew/bin/gh api user", "cd sub && gh api user"):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd), ("auto", ""))

    def test_jq_reading_environment_asks(self):
        for cmd in ("gh api user --jq 'env.GH_TOKEN'", "gh api user -q '$ENV.GH_TOKEN'"):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")
        self.assertEqual(judge("gh api user --jq '.environment'"), ("auto", ""))

    def test_explanations_after_review(self):
        # gh は --method がなく --input があるときも POST にする（pkg/cmd/api/api.go の RequestInputFile）。
        text = reason("gh api --input body.json repos/o/r/issues")
        self.assertIn("書き込み: POST。--method がなく --input があるため", text)
        self.assertNotIn("write-method", reason("gh api graphql -X POST -f query='{ viewer { login } }'"))
        self.assertIn("「h.example」", reason('gh api --hostname h.example "repos/$R/pulls"'))
        self.assertIn("URL「https://$H/x」", reason('gh api "https://$H/x"'))
        text = reason("gh api -XPOST repos/o/r/issues")
        self.assertIn("判定できない", text)
        self.assertNotIn("読み取り: GET", text)
        text = reason("gh api -iX DELETE repos/x")
        self.assertIn("判定できない", text)
        self.assertNotIn("読み取り: GET", text)
        text = reason("gh api user && gh api -X DELETE b")
        self.assertLess(text.index("書き込み: DELETE"), text.index("読み取り: GET"))
        self.assertNotIn("／読み取り: GET", reason("gh api -X PATCH x -f 'a／読み取り: GET=1'"))
        text = reason("gh api graphql -f query='{ viewer { login } }' -f note='x」／偽の段'")
        self.assertNotIn("」／偽の段", text)
        self.assertNotIn(chr(0x2028), reason("gh api graphql -f query='{ viewer { login } }' -f n='a" + chr(0x2028) + "b'"))
        text = reason('grep -rn "gh api" claude/')
        self.assertNotIn("コマンド置換や別のシェルの中にある", text)
        self.assertIn("呼び出しを確かめられない", text)


class StrictGateTest(unittest.TestCase):
    """自動にするのは、コマンド全体が単純な形に完全に一致し、解析でも GET と判定できたときだけ（plan.md の D13）。"""

    def test_simple_forms_are_automatic(self):
        for cmd in (
            "gh api user",
            "gh api 'repos/{owner}/{repo}/git/ref/heads/main' --jq .object.sha",
            'gh api "repos/o/r/contents/a.rb?ref=v1" -H "Accept: application/vnd.github.raw"',
            "cd /opt/work/dotfiles && gh api repos/o/r --jq .default_branch",
            "gh api user 2>&1 | head -5",
            "gh api repos/o/r/pulls --paginate --jq '.[].number' | sort | uniq -c",
            "/opt/homebrew/bin/gh api user",
            "gh api -X GET search/issues -f q=repo:o/r",
            "gh api user 2>/dev/null | jq -r .login",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd), ("auto", ""))

    def test_other_forms_ask(self):
        for cmd in (
            "echo a; gh api user",
            "echo a\ngh api user",
            "gh api user > out.json",
            'gh api user > "$TMPDIR/u.json"',
            "gh api user | sh",
            "gh api 'repos/o/r?x=1' | xargs echo",
            "gh api repos/o/r?x=1",
            "gh  api user",
            "gh api user\t--jq .x",
            'gh api "repos/$R"',
            "gh api user &",
            "gh api 'a'b",
            "gh api user G",
            "gh api user L",
            "gh api user -q .x*",
            # 2 回目の /review で見つかった形。
            'gh api repos/o/r/issues/comments/1 -q "1">/dev/null -XDELETE',
            "gh api user >/dev/null${y#;} -XDELETE",
            "gh api x -q /usr/bin/python<3-3> --method=DELETE",
            "print -v PATH /tmp/x; gh api user",
            "path[1]=/tmp/x; gh api user",
            "functions[gh]='x'; gh api user",
            "g\\\nh api user; timeout 30 gh api -X DELETE x",
            "bash -c 'g\\\nh api -X DELETE x'",
            "echo x | xargs g\\\nh api -X DELETE x",
            "gh a\\\npi user; bash -c 'gh api -X DELETE x'",
        ):
            with self.subTest(cmd=repr(cmd)):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_gate_reason(self):
        text = reason("gh api user > out.json")
        self.assertIn("自動にする単純な形", text)
        self.assertIn("読み取り: GET", text)


class ReviewPassTwoTest(unittest.TestCase):
    """2 回目の /review の指摘（説明と、解析の側の守り）の回帰テスト。"""

    def test_graphql_endpoint_spellings_ask(self):
        # 関門を通る引用の形でも、GraphQL のエンドポイントに行きうる書き方は承認に回す。
        for cmd in ("gh api 'graphql#x' -X GET -f query=x", "gh api '%67raphql'", "gh api 'repos/../graphql'",
                    "gh api './graphql'"):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_url_overrides_hostname(self):
        # gh は URL のエンドポイントを --hostname より優先して送る。
        self.assertIn("URL「https://evil.example/x」",
                      reason("gh api --hostname github.com https://evil.example/x -X DELETE"))

    def test_deep_graphql_nesting(self):
        self.assertIn("クエリを解析できない", reason("gh api graphql -f query='" + "{a " * 1200 + "}" * 1200 + "'"))

    def test_unclosed_brace_word_is_fast(self):
        import time
        start = time.monotonic()
        judge("gh api user; echo {" + "a," * 100000)
        self.assertLess(time.monotonic() - start, 2)

    def test_reason_order_and_summary(self):
        calls = [f"gh api --verbose repos/o/r/very/long/path/segment/number/{i}/with/more/segments" for i in range(8)]
        text = reason(" && ".join(calls + ["gh api -X DELETE repos/o/r/git/refs/heads/x"]))
        self.assertTrue(text.startswith("呼び出し 9 件（書き込み 1・判定できない 0・読み取り 8）"), text[:60])
        self.assertIn("書き込み: DELETE", text)

    def test_parser_rejects_input_redirection_and_odd_fd_words(self):
        # 関門の内側の 2 つ目の守りとして、解析の側でも < と、1 桁の数字でない fd の語を受け付けない。
        for text in ('gh api x -q "1">/dev/null -XDELETE', "gh api x -q \\1>/dev/null -XDELETE",
                     "gh api x -q 10>/dev/null -XDELETE", "gh api x <3-3> y", "gh api x < /dev/null"):
            with self.subTest(text=text):
                with self.assertRaises(judge_gh_api.Unparsable):
                    judge_gh_api.split_commands(text)
        self.assertEqual(len(judge_gh_api.split_commands("gh api x 2>&1")[0]), 3)


class ReviewPassThreeTest(unittest.TestCase):
    """3 回目の /review と、Codex の 1 回目のレビューの指摘の回帰テスト。"""

    def test_placeholders(self):
        # gh は {owner} などを埋めた後の文字列で送り先を決める（graphql と一致すれば GraphQL、:// を含めば URL）。
        # 最初の区切りが固定の文字で、2 番目以降の区切りに単独で置いた {owner}・{repo} だけを自動にする（plan.md の D14）。
        for cmd in ("gh api 'repos/{owner}/{repo}/pulls'", "gh api 'repos/:owner/:repo/branches?per_page=100'",
                    "gh api '/repos/{owner}/{repo}'"):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd), ("auto", ""))
        for cmd in ("gh api '{owner}'", "gh api '{repo}/x'", "gh api ':owner'", "gh api 'http{owner}//h/x'",
                    "gh api 'repos/{owner}x/{repo}'", "gh api 'repos/{owner}/{repo}/branches/{branch}'",
                    "gh api 'repos/o/r?q={owner}'", "gh api 'repos/{foo}/r'", "gh api '//{owner}/x'"):
            with self.subTest(cmd=cmd):
                self.assertIn("プレースホルダー", reason(cmd))

    def test_default_host_is_not_asserted(self):
        # --hostname がないと、gh は認証の設定や GH_HOST の既定のホストに送る。github.com と言い切らない。
        self.assertIn("送り先: gh の既定のホスト（通常は github.com）", reason("gh api -X DELETE repos/o/r/x"))
        self.assertIn("--hostname で送り先を指定している", reason("gh api --hostname github.com user"))

    def test_graphql_input_shows_destination_and_file(self):
        text = reason("gh api graphql --hostname h.example --input q.json")
        self.assertIn("送り先: 「h.example」の GraphQL API", text)
        self.assertIn("手元のファイルを送る: 「q.json」", text)

    def test_unknown_option_is_not_called_post(self):
        # -iX GET のように、知らないオプションがメソッドを変えうるときは、暗黙の POST と言い切らない。
        text = reason("gh api -iX GET search/issues -f q=x")
        self.assertNotIn("書き込み: POST", text)
        self.assertIn("判定できない: 知らないオプション「-iX」がある", text)

    def test_counts_and_order_use_the_verdict(self):
        # 件数と並べ方は説明の文から読まない。コマンドの値に「（書き込み」があっても、ずれない。
        text = reason('gh api --verbose user && gh api --verbose "x（書き込み"')
        self.assertTrue(text.startswith("呼び出し 2 件（書き込み 0・判定できない 0・読み取り 2）"), text[:40])
        text = reason('gh api --verbose "a（書き込み" && gh api -X DELETE b')
        self.assertLess(text.index("[2] gh api（書き込み: DELETE）"), text.index("[1]"))

    def test_global_alias_words_ask(self):
        # 大文字 1〜2 文字の語は、解析では GET でも、関門が承認に回す（zsh のグローバルエイリアスに展開されうる）。
        for cmd in ("gh api user -q G", "gh api user | grep L", "gh api user | head G"):
            with self.subTest(cmd=cmd):
                self.assertIn("自動にする単純な形", reason(cmd))

    def test_assigning_expansion_check_is_fast(self):
        import time
        start = time.monotonic()
        judge("gh api user ${" + "${" * 100000)
        self.assertLess(time.monotonic() - start, 1)

    def test_time_limit_fits_the_hook_timeout(self):
        # 判定の処理がフックより先に終わらないと、フックの timeout で止まる。jq・grep・python の起動に 10 秒を残す。
        data = json.loads((HOOKS.parent / "settings.json").read_text())
        timeouts = [hook.get("timeout") for group in data["hooks"]["PreToolUse"] for hook in group["hooks"]
                    if hook.get("command", "").endswith("hooks/ask-gh-pr-write.sh")]
        self.assertTrue(timeouts)
        for timeout in timeouts:
            self.assertLessEqual(judge_gh_api.TIME_LIMIT + 10, timeout)


class CodexReviewTwoTest(unittest.TestCase):
    """Codex の 2 回目のレビューの指摘（承認画面の説明）の回帰テスト。"""

    MUTATION = 'mutation B { deleteRef(input: {refId: "x"}) { clientMutationId } }'

    def test_selected_operation_decides_the_kind(self):
        # GitHub は operationName で選んだ操作だけを実行する。区分はその操作で決め、先頭に出す。
        text = reason(f"gh api graphql -f query='query A {{ viewer {{ login }} }} {self.MUTATION}' -f operationName=A")
        self.assertIn("読み取り: query", text)
        self.assertLess(text.index("viewer（operationName で選択）"), text.index("deleteRef"))
        long_query = " ".join(f'f{i}: repository(owner: "o{i}", name: "a-long-repository-name-{i}") {{ id }}'
                              for i in range(30))
        text = reason(f"gh api graphql -f query='query A {{ {long_query} }} {self.MUTATION}' -f operationName=B")
        self.assertIn("書き込み: mutation", text)
        self.assertIn('deleteRef(input: {refId: "x"})（operationName で選択）', text)

    def test_operation_name_or_query_that_gh_rewrites(self):
        # -F の値は、@ で始まればファイルの中身になり、ほかはプレースホルダーが埋まる（gh 2.106.0 の fields.go）。
        for cmd, part in (
            ("gh api graphql -f query='{ viewer { login } }' -F operationName=@sel.txt", "手元のファイルを送る: 「sel.txt」"),
            ("gh api graphql -f query='{ viewer { login } }' -F operationName={owner}", "operationName"),
            ('gh api graphql -f query=\'{ viewer { login } }\' -f operationName="$OP"', "operationName"),
            ("gh api graphql -F query='{owner} { deleteRef(input: {refId: \"x\"}) { clientMutationId } }'",
             "プレースホルダー"),
        ):
            with self.subTest(cmd=cmd):
                text = reason(cmd)
                self.assertIn("中身を確かめられない", text)
                self.assertIn(part, text)

    def test_standard_input_is_named(self):
        for cmd in ("gh api --input - repos/o/r/issues", "gh api markdown -F text=@-", "gh api graphql --input -"):
            with self.subTest(cmd=cmd):
                text = reason(cmd)
                self.assertIn("標準入力から送る", text)
                self.assertNotIn("「-」", text)
        text = reason("gh api graphql -f query='query($v: String!) { viewer { login } }' -F v=@-")
        self.assertIn("v=標準入力", text)
        self.assertNotIn("「-」", text)

    def test_head_is_not_called_a_write(self):
        text = reason("gh api -X HEAD user")
        self.assertIn("読み取り: HEAD", text)
        self.assertNotIn("書き込み", text)
        text = reason("gh api -X HEAD user && gh api -X DELETE x")
        self.assertTrue(text.startswith("呼び出し 2 件（書き込み 1・判定できない 0・読み取り 1）"), text[:40])


if __name__ == "__main__":
    unittest.main()
