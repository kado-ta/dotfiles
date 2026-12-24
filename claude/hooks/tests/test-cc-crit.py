import contextlib
import fcntl
import hashlib
import http.server
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
import urllib.parse
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BIN = Path(__file__).resolve().parents[2] / "bin"
loader = importlib.machinery.SourceFileLoader("cc_crit", str(BIN / "cc-crit"))
spec = importlib.util.spec_from_loader(loader.name, loader)
wrapper = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = wrapper
loader.exec_module(wrapper)

REQUEST = ".cc-crit-request.json"
SESSION = "d58eb1c63694"


def reply_request(**changes):
    data = {"session": SESSION, "replies": [{"reply_to": "c_73f150", "body": "3.3 を更新しました。\n\t詳細は下記"}]}
    data.update(changes)
    return data


def comment(**changes):
    data = {"kind": "decision", "path": "docs/plan.md", "line": 1, "body": "A 案を推奨する"}
    data.update(changes)
    return {k: v for k, v in data.items() if v is not None}


# PR の文面のない push の依頼では使われない。インストールしたラッパーを読み込ませないために渡す。
FAKE_PR = SimpleNamespace()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cc-crit-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.repo = self.root / "repo"
        # find_toplevel は .git の有無だけを見て、git は実行しない。
        (self.repo / ".git").mkdir(parents=True)
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "plan.md").write_text("# plan\n", encoding="utf-8")
        (self.root / "outside.md").write_text("outside\n", encoding="utf-8")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.repo)

    def write_request(self, data=None, raw=None):
        Path(REQUEST).write_bytes(raw if raw is not None else json.dumps(data).encode("utf-8"))

    def assertDenied(self, fn, *args):
        with self.assertRaises(wrapper.Denied):
            fn(*args)


class ClaimTests(Base):
    def test_claims_and_removes_the_request(self):
        self.write_request({"files": ["docs/plan.md"]})
        raw = wrapper.claim_request()
        self.assertEqual(json.loads(raw), {"files": ["docs/plan.md"]})
        self.assertFalse(os.path.lexists(REQUEST))

    def test_missing_request_is_denied(self):
        self.assertDenied(wrapper.claim_request)

    def test_invalid_content_is_claimed_and_removed_before_parsing(self):
        self.write_request(raw=b"not json")
        raw = wrapper.claim_request()
        self.assertFalse(os.path.lexists(REQUEST))
        self.assertDenied(wrapper.parse_request, raw, "review")

    def test_symlink_is_denied_and_removed(self):
        target = self.root / "target.json"
        target.write_text('{"files": []}', encoding="utf-8")
        os.symlink(target, REQUEST)
        self.assertDenied(wrapper.claim_request)
        self.assertFalse(os.path.lexists(REQUEST))
        self.assertTrue(target.exists())

    def test_hard_link_is_denied_and_removed(self):
        other = self.root / "other.json"
        other.write_text('{"files": []}', encoding="utf-8")
        os.link(other, REQUEST)
        self.assertDenied(wrapper.claim_request)
        self.assertFalse(os.path.lexists(REQUEST))
        self.assertTrue(other.exists())

    def test_fifo_is_denied_without_blocking(self):
        os.mkfifo(REQUEST)
        self.assertDenied(wrapper.claim_request)
        self.assertFalse(os.path.lexists(REQUEST))

    def test_oversized_request_is_denied_and_removed(self):
        self.write_request(raw=b"{" + b" " * wrapper.MAX_REQUEST + b"}")
        self.assertDenied(wrapper.claim_request)
        self.assertFalse(os.path.lexists(REQUEST))


class ParseReviewTests(Base):
    def parse(self, data):
        return wrapper.parse_request(json.dumps({"comments": [], **data}).encode("utf-8"), "review")

    def test_files_are_returned(self):
        self.assertEqual(self.parse({"files": ["docs/plan.md"]}), {"files": ["docs/plan.md"], "comments": []})

    def test_omitted_files_mean_the_branch_diff(self):
        self.assertEqual(self.parse({}), {"files": [], "comments": []})

    def test_too_many_files_are_denied(self):
        self.assertDenied(self.parse, {"files": [f"f{i}.md" for i in range(wrapper.MAX_FILES + 1)]})

    def test_non_string_file_is_denied(self):
        self.assertDenied(self.parse, {"files": [1]})

    def test_empty_file_name_is_denied(self):
        self.assertDenied(self.parse, {"files": [""]})

    def test_files_must_be_a_list(self):
        self.assertDenied(self.parse, {"files": "docs/plan.md"})

    def test_unknown_key_is_denied(self):
        self.assertDenied(self.parse, {"files": [], "host": "0.0.0.0"})

    def test_reply_fields_are_denied_for_review(self):
        self.assertDenied(self.parse, reply_request())


class ParseCommentsTests(Base):
    """人間が読む前に付けるコメント（依頼の comments）の形。"""

    def parse(self, comments):
        return wrapper.parse_request(json.dumps({"comments": comments}).encode("utf-8"), "review")["comments"]

    def denied(self, comments):
        with self.assertRaises(wrapper.Denied) as cm:
            self.parse(comments)
        reason = cm.exception.reason
        # 「知らないキー」など、別の理由の拒否で通さない。
        self.assertTrue(reason.startswith("comments") or '"kind"' in reason, reason)
        self.assertNotIn("SECRET", reason)
        return reason

    def test_heading_is_added_for_each_kind(self):
        for kind, heading in (("decision", "【判断】"), ("focus", "【重点】"),
                              ("risk", "【リスク】"), ("unverified", "【未確認】")):
            with self.subTest(kind=kind):
                self.assertEqual(self.parse([comment(kind=kind)]),
                                 [{"path": "docs/plan.md", "line": 1, "body": heading + "A 案を推奨する"}])

    def test_missing_comments_are_denied_with_the_format(self):
        for data in ({}, {"files": ["docs/plan.md"]}, {"push": {}}):
            with self.subTest(data=data):
                with self.assertRaises(wrapper.Denied) as cm:
                    wrapper.parse_request(json.dumps(data).encode(), "review", FAKE_PR)
                self.assertIn('"kind"', cm.exception.reason)
                self.assertIn("[]", cm.exception.reason)

    def test_empty_list_is_accepted(self):
        self.assertEqual(self.parse([]), [])

    def test_line_may_be_omitted(self):
        self.assertIsNone(self.parse([comment(line=None)])[0]["line"])

    def test_non_list_is_denied(self):
        for value in ({}, "SECRET", None):
            with self.subTest(value=value):
                self.assertIn('"kind"', self.denied(value))

    def test_unknown_or_missing_keys_are_denied(self):
        for key in ("author", "resolved", "scope", "end_line"):
            with self.subTest(added=key):
                self.denied([comment(**{key: "SECRET"})])
        for key in ("kind", "path", "body"):
            with self.subTest(removed=key):
                self.denied([comment(**{key: None})])
        self.denied(["SECRET"])

    def test_unknown_kind_is_denied(self):
        for kind in ("Decision", "SECRET", "", 1, ["risk"]):
            with self.subTest(kind=kind):
                self.denied([comment(kind=kind)])

    def test_line_must_be_a_positive_integer(self):
        for line in (0, -1, True, 1.0, "1", None):
            with self.subTest(line=line):
                self.denied([{**comment(), "line": line}])

    def test_body_limits(self):
        for body in ("a" * wrapper.MAX_BODY, "a\n\tb"):
            self.assertEqual(self.parse([comment(body=body)])[0]["body"], "【判断】" + body)
        for body in ("", "a" * (wrapper.MAX_BODY + 1), "SECRET\x1b[31m", "SECRET\r", "SECRET\x00",
                     "SECRET" + chr(0xD800), 1):
            with self.subTest(body=body if body == 1 else body[:10]):
                self.denied([comment(body=body)])

    def test_path_limits(self):
        for path in ("", "SECRET\n", 1, "SECRET" + chr(0xD800), "a\\SECRET", "/SECRET", "./SECRET", "a//SECRET",
                     "a/../SECRET", "SECRET/", "..", "../SECRET", "."):
            with self.subTest(path=path):
                self.denied([comment(path=path)])

    def test_count_limits(self):
        many = [comment(body=str(i)) for i in range(51)]
        self.assertEqual(len(self.parse(many[:50])), 50)
        self.denied(many)

    def test_same_kind_path_and_body_is_denied(self):
        # 行だけが違うものは、2 回目からのラウンドで同じコメントとみなされる。
        self.assertIn("comments[1]", self.denied([comment(line=1), comment(line=2)]))

    def test_same_body_with_another_kind_is_accepted(self):
        self.assertEqual(len(self.parse([comment(kind="focus"), comment(kind="risk")])), 2)

    def test_reply_does_not_accept_comments(self):
        self.assertDenied(wrapper.parse_request, json.dumps(reply_request(comments=[])).encode("utf-8"), "reply")


class ParsePushTests(Base):
    """push のレビューの依頼（{"push": {"since": …, "pr": {…}}}）。"""

    def setUp(self):
        super().setUp()
        self.pr_module, _ = wrapper.load_push_wrappers(BIN)

    def parse(self, data):
        return wrapper.parse_request(json.dumps({"comments": [], **data}).encode("utf-8"), "review", self.pr_module)

    def pr(self, **changes):
        return {"title": "feat: demo", "body": "body", "base": "main", "draft": False, **changes}

    def test_push_without_pr_is_accepted(self):
        self.assertEqual(self.parse({"push": {}}), {"push": {"since": None, "pr": None}, "comments": []})
        since = "a" * 40
        self.assertEqual(self.parse({"push": {"since": since, "pr": self.pr()}}),
                         {"push": {"since": since, "pr": self.pr()}, "comments": []})

    def test_push_with_files_is_denied(self):
        self.assertDenied(self.parse, {"files": [], "push": {}})

    def test_unknown_push_key_is_denied(self):
        for push in ({"base": "x" * 40}, [], "push"):
            with self.subTest(push=push):
                self.assertDenied(self.parse, {"push": push})

    def test_malformed_since_is_denied(self):
        for since in ("A" * 40, "a" * 39, 1234, "a" * 40 + "\n", "-" + "a" * 39):
            with self.subTest(since=since):
                self.assertDenied(self.parse, {"push": {"since": since}})

    def test_pr_is_checked_like_cc_safe_pr(self):
        for pr in (self.pr(title="bad\x07title"), self.pr(title="t" * 257), self.pr(draft="yes"),
                   {"title": "feat: demo"}, self.pr(head="feature/x"), self.pr(base="-main")):
            with self.subTest(pr=pr):
                self.assertDenied(self.parse, {"push": {"pr": pr}})

    def test_pr_text_with_unpaired_surrogates_is_denied(self):
        # 一覧は、読めないバイトを x と 16 進 2 桁で書く。PR の文面（JSON）の対になっていないサロゲートと取り違えさせない。
        for pr in (self.pr(title="a" + chr(0xDCFF)), self.pr(body="b" + chr(0xD800))):
            with self.subTest(pr=pr):
                self.assertDenied(self.parse, {"push": {"pr": pr}})
        # 対になったサロゲート（BMP の外の文字）は通す。
        emoji = self.pr(body="ok " + chr(0x1F600))
        self.assertEqual(self.parse({"push": {"pr": emoji}})["push"]["pr"], emoji)

    def test_files_review_is_unchanged(self):
        self.assertEqual(self.parse({"files": ["docs/plan.md"]}), {"files": ["docs/plan.md"], "comments": []})
        self.assertEqual(self.parse({}), {"files": [], "comments": []})
        self.assertEqual(wrapper.parse_request(b'{"comments": []}', "review"), {"files": [], "comments": []})


class PushWrapperLoadTests(Base):
    def test_loads_both_wrappers_from_a_directory(self):
        pr_module, push_module = wrapper.load_push_wrappers(BIN)
        self.assertTrue(callable(pr_module.pr_draft))
        self.assertTrue(callable(push_module.write_approval))

    def test_production_directory_must_be_root_owned(self):
        # リポジトリの claude/bin を本番の置き場所に見せる。ファイルは自分の所有なので拒否する。
        with mock.patch.object(wrapper, "PUSH_DIR", BIN):
            self.assertDenied(wrapper.load_push_wrappers, BIN)
            real_lstat = os.lstat

            def as_root(path):
                st = real_lstat(path)
                return os.stat_result((st.st_mode & ~0o022, st.st_ino, st.st_dev, st.st_nlink, 0, *st[5:]))

            with mock.patch.object(os, "lstat", as_root):
                pr_module, _ = wrapper.load_push_wrappers(BIN)
            self.assertTrue(callable(pr_module.check_pr_approval))

    def test_missing_wrapper_is_denied(self):
        empty = self.root / "empty"
        empty.mkdir()
        self.assertDenied(wrapper.load_push_wrappers, empty)

    def test_outdated_wrappers_are_denied(self):
        # 古い cc-safe-pr・cc-safe-push が入っているときは、承認の後に落ちるのではなく、先に拒否する。
        old = self.root / "old"
        old.mkdir()
        (old / "cc-safe-pr").write_text("import types\ndef load_push_policy():\n    return types.ModuleType('cc_safe_push')\n",
                                        encoding="utf-8")
        self.assertDenied(wrapper.load_push_wrappers, old)


class ParseReplyTests(Base):
    def parse(self, data):
        return wrapper.parse_request(json.dumps(data).encode("utf-8"), "reply")

    def test_valid_reply_is_returned(self):
        self.assertEqual(self.parse(reply_request()), reply_request())

    def test_missing_session_is_denied(self):
        data = reply_request()
        del data["session"]
        self.assertDenied(self.parse, data)

    def test_malformed_session_is_denied(self):
        for session in ("D58EB1C63694", "d58eb1c6369", "d58eb1c63694x", "../../etc", 123):
            with self.subTest(session=session):
                self.assertDenied(self.parse, reply_request(session=session))

    def test_missing_or_empty_replies_are_denied(self):
        data = reply_request()
        del data["replies"]
        self.assertDenied(self.parse, data)
        self.assertDenied(self.parse, reply_request(replies=[]))

    def test_too_many_replies_are_denied(self):
        replies = [{"reply_to": "c_73f150", "body": "ok"}] * (wrapper.MAX_REPLIES + 1)
        self.assertDenied(self.parse, reply_request(replies=replies))

    def test_reply_to_a_review_level_comment_is_accepted(self):
        data = reply_request(replies=[{"reply_to": "r_b4c9e1", "body": "全体のコメントへの返信"}])
        self.assertEqual(self.parse(data), data)

    def test_malformed_reply_to_is_denied(self):
        for reply_to in ("rp_bc1969", "c_XYZXYZ", "c_123", "c_73f150 --resolve", 7):
            with self.subTest(reply_to=reply_to):
                self.assertDenied(self.parse, reply_request(replies=[{"reply_to": reply_to, "body": "ok"}]))

    def test_extra_reply_fields_are_denied(self):
        # 解決済みへの変更、author の指定、新しいコメントの追加はできない。
        for extra in ({"resolve": True}, {"author": "kado-ta"}, {"file": "docs/plan.md", "line": 1}):
            with self.subTest(extra=extra):
                reply = {"reply_to": "c_73f150", "body": "ok", **extra}
                self.assertDenied(self.parse, reply_request(replies=[reply]))

    def test_body_with_control_characters_is_denied(self):
        for body in ("\x1b[31mred", "carriage\rreturn", "nul\0byte"):
            with self.subTest(body=body):
                self.assertDenied(self.parse, reply_request(replies=[{"reply_to": "c_73f150", "body": body}]))

    def test_empty_or_oversized_body_is_denied(self):
        for body in ("", "x" * (wrapper.MAX_BODY + 1), None):
            with self.subTest(length=None if body is None else len(body)):
                self.assertDenied(self.parse, reply_request(replies=[{"reply_to": "c_73f150", "body": body}]))

    def test_review_fields_are_denied_for_reply(self):
        self.assertDenied(self.parse, {"files": []})


class ParseEncodingTests(Base):
    def test_duplicate_keys_are_denied(self):
        self.assertDenied(wrapper.parse_request, b'{"files": [], "files": ["docs/plan.md"]}', "review")

    def test_byte_order_mark_is_denied(self):
        self.assertDenied(wrapper.parse_request, b'\xef\xbb\xbf{"files": []}', "review")

    def test_invalid_utf8_is_denied(self):
        self.assertDenied(wrapper.parse_request, b'{"files": ["\xff.md"]}', "review")

    def test_non_object_is_denied(self):
        self.assertDenied(wrapper.parse_request, b'["docs/plan.md"]', "review")

    def test_non_finite_number_is_denied(self):
        self.assertDenied(wrapper.parse_request, b'{"files": NaN}', "review")


class ToplevelTests(Base):
    def test_repository_root(self):
        self.assertEqual(wrapper.find_toplevel(self.repo), self.repo)

    def test_from_a_subdirectory(self):
        self.assertEqual(wrapper.find_toplevel(self.repo / "docs"), self.repo)

    def test_worktree_with_a_git_file(self):
        worktree = self.root / "worktree"
        (worktree / "sub").mkdir(parents=True)
        (worktree / ".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n", encoding="utf-8")
        self.assertEqual(wrapper.find_toplevel(worktree / "sub"), worktree)

    def test_outside_a_repository_is_denied(self):
        self.assertDenied(wrapper.find_toplevel, self.root)


class ResolveFilesTests(Base):
    def resolve(self, files, cwd=None):
        return wrapper.resolve_files(files, cwd or self.repo, self.repo)

    def test_relative_path_becomes_absolute(self):
        self.assertEqual(self.resolve(["docs/plan.md"]), [str(self.repo / "docs" / "plan.md")])

    def test_relative_to_a_subdirectory(self):
        self.assertEqual(self.resolve(["plan.md"], cwd=self.repo / "docs"), [str(self.repo / "docs" / "plan.md")])

    def test_symlink_inside_the_repository_resolves_to_the_target(self):
        os.symlink(self.repo / "docs" / "plan.md", self.repo / "link.md")
        self.assertEqual(self.resolve(["link.md"]), [str(self.repo / "docs" / "plan.md")])

    def test_option_like_name_is_denied(self):
        for name in ("-o", "--pr", "-"):
            with self.subTest(name=name):
                self.assertDenied(self.resolve, [name])

    def test_path_outside_the_repository_is_denied(self):
        for name in ("../outside.md", str(self.root / "outside.md")):
            with self.subTest(name=name):
                self.assertDenied(self.resolve, [name])

    def test_symlink_pointing_outside_is_denied(self):
        os.symlink(self.root / "outside.md", self.repo / "escape.md")
        self.assertDenied(self.resolve, ["escape.md"])

    def test_directory_is_denied(self):
        self.assertDenied(self.resolve, ["docs"])

    def test_missing_file_is_denied(self):
        self.assertDenied(self.resolve, ["missing.md"])

    def test_file_inside_dot_git_is_denied(self):
        (self.repo / ".git" / "config").write_text("[core]\n", encoding="utf-8")
        self.assertDenied(self.resolve, [".git/config"])

    def test_fifo_is_denied(self):
        os.mkfifo(self.repo / "pipe")
        self.assertDenied(self.resolve, ["pipe"])


COVERED = ["~/.ssh/id_*", "~/.ssh/config", "~/.aws/credentials", "~/dotfiles/aws/credentials", "~/Library/Keychains",
           "~/.colima/_lima/_config", "~/.lima/_config", "~/.crit", "/**/.obsidian/plugins", "~/Dev/workbook_intake",
           "~/.config/gcloud", "~/Library/Containers", "~/Library/Group Containers",
           "~/Library/Application Support/1Password"]

# 偽物は python の実体で動かす。/usr/bin/python3 は xcrun の中継役で、SDKROOT などを環境変数に足すため。
PYTHON = os.path.realpath(sys.executable)

# sandbox-exec の偽物。受け取った引数と環境変数を記録し、-f / -p / -D を飛ばして残りを実行する（sandbox はかけない）。
FAKE_SANDBOX = """\
#!{python} -I
import json, os, sys
args = sys.argv[1:]
with open({calls!r}, "a") as f:
    f.write(json.dumps({{"tool": "sandbox-exec", "argv": args, "env": dict(os.environ), "cwd": os.getcwd()}}) + "\\n")
i = 0
while i < len(args) and args[i] in ("-f", "-p", "-D"):
    i += 2
os.execv(args[i], args[i:])
"""

# crit の偽物。mode ファイルの内容で振る舞いを変える。
FAKE_CRIT = """\
#!{python} -I
import fcntl, json, os, signal, sys, time
from pathlib import Path
root = Path({root!r})
args = sys.argv[1:]
record = {{"tool": "crit", "argv": args, "env": dict(os.environ), "cwd": os.getcwd(), "pid": os.getpid()}}
if args[:1] == ["comment"]:
    record["stdin"] = sys.stdin.read()
with open(root / "calls.jsonl", "a") as f:
    f.write(json.dumps(record) + "\\n")

def lockcheck(name):
    # cc-crit の起動のロック（専用 HOME の 1 つ上の lock）を、3 秒まで取れるか試す。
    fd = os.open(str(Path(os.environ["HOME"]).parent / "lock"), os.O_RDWR | os.O_CREAT, 0o600)
    result = "held"
    deadline = time.time() + 3
    while time.time() < deadline:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
            result = "acquired"
            break
        except BlockingIOError:
            time.sleep(0.05)
    os.close(fd)
    (root / name).write_text(result)

if args[:1] == ["comment"]:
    lockcheck("lockcheck-comment")
    if (root / "comment-fail").exists():
        print("Error: SECRET", flush=True)
        sys.exit(1)
    print("Replied to the comments", flush=True)
    sys.exit(0)
if args[:1] == ["stop"]:
    print("Daemon stopped.", flush=True)
    sys.exit(0)
mode = (root / "mode").read_text().strip()
if mode == "fail":
    print("Error: listen tcp 127.0.0.1: bind: address already in use", flush=True)
    sys.exit(1)
if mode == "hang":
    def on_term(signum, frame):
        (root / "terminated").write_text("1")
        sys.exit(0)
    signal.signal(signal.SIGTERM, on_term)
    print("waiting", flush=True)
    time.sleep(30)
    sys.exit(0)
port = int(args[args.index("-p") + 1])
sessions = Path(os.environ["HOME"]) / ".crit" / "sessions"
sessions.mkdir(parents=True, exist_ok=True)
entry = sessions / "abcdefabcdef.json"
daemon_pid = int((root / "daemon-pid").read_text()) if (root / "daemon-pid").exists() else os.getpid()
if mode == "connected" and entry.exists():
    # 動いている daemon につなぐときは、-p の番号ではなく、その daemon のポートを使う。
    port = json.loads(entry.read_text())["port"]
else:
    entry.write_text(json.dumps({{"pid": daemon_pid, "port": port, "host": "127.0.0.1"}}))
if mode in ("started", "lockcheck", "push-unresolved", "push-move-head"):
    print(f"Started crit daemon at http://localhost:{{port}} (session abcdefabcdef, PID {{daemon_pid}})", flush=True)
    if mode == "lockcheck":
        lockcheck("lockcheck")
else:
    print(f"Connected to crit daemon at http://localhost:{{port}} (session abcdefabcdef)", flush=True)
if mode == "push-unresolved":
    # コメントの JSON の中に承認の文字列があっても、承認ではない。crit はこのときも終了コード 0 で終わる。
    print("approved: false", flush=True)
    print('[{{"id": "c_000001", "body": "approved: true"}}]', flush=True)
    sys.exit(0)
if mode == "push-move-head":
    # レビューの途中で、作業リポジトリの HEAD が動く。
    import subprocess
    subprocess.run(["git", "-C", str(root / "repo"), "-c", "user.name=t", "-c", "user.email=t@e",
                    "commit", "-q", "--allow-empty", "-m", "moved"], check=True)

def wait_for(*names):
    deadline = time.time() + 10
    while time.time() < deadline and not any((root / name).exists() for name in names):
        time.sleep(0.02)

if (root / "hold").exists():
    # 人間が Finish Review を押すか、daemon が終わるまで待つ。
    wait_for("finish", "shutdown")
if (root / "shutdown").exists():
    print("approved: false", flush=True)
    sys.exit(0)
if (root / "finish.json").exists():
    listed = (root / "finish.json").read_text()
else:
    # 既定では、投稿された全件を、人間が解決したことにする。
    calls = [json.loads(line) for line in (root / "calls.jsonl").read_text().splitlines()]
    listed = json.dumps([{{"path": item["path"], "body": item["body"], "author": "Claude Code", "resolved": True}}
                         for call in calls if call["tool"] == "crit" and call["argv"][:1] == ["comment"]
                         for item in json.loads(call["stdin"]) if "path" in item])
print("approved: true", flush=True)
print("The review was approved.\\n", flush=True)
if not (root / "no-header").exists():
    print("ALL COMMENTS (JSON):", flush=True)
print(listed, flush=True)
print("\\nThe JSON above lists every comment.", flush=True)
if (root / "linger").exists():
    wait_for("shutdown")
"""

FAKE_OPEN = """\
#!{python} -I
import json, sys
from pathlib import Path
with open({calls!r}, "a") as f:
    f.write(json.dumps({{"tool": "open", "argv": sys.argv[1:]}}) + "\\n")
(Path({calls!r}).parent / "finish").touch()
"""


def can_listen():
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
        return True
    except PermissionError:
        return False


# Claude Code の sandbox の中では localhost でも待ち受けられない。
CAN_LISTEN = can_listen()


def free_ports(count):
    if not CAN_LISTEN:
        # 待ち受けできない環境では、どこにもつながらない固定の番号を使う。
        return list(range(47950, 47950 + count))
    sockets = [socket.socket() for _ in range(count)]
    try:
        for s in sockets:
            s.bind(("127.0.0.1", 0))
        return [s.getsockname()[1] for s in sockets]
    finally:
        for s in sockets:
            s.close()


def hunk(start, count):
    return {"OldStart": 1, "OldCount": 1, "NewStart": start, "NewCount": count, "Header": "@@", "Lines": []}


class FakeApi:
    """crit の API の偽物。応答の形は、crit 0.25.1 で実測したものに合わせる（KAD-311 の test-report）。"""

    def __init__(self, calls):
        self.calls = calls
        self.files = [{"path": "docs/plan.md", "status": "modified", "file_type": "markdown", "comment_count": 0}]
        self.hunks = {}
        self.contents = {"docs/plan.md": "# plan\n"}
        self.comments = {}
        self.round = 1
        self.loading = 0  # この回数だけ、準備中（503）を返す
        self.advance = False  # crit が起動した後の review_round を 1 つ増やす
        self.broken_ports = ()
        self.mangle = lambda item: item  # 読み込まれた投稿を変える。None なら、読み込まれない
        self.daemon = None  # 偽の daemon（sleep のプロセス）
        self.stubborn = False  # 終了の呼び出しを受けても、daemon が終わらない
        self.requests = []

    def started(self):
        return self.calls.exists() and any(
            call["tool"] == "crit" and call["argv"][:1] not in (["comment"], ["stop"])
            for call in map(json.loads, self.calls.read_text(encoding="utf-8").splitlines()))

    def shutdowns(self):
        return [(port, query) for method, port, path, query in self.requests if path == "/api/shutdown"]

    def shut_down(self, query):
        if self.daemon is None or query != {"pid": str(self.daemon.pid)}:
            raise wrapper.Failed("status 409")
        if not self.stubborn:
            self.daemon.terminate()
            self.daemon.wait()
            (self.calls.parent / "shutdown").touch()
        return {"status": "stopping"}

    def posted(self):
        """偽の crit が受け取った投稿を、パスごとに返す。返信は除く。"""
        result = {}
        if self.calls.exists():
            for call in map(json.loads, self.calls.read_text(encoding="utf-8").splitlines()):
                if call["tool"] == "crit" and call["argv"][:1] == ["comment"]:
                    for item in json.loads(call["stdin"]):
                        if "path" in item:
                            line = item.get("line", 0)
                            loaded = self.mangle(
                                {"id": "c_000001", "start_line": line, "end_line": line, "body": item["body"],
                                 "author": call["argv"][call["argv"].index("--author") + 1]})
                            if loaded is not None:
                                result.setdefault(item["path"], []).append(loaded)
        return result

    def __call__(self, port, path, query=None, method="GET", timeout=None):
        self.requests.append((method, port, path, query))
        if port in self.broken_ports:
            raise wrapper.NotReady("crit is still loading")
        if (method, path) == ("POST", "/api/shutdown"):
            return self.shut_down(query)
        if self.loading:
            self.loading -= 1
            raise wrapper.NotReady("crit is still loading")
        if (method, path, query) == ("GET", "/api/session", {"scope": "all"}):
            number = self.round + 1 if self.advance and self.started() else self.round
            return {"mode": "git", "review_round": number, "files": self.files, "session_key": "abcdefabcdef"}
        if (method, path) == ("GET", "/api/file/diff") and query["scope"] == "all":
            return {"hunks": self.hunks[query["path"]]}
        if (method, path) == ("GET", "/api/file"):
            return {"content": self.contents[query["path"]], "path": query["path"]}
        if (method, path, query) == ("GET", "/api/files/comments", None):
            result = {name: list(items) for name, items in self.comments.items()}
            for name, items in self.posted().items():
                result.setdefault(name, []).extend(items)
            return result
        raise AssertionError(f"unexpected request: {method} {path} {query}")


class RunBase(Base):
    def setUp(self):
        super().setUp()
        self.home = self.root / "home"
        self.home.mkdir()
        self.crit_home = self.home / ".cc-crit" / "crit-home"
        self.calls = self.root / "calls.jsonl"
        fake = self.root / "fake"
        fake.mkdir()
        self.fake_sandbox = self.write_script(fake / "sandbox-exec",
                                              FAKE_SANDBOX.format(python=PYTHON, calls=str(self.calls)))
        self.fake_crit = self.write_script(fake / "crit", FAKE_CRIT.format(python=PYTHON, root=str(self.root)))
        self.fake_open = self.write_script(fake / "open", FAKE_OPEN.format(python=PYTHON, calls=str(self.calls)))
        self.profile = fake / "cc-crit.sb"
        self.profile.write_text("(version 1)\n", encoding="utf-8")
        self.set_mode("started")
        self.ports = free_ports(3)
        self.browser_clients = False
        self.healthy = True
        self.alive = None  # None なら、どの PID も生きているとみなす
        # 一覧に書く偽のディレクトリ（作るのは各テスト）と、一覧の設定ファイル（作るのは write_deny_config）。
        # 手元の Mac の本物の設定ファイルは、どのテストも読まない。
        self.other = self.home / "Dev" / "other-repo"
        self.deny_config = self.root / "etc" / "claude-crit" / "deny-read-dirs"
        self.api = FakeApi(self.calls)
        for name, value in (
            ("crit_api", self.api),
            ("POLL", 0.01),
            ("SANDBOX_EXEC", str(self.fake_sandbox)),
            ("CRIT", str(self.fake_crit)),
            ("OPEN", str(self.fake_open)),
            ("PROFILE", self.profile),
            ("PORTS", self.ports),
            ("real_home", lambda: self.home),
            ("crit_health", self.health),
            ("pid_alive", self.pid_alive),
            ("DENY_READ_CONFIG", self.deny_config),
            ("DENY_READ_CONFIG_OWNER", os.getuid()),
            ("DENY_READ_CONFIG_TOP", self.root),
            ("DENY_DIRS", ()),
        ):
            patcher = mock.patch.object(wrapper, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write_deny_config(self, text):
        self.deny_config.parent.mkdir(parents=True, exist_ok=True)
        for directory in (self.root / "etc", self.deny_config.parent):
            os.chmod(directory, 0o755)
        self.deny_config.write_text(text, encoding="utf-8")
        os.chmod(self.deny_config, 0o644)
        return self.deny_config

    def write_script(self, path, text):
        path.write_text(text, encoding="utf-8")
        os.chmod(path, 0o755)
        return path

    def set_mode(self, mode):
        (self.root / "mode").write_text(mode, encoding="utf-8")

    def health(self, port):
        return {"status": "ok", "browser_clients": self.browser_clients} if self.healthy else None

    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["cc-crit", *args]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                return wrapper.main()
            finally:
                self.stdout, self.stderr = out.getvalue(), err.getvalue()

    def recorded(self, tool):
        if not self.calls.exists():
            return []
        lines = self.calls.read_text(encoding="utf-8").splitlines()
        return [c for c in map(json.loads, lines) if c["tool"] == tool]

    def pid_alive(self, pid):
        if self.api.daemon is not None and pid == self.api.daemon.pid:
            return self.api.daemon.poll() is None
        return self.alive is None or pid in self.alive

    def flag(self, name, text=""):
        (self.root / name).write_text(text, encoding="utf-8")

    def start_daemon(self):
        """偽の daemon（sleep）を起動する。終わったかは、本物の PID で確かめる。"""
        self.api.daemon = subprocess.Popen(["/bin/sleep", "60"])
        self.addCleanup(self.api.daemon.wait)
        self.addCleanup(self.api.daemon.kill)
        self.flag("daemon-pid", str(self.api.daemon.pid))

    def review(self, files=("docs/plan.md",), comments=(), hold=True):
        if comments:
            if self.api.daemon is None:
                self.start_daemon()
            if hold:
                self.flag("hold")
        self.write_request({"files": list(files), "comments": list(comments)})
        return self.main("review")


class PlaceTests(RunBase):
    """事前コメントの場所を、crit の画面に出る範囲と照合する。"""

    def check(self, kind, *places):
        comments = [{"path": path, "line": line, "body": "SECRET"} for path, line in places]
        wrapper.check_places(self.ports[0], wrapper.wait_session(self.ports[0]), comments, kind)

    def refused(self, kind, *places):
        with self.assertRaises(wrapper.Denied) as cm:
            self.check(kind, *places)
        reason = cm.exception.reason
        self.assertNotIn("SECRET", reason)
        for path, _ in places:
            self.assertNotIn(path, reason)
        return reason

    def file(self, path, hunks=None, content=None, **changes):
        self.api.files.append({"path": path, "status": "modified", **changes})
        self.api.hunks[path] = hunks
        self.api.contents[path] = content

    def test_path_must_be_in_the_review(self):
        self.file("gone.md", hunks=[hunk(1, 3)], content="a\n", orphaned=True)
        for kind in ("files", "diff", "push"):
            for path in ("other.md", "gone.md"):
                for line in (1, None):
                    with self.subTest(kind=kind, path=path, line=line):
                        self.assertIn("comments[0]", self.refused(kind, (path, line)))

    def test_file_review_accepts_only_existing_lines(self):
        self.file("three.md", content="a\nb\nc\n")
        self.file("no-newline.md", content="a\nb\nc")
        self.file("separator.md", content="a\u2028b\r\nc\n")
        self.check("files", ("three.md", 1), ("three.md", 3), ("no-newline.md", 3), ("separator.md", 2))
        for place in (("three.md", 4), ("three.md", None), ("no-newline.md", 4), ("separator.md", 3)):
            with self.subTest(place=place):
                self.refused("files", place)
        self.assertIn("1 to 3", self.refused("files", ("three.md", 4)))

    def test_empty_file_accepts_only_a_file_comment(self):
        self.file("empty.md", content="")
        self.check("files", ("empty.md", None))
        self.refused("files", ("empty.md", 1))

    def test_diff_without_new_lines_accepts_only_a_file_comment(self):
        self.file("deleted.md", hunks=[hunk(1, 5)], status="deleted")
        self.file("renamed.md", hunks=[], status="renamed")
        self.file("null.md", hunks=None, status="renamed")
        self.file("emptied.md", hunks=[hunk(0, 0)])
        for kind in ("diff", "push"):
            for path in ("deleted.md", "renamed.md", "null.md", "emptied.md"):
                with self.subTest(kind=kind, path=path):
                    self.check(kind, (path, None))
                    self.refused(kind, (path, 1))

    def test_diff_accepts_lines_between_the_first_and_the_last_hunk(self):
        # 画面の範囲の外の行は、ファイルの先頭に出てしまう。間に、削除だけの hunk（NewCount が 0）を挟む。
        self.file("a.md", hunks=[hunk(17, 7), hunk(2, 0), hunk(42, 6)])
        for kind in ("diff", "push"):
            with self.subTest(kind=kind):
                self.check(kind, ("a.md", 17), ("a.md", 30), ("a.md", 47))
                for line in (16, 48, 2, None):
                    self.assertIn("17 to 47", self.refused(kind, ("a.md", line)))

    def test_push_listing_accepts_a_file_comment(self):
        listing = wrapper.LISTING_PATH
        self.file(listing, hunks=[hunk(1, 9)], status="added")
        self.check("push", (listing, None), (listing, 1), (listing, 9))
        self.refused("push", (listing, 10))
        self.refused("diff", (listing, None))

    def test_reason_has_the_index_and_no_values(self):
        self.file("a.md", hunks=[hunk(17, 7)])
        reason = self.refused("diff", ("a.md", 17), ("a.md", 3))
        self.assertIn("comments[1]", reason)
        self.assertIn("17 to 23", reason)

    def test_all_places_are_checked_before_the_result(self):
        self.file("a.md", hunks=[hunk(1, 9)])
        self.assertIn("comments[9]", self.refused("diff", *[("a.md", i) for i in range(1, 10)], ("a.md", 10)))

    def test_unexpected_answers_become_failures(self):
        port = self.ports[0]
        for hunks in ("x", [1], [{"NewStart": "1", "NewCount": 1}], [{"NewStart": 1}], {"a": 1}):
            self.api.files = [{"path": "a.md", "status": "modified"}]
            self.api.hunks["a.md"] = hunks
            with self.subTest(hunks=hunks), self.assertRaises(wrapper.Failed):
                self.check("diff", ("a.md", 1))
        self.api.contents["a.md"] = None
        with self.assertRaises(wrapper.Failed):
            self.check("files", ("a.md", 1))
        for files in (None, {}, ["a.md"], [{"path": 1}]):
            self.api.files = files
            with self.subTest(files=files), self.assertRaises(wrapper.Failed):
                self.check("files", ("a.md", 1))
        self.api.files = []
        for value in (None, "1", True):
            self.api.round = value
            with self.subTest(round=value), self.assertRaises(wrapper.Failed):
                wrapper.wait_session(port)


class WaitSessionTests(RunBase):
    def test_waits_until_crit_is_ready(self):
        self.api.loading = 2
        self.assertEqual(wrapper.wait_session(self.ports[0])["review_round"], 1)
        self.assertEqual(len(self.api.requests), 3)

    def test_waits_for_the_next_round(self):
        rounds = iter((1, 1, 2))
        with mock.patch.object(FakeApi, "round", property(lambda _: next(rounds), lambda *_: None), create=True):
            self.assertEqual(wrapper.wait_session(self.ports[0], after=1)["review_round"], 2)

    def test_gives_up_at_the_limit(self):
        with mock.patch.object(wrapper, "READY_TIMEOUT", 0.05), mock.patch.object(wrapper, "ROUND_TIMEOUT", 0.05):
            with self.assertRaises(wrapper.Failed):
                wrapper.wait_session(self.ports[0], after=1)
            self.api.loading = 10 ** 6
            with self.assertRaises(wrapper.Failed):
                wrapper.wait_session(self.ports[0])


class PreReviewCommentTests(RunBase):
    """事前コメントを投稿し、読み込まれたことを確かめてから、画面を開く。"""

    BODY = "【判断】A 案を推奨する"

    def setUp(self):
        super().setUp()
        for name, value in (("RECHECK", 0.01), ("LOAD_TIMEOUT", 0.1), ("ROUND_TIMEOUT", 0.1), ("STOP_TIMEOUT", 5)):
            patcher = mock.patch.object(wrapper, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def posts(self):
        return [c for c in self.recorded("crit") if c["argv"][:1] == ["comment"]]

    def listed(self, **changes):
        return {"path": "docs/plan.md", "body": self.BODY, "author": "Claude Code", "resolved": True, **changes}

    def finish_with(self, *comments):
        self.flag("finish.json", json.dumps(list(comments), ensure_ascii=False))

    def assertNotApproved(self, code=1):
        self.assertNotIn("approved: true", self.stdout)
        self.assertNotIn("The review was approved", self.stdout)
        self.assertNotIn("Traceback", self.stdout + self.stderr)
        self.assertNotIn("SECRET", self.stderr)
        self.assertTrue(self.stderr.startswith("DENIED: " if code == 2 else "FAILED: "), self.stderr)

    def assertClosed(self, code=1):
        """拒否か失敗で終わり、画面を開かず、自分の daemon を終了させた。"""
        self.assertNotApproved(code)
        self.assertEqual(self.recorded("open"), [])
        self.assertEqual(self.api.shutdowns(), [(self.ports[0], {"pid": str(self.api.daemon.pid)})])
        self.assertIsNotNone(self.api.daemon.poll())

    def connect(self, advance=True):
        """前のラウンドの daemon が動いている状態を作る。"""
        self.set_mode("connected")
        self.start_daemon()
        self.api.advance = advance
        registry = self.crit_home / ".crit" / "sessions"
        registry.mkdir(parents=True)
        (registry / "abcdefabcdef.json").write_text(json.dumps(
            {"pid": self.api.daemon.pid, "port": self.ports[0], "host": "127.0.0.1"}), encoding="utf-8")
        return registry

    def test_comments_are_posted_before_the_browser_opens(self):
        self.assertEqual(self.review(comments=[comment()]), 0, self.stderr)
        calls = [json.loads(line) for line in self.calls.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([c["argv"][0] if c["tool"] == "crit" else "open" for c in calls if c["tool"] != "sandbox-exec"],
                         ["--no-open", "comment", "open"])
        [post] = self.posts()
        self.assertEqual(post["argv"], ["comment", "--session", "abcdefabcdef", "--json", "--author", "Claude Code"])
        self.assertIn("PRE-REVIEW COMMENTS: added 1, already there 0\n", self.stdout)
        self.assertIn("approved: true\n", self.stdout)
        self.assertEqual(self.api.shutdowns(), [])

    def test_line_and_file_comments_have_the_crit_form(self):
        self.api.files.append({"path": "empty.md", "status": "modified"})
        self.api.contents["empty.md"] = ""
        self.assertEqual(self.review(comments=[comment(), comment(path="empty.md", line=None)]), 0, self.stderr)
        self.assertEqual(json.loads(self.posts()[0]["stdin"]), [
            {"path": "docs/plan.md", "line": 1, "body": self.BODY},
            {"path": "empty.md", "scope": "file", "body": self.BODY}])

    def test_no_comments_keeps_the_current_flow(self):
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(self.posts(), [])
        self.assertEqual(self.api.requests, [])
        self.assertNotIn("PRE-REVIEW", self.stdout)
        self.assertIn("approved: true\n", self.stdout)

    def test_kind_of_the_review_decides_the_places(self):
        # ブランチの差分では、ファイルにある行でも、画面の範囲の外なら拒否する。
        self.api.hunks["docs/plan.md"] = [hunk(5, 3)]
        self.assertEqual(self.review([], comments=[comment()]), 2)
        self.assertIn("5 to 7", self.stderr)

    def test_bad_place_posts_nothing(self):
        self.assertEqual(self.review(comments=[comment(), comment(line=9, body="SECRET")]), 2)
        self.assertIn("comments[1]", self.stderr)
        self.assertEqual(self.posts(), [])
        self.assertClosed(2)

    def test_post_failure_closes_the_review(self):
        self.flag("comment-fail")
        self.assertEqual(self.review(comments=[comment()]), 1)
        self.assertClosed()

    def test_post_timeout_closes_the_review(self):
        with mock.patch.object(wrapper, "send_comments", side_effect=subprocess.TimeoutExpired("SECRET", 60)):
            self.assertEqual(self.review(comments=[comment()]), 1)
        self.assertClosed()

    def test_unloaded_comment_closes_the_review(self):
        for name, mangle in (("missing", lambda item: None),
                             ("line", lambda item: {**item, "start_line": 2}),
                             ("author", lambda item: {**item, "author": "someone"}),
                             ("resolved", lambda item: {**item, "resolved": True})):
            with self.subTest(name):
                test = type(self)("setUp")
                test.setUp()
                try:
                    # 2 件のうち、1 件だけが読み込まれない。
                    test.api.mangle = lambda item, mangle=mangle: mangle(item) if "【重点】" in item["body"] else item
                    test.assertEqual(test.review(comments=[comment(), comment(kind="focus")]), 1)
                    test.assertClosed()
                finally:
                    test.doCleanups()

    def test_existing_comments_are_not_posted_again(self):
        self.api.files.append({"path": "other.md", "status": "modified"})
        self.api.contents["other.md"] = "a\n"
        self.connect()
        item = {"id": "c_1", "start_line": 7, "end_line": 7, "body": self.BODY, "author": "Claude Code"}
        self.api.comments = {
            "docs/plan.md": [{**item, "resolved": True}, {**item, "body": "【重点】投稿者", "author": "someone"}],
            "other.md": [{**item, "body": "【重点】ファイル"}]}
        requested = [comment(), comment(kind="risk"), comment(kind="focus", body="投稿者"),
                     comment(kind="focus", body="ファイル")]
        self.finish_with(self.listed(), self.listed(body="【リスク】A 案を推奨する"), self.listed(body="【重点】投稿者"),
                         self.listed(body="【重点】ファイル"))
        self.assertEqual(self.review(comments=requested), 0, self.stderr)
        self.assertEqual([i["body"] for i in json.loads(self.posts()[0]["stdin"])],
                         ["【リスク】A 案を推奨する", "【重点】投稿者", "【重点】ファイル"])
        self.assertIn("PRE-REVIEW COMMENTS: added 3, already there 1\n", self.stdout)

    def test_nothing_is_posted_when_every_comment_exists(self):
        self.connect()
        self.api.comments = {"docs/plan.md": [{"start_line": 1, "body": self.BODY, "author": "Claude Code"}]}
        self.finish_with(self.listed())
        self.assertEqual(self.review(comments=[comment()]), 0, self.stderr)
        self.assertEqual(self.posts(), [])

    def test_later_round_waits_for_the_new_round(self):
        self.connect(advance=False)
        # 接続の後、3 回目の読み取りで、ラウンドが進む。
        rounds = iter((1, 1, 1))
        with mock.patch.object(FakeApi, "round", property(lambda _: next(rounds, 2), lambda *_: None), create=True):
            self.assertEqual(self.review(comments=[comment()]), 0, self.stderr)
        self.assertEqual(len(self.posts()), 1)

    def test_review_held_by_another_client_is_left_running(self):
        self.connect(advance=False)
        self.assertEqual(self.review(comments=[comment()]), 1)
        self.assertNotApproved()
        self.assertEqual(self.posts(), [])
        self.assertEqual(self.api.shutdowns(), [])
        self.assertIsNone(self.api.daemon.poll())
        self.assertIn(str(self.ports[0]), self.stderr)

    def test_unknown_round_leaves_the_review_running(self):
        self.connect()
        with mock.patch.object(wrapper, "review_rounds", return_value={}):
            self.assertEqual(self.review(comments=[comment()]), 1)
        self.assertNotApproved()
        self.assertEqual((self.posts(), self.api.shutdowns()), ([], []))
        # スキルは、このときに開き直さない。同じ依頼をもう一度出しても、ラウンドは進まない。
        self.assertNotIn("retry", self.stderr)
        self.assertIn("left running", self.stderr)

    def test_lock_is_released_before_the_comments_are_posted(self):
        self.assertEqual(self.review(comments=[comment()]), 0, self.stderr)
        self.assertEqual((self.root / "lockcheck-comment").read_text(), "acquired")

    def test_early_finish_in_a_later_round_is_not_approval(self):
        self.connect()
        self.finish_with(self.listed(body="人間の返事", author="someone"))
        self.assertEqual(self.review(comments=[comment()], hold=False), 1)
        self.assertClosed()
        self.assertIn("finished before the comments were added", self.stderr)
        self.assertIn("人間の返事", self.stdout)

    def assertInterrupted(self, name, **review):
        """name の呼び出しの中で SIGTERM を受けても、承認とは出さず、人間の返事を出力に残す。"""
        def interrupted(*args):
            # 偽の crit が最後まで出すのを待ってから、中断する。
            deadline = time.monotonic() + 10
            while threads[0].is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            wrapper.on_sigterm(signal.SIGTERM, None)

        threads = []
        real = wrapper.ClientOutput.__init__

        def record(output, stream):
            real(output, stream)
            threads.append(output.thread)

        human = self.listed(body="人間の返事", author="someone")
        self.finish_with(self.listed(anchor="SECRET"), human)
        with mock.patch.object(wrapper.ClientOutput, "__init__", record), \
                mock.patch.object(wrapper, name, interrupted), self.assertRaises(SystemExit):
            self.review(comments=[comment()], **review)
        self.assertNotIn("approved: true", self.stdout)
        self.assertNotIn("The review was approved", self.stdout)
        self.assertEqual(self.stdout.count("人間の返事"), 1)
        self.assertNotIn("SECRET", self.stdout)

    def test_interruption_after_the_approval_keeps_the_replies(self):
        self.assertInterrupted("check_verdict")

    def test_interruption_while_posting_keeps_the_replies(self):
        self.assertInterrupted("send_comments", hold=False)

    def file_text(self, **changes):
        """crit が付ける、コメントの行の中身などを持つ Claude のコメント。"""
        return self.listed(id="c_1", start_line=1, end_line=1, anchor="SECRET", quote="SECRET", unknown="SECRET",
                           replies=[{"id": "rp_1", "body": "人間の返事", "author": "someone", "unknown": "SECRET"}],
                           **changes)

    def test_file_text_of_claude_comments_is_not_shown(self):
        # 人間が選んだ行の中身だけを返す。Claude が選んだ行の中身は返さない。
        human = self.listed(id="c_2", author="someone", body="直して", anchor="人間が選んだ行")
        for name, resolved, code in (("approved", True, 0), ("denied", False, 1)):
            with self.subTest(name):
                test = type(self)("setUp")
                test.setUp()
                try:
                    test.finish_with(self.file_text(resolved=resolved), human)
                    test.assertEqual(test.review(comments=[comment()]), code, test.stderr)
                    test.assertNotIn("SECRET", test.stdout + test.stderr)
                    lines = test.stdout.splitlines()
                    shown = json.loads(lines[lines.index("ALL COMMENTS (JSON):") + 1])
                    test.assertEqual(shown, [
                        {"id": "c_1", "path": "docs/plan.md", "start_line": 1, "end_line": 1, "body": self.BODY,
                         "author": "Claude Code", "resolved": resolved,
                         "replies": [{"id": "rp_1", "body": "人間の返事", "author": "someone"}]}, human])
                finally:
                    test.doCleanups()

    def test_file_text_is_not_shown_when_comments_are_left(self):
        header = "ALL COMMENTS (JSON):\n"
        left = json.dumps([self.file_text(resolved=False)], ensure_ascii=False) + "\n"
        # 見出しの行が 2 つあっても、どちらの一覧も書き換える。
        lines = wrapper.without_file_text(["approved: false\n", header, left, "text\n", header, left])
        self.assertNotIn("SECRET", "".join(lines))
        self.assertEqual([lines[i] for i in (0, 1, 3, 4)], ["approved: false\n", header, "text\n", header])
        self.assertEqual(json.loads(lines[2])[0]["replies"][0]["body"], "人間の返事")
        self.assertEqual(wrapper.without_file_text(lines), lines)

    def test_unreadable_list_is_not_shown(self):
        for listed in ("{}", '""', "null", '[{"anchor": "SECRET"', '{"anchor": "SECRET"}', '["SECRET"]', '"SECRET"',
                       '[{"author": "Claude Code", "replies": "SECRET"}]',
                       '[{"author": "Claude Code", "replies": ["SECRET"]}]', '["\\ud800SECRET"]',
                       '[{"author": "someone", "body": "\\ud800SECRET"}]', "[" * 100000 + "SECRET"):
            with self.subTest(listed=listed[:60]):
                lines = wrapper.without_file_text(self.approval(listed))
                self.assertNotIn("SECRET", "".join(lines))
                with self.assertRaises(wrapper.Failed):
                    wrapper.check_verdict(lines, [])

    def test_unreadable_output_is_not_a_normal_end(self):
        class Stream:
            def __iter__(self):
                yield "first\n"
                raise UnicodeDecodeError("utf-8", b"SECRET", 0, 1, "SECRET")

            def close(self):
                pass

        output = wrapper.ClientOutput(Stream())
        lines = iter(output)
        self.assertEqual(next(lines), "first\n")
        with self.assertRaises(wrapper.Failed) as cm:
            next(lines)
        self.assertNotIn("SECRET", cm.exception.reason)
        output.close()

    def test_failure_after_the_new_round_closes_the_review(self):
        self.connect()
        self.flag("comment-fail")
        self.assertEqual(self.review(comments=[comment()]), 1)
        self.assertClosed()

    def test_unverified_daemon_is_not_shut_down(self):
        self.healthy = False
        self.assertEqual(self.review(comments=[comment()]), 1)
        self.assertNotApproved()
        self.assertEqual((self.posts(), self.api.requests, self.recorded("open")), ([], [], []))

    def test_place_is_checked_again_in_a_later_round(self):
        self.connect()
        old, new = {"content": "# plan\n"}, {"content": "a\nb\nc\n"}
        real = self.api.__call__
        for answers, code, reads in (([old, new], 0, 2), ([old, old, new], 2, 2)):
            with self.subTest(code=code):
                answers = iter(answers)
                count = []

                def api(port, path, query=None, method="GET", timeout=None):
                    if path == "/api/file":
                        count.append(path)
                        return next(answers)
                    return real(port, path, query, method, timeout)

                with mock.patch.object(wrapper, "crit_api", api):
                    self.assertEqual(self.review(comments=[comment(line=3)]), code, self.stderr)
                self.assertEqual(len(count), reads)
                # 次の場合は、daemon が動いている状態から始める。
                (self.root / "finish").unlink(missing_ok=True)
                self.calls.unlink()
        self.assertEqual(len(self.api.shutdowns()), 1)

    def test_place_is_checked_once_in_the_first_round(self):
        self.assertEqual(self.review(comments=[comment(line=9)]), 2)
        self.assertEqual(sum(path == "/api/file" for _, _, path, _ in self.api.requests), 1)

    def test_finish_before_the_comments_is_not_approval(self):
        human = self.listed(body="人間の返事", author="someone")
        self.finish_with(human)
        self.assertEqual(self.review(comments=[comment()], hold=False), 1)
        self.assertClosed()
        self.assertIn("finished before the comments were added", self.stderr)
        self.assertIn("ALL COMMENTS (JSON):\n" + json.dumps([human], ensure_ascii=False) + "\n", self.stdout)

    def test_slow_client_after_early_approval(self):
        # crit が承認と出した後も、client は動き続けている。
        self.finish_with()
        self.flag("linger")
        self.assertEqual(self.review(comments=[comment()], hold=False), 1)
        self.assertClosed()

    def test_large_output_does_not_block_the_check(self):
        # パイプの大きさ（64 KiB）を超えても、出力を読み続ける。
        self.finish_with(self.listed(body="x" * 200 * 1024, author="someone"))
        self.assertEqual(self.review(comments=[comment()], hold=False), 1)
        self.assertNotApproved()
        self.assertIn("x" * 200 * 1024, self.stdout)

    def test_approval_needs_every_comment_resolved(self):
        for name, listed in (("missing", []), ("unresolved", [self.listed(resolved=False)]),
                             ("no key", [{k: v for k, v in self.listed().items() if k != "resolved"}]),
                             ("truthy", [self.listed(resolved="true")]),
                             ("author", [self.listed(author="someone")]), ("path", [self.listed(path="other.md")]),
                             ("body", [self.listed(body="A 案を推奨する")])):
            with self.subTest(name), self.assertRaises(wrapper.Failed):
                wrapper.check_verdict(self.approval(json.dumps(listed)), self.requested())
        wrapper.check_verdict(self.approval(json.dumps([self.listed()])), self.requested())

    def requested(self):
        return wrapper.parse_comments([comment()])

    def approval(self, listed):
        return ["approved: true\n", "The review was approved.\n", "\n", "ALL COMMENTS (JSON):\n", listed + "\n", "\n"]

    def test_unconfirmed_approval_is_not_shown(self):
        self.finish_with(self.listed(resolved=False))
        self.assertEqual(self.review(comments=[comment()]), 1)
        self.assertNotApproved()
        self.assertIn('"resolved": false', self.stdout)

    def test_approval_with_any_unresolved_comment_is_denied(self):
        self.finish_with(self.listed(resolved=False, author="someone"))
        self.start_daemon()
        self.assertEqual(self.review(), 1)
        self.assertNotApproved()
        self.assertEqual(len(self.api.shutdowns()), 1)

    def test_approval_without_the_comment_list_is_denied(self):
        for listed in ("not json", '{"a": 1}', "[1]", "null", ""):
            with self.subTest(listed=listed), self.assertRaises(wrapper.Failed):
                wrapper.check_verdict(self.approval(listed), [])
        for lines in (["approved: true\n"], ["approved: true\n", "ALL COMMENTS (JSON):\n"]):
            with self.subTest(lines=lines), self.assertRaises(wrapper.Failed):
                wrapper.check_verdict(lines, [])
        self.flag("no-header")
        self.start_daemon()
        self.assertEqual(self.review(), 1)
        self.assertNotApproved()

    def test_other_daemons_do_not_block_a_review(self):
        registry = self.connect()
        (registry / "abcdefabcdef.json").unlink()
        (registry / "111111111111.json").write_text(json.dumps(
            {"pid": self.api.daemon.pid, "port": self.ports[1], "host": "127.0.0.1"}), encoding="utf-8")
        self.set_mode("started")
        self.api.broken_ports = (self.ports[1],)
        self.assertEqual(self.review(comments=[comment()]), 0, self.stderr)
        self.assertIn(self.ports[1], [port for _, port, _, _ in self.api.requests])

    def test_reading_the_rounds_has_a_time_limit(self):
        registry = self.connect()
        self.assertEqual(wrapper.review_rounds(registry), {self.ports[0]: 1})
        # 応答しない daemon が前のポートにあっても、後ろのポートのラウンドを読む。全体は制限時間で打ち切る。
        (registry / "111111111111.json").write_text(json.dumps(
            {"pid": self.api.daemon.pid, "port": self.ports[1], "host": "127.0.0.1"}), encoding="utf-8")
        gate = threading.Event()
        self.addCleanup(gate.set)
        limits = []

        def api(port, path, query=None, method="GET", timeout=None):
            limits.append(timeout)
            if port == self.ports[0]:
                gate.wait(5)
                raise wrapper.Failed("no answer")
            return self.api(port, path, query, method, timeout)

        with mock.patch.object(wrapper, "ROUNDS_TIMEOUT", 0.3), mock.patch.object(wrapper, "crit_api", api):
            start = time.monotonic()
            self.assertEqual(wrapper.review_rounds(registry), {self.ports[1]: 1})
            self.assertLess(time.monotonic() - start, 3)
        self.assertEqual(limits, [0.3, 0.3])

    def test_session_pid_reads_only_the_named_session(self):
        registry = self.connect()
        pid, port = self.api.daemon.pid, self.ports[0]
        (registry / "000000000000.json").write_text(json.dumps({"pid": 1, "port": port, "host": "127.0.0.1"}))
        self.assertEqual(wrapper.session_pid(registry, "abcdefabcdef", port), pid)
        self.assertIsNone(wrapper.session_pid(registry, "abcdefabcdef", self.ports[1]))
        self.assertIsNone(wrapper.session_pid(registry, "222222222222", port))
        (registry / "abcdefabcdef.json").write_text('{"pid": true, "port": %d}' % port)
        self.assertIsNone(wrapper.session_pid(registry, "abcdefabcdef", port))

    def test_unexpected_errors_become_failures(self):
        for error in (OSError("SECRET"), subprocess.TimeoutExpired("SECRET", 60),
                      UnicodeDecodeError("utf-8", b"SECRET", 0, 1, "SECRET"), KeyError("SECRET")):
            with self.subTest(type(error).__name__), mock.patch.object(wrapper, "send_comments", side_effect=error):
                with self.assertRaises(wrapper.Failed) as cm:
                    wrapper.add_comments(self.ports[0], "abcdefabcdef", self.requested(), None, "files", self.repo,
                                         self.home, self.crit_home)
                self.assertNotIn("SECRET", cm.exception.reason)
        for answer in ([], {"docs/plan.md": 1}, {"docs/plan.md": [1]}):
            self.api.comments = answer
            with self.subTest(answer=answer), mock.patch.object(FakeApi, "posted", lambda _: {}), \
                    mock.patch.object(wrapper, "crit_api", lambda port, path, *args, answer=answer, **kw:
                                      answer if path == "/api/files/comments" else self.api(port, path, *args, **kw)):
                with self.assertRaises(wrapper.Failed):
                    wrapper.add_comments(self.ports[0], "abcdefabcdef", self.requested(), None, "files", self.repo,
                                         self.home, self.crit_home)

    def test_daemon_that_does_not_stop_is_reported(self):
        self.api.stubborn = True
        with mock.patch.object(wrapper, "STOP_TIMEOUT", 0.05):
            self.flag("shutdown")  # client だけは終わる。
            self.assertEqual(self.review(comments=[comment(line=9)]), 2)
        self.assertNotApproved(2)
        self.assertIn("comments[0]", self.stderr)
        self.assertIn(f"port {self.ports[0]} is still running", self.stderr)

    def test_shut_down_waits_while_crit_is_loading(self):
        self.start_daemon()
        port, pid = self.ports[0], self.api.daemon.pid
        self.api.broken_ports = (port,)
        timer = threading.Timer(0.05, lambda: setattr(self.api, "broken_ports", ()))
        timer.start()
        self.addCleanup(timer.join)
        self.assertTrue(wrapper.shut_down(port, pid))
        self.assertGreater(len(self.api.shutdowns()), 1)

    def test_shut_down_reports_a_refused_request(self):
        self.start_daemon()
        with mock.patch.object(wrapper, "STOP_TIMEOUT", 0.05), \
                mock.patch.object(FakeApi, "shut_down", side_effect=wrapper.Failed("status 409")):
            self.assertFalse(wrapper.shut_down(self.ports[0], self.api.daemon.pid))


class CritApiTests(unittest.TestCase):
    """本物の crit_api を、偽の HTTP の応答で動かす。

    localhost で待ち受けられない環境でも動かせるように、接続だけを socketpair に差し替える。
    """

    def setUp(self):
        self.answer = (200, b"{}")
        self.seen = []
        test = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                test.seen.append((self.command, self.path))
                status, body = test.answer
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                with contextlib.suppress(OSError):
                    self.wfile.write(body)

            do_POST = do_GET

            def log_message(self, *args):
                pass

        def serve(sock):
            with sock, contextlib.suppress(OSError):
                Handler(sock, ("127.0.0.1", 0), None)

        def connect(conn):
            self.assertEqual((conn.host, conn.port), ("127.0.0.1", self.port))
            self.limit = conn.timeout
            conn.sock, other = socket.socketpair()
            thread = threading.Thread(target=serve, args=(other,), daemon=True)
            thread.start()
            self.addCleanup(thread.join, 5)

        self.port = 47950
        patcher = mock.patch.object(wrapper.http.client.HTTPConnection, "connect", connect)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_query_is_encoded(self):
        self.answer = (200, json.dumps({"content": "日本語"}).encode())
        name = "docs/日本 語%#&.md"
        self.assertEqual(wrapper.crit_api(self.port, "/api/file", {"path": name}), {"content": "日本語"})
        [(method, target)] = self.seen
        self.assertEqual(method, "GET")
        path, _, query = target.partition("?")
        self.assertEqual(path, "/api/file")
        self.assertEqual(urllib.parse.parse_qs(query), {"path": [name]})

    def test_post_is_sent(self):
        wrapper.crit_api(self.port, "/api/shutdown", {"pid": "1"}, method="POST")
        self.assertEqual(self.seen, [("POST", "/api/shutdown?pid=1")])

    def test_time_limit_reaches_the_connection(self):
        for timeout, expected in ((None, wrapper.API_TIMEOUT), (2, 2)):
            with self.subTest(timeout=timeout):
                wrapper.crit_api(self.port, "/api/session", timeout=timeout)
                self.assertEqual(self.limit, expected)

    def test_loading_is_not_ready(self):
        self.answer = (503, b'{"status": "loading"}')
        with self.assertRaises(wrapper.NotReady):
            wrapper.crit_api(self.port, "/api/session")

    def test_errors_are_failures_without_the_content(self):
        with mock.patch.object(wrapper, "MAX_RESPONSE", 1000):
            for answer in ((404, b"SECRET"), (500, b"SECRET"), (409, b"SECRET"), (302, b"SECRET"), (200, b"SECRET"),
                           (200, b'"\xffSECRET"'), (200, b'"' + b"SECRET" * 200 + b'"'), (200, b"[" * 990)):
                with self.subTest(status=answer[0], size=len(answer[1])):
                    self.answer = answer
                    with self.assertRaises(wrapper.Failed) as cm:
                        wrapper.crit_api(self.port, "/api/session", {"scope": "SECRET"})
                    self.assertNotIsInstance(cm.exception, wrapper.NotReady)
                    self.assertNotIn("SECRET", cm.exception.reason)

    def test_no_server_is_a_failure(self):
        with mock.patch.object(wrapper.http.client.HTTPConnection, "connect", side_effect=ConnectionRefusedError), \
                self.assertRaises(wrapper.Failed):
            wrapper.crit_api(self.port, "/api/session")


class ReviewTests(RunBase):
    def test_crit_runs_in_the_profile_with_fixed_arguments(self):
        self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        crit_dir = self.crit_home / ".crit"
        port = self.ports[0]
        self.assertEqual(call["argv"], [
            "-f", str(self.profile),
            "-D", f"HOME_REAL={self.home}",
            "-D", f"CRIT_HOME={self.crit_home}",
            "-D", f"PRIVATE_TMP={self.home / '.cc-crit' / 'tmp'}",
            str(self.fake_crit), "--no-open", "-p", str(port), "-o", str(crit_dir),
            str(self.repo / "docs" / "plan.md"),
        ])
        self.assertEqual(call["cwd"], str(self.repo))
        self.assertIn("approved: true", self.stdout)

    def test_runs_from_the_toplevel_when_called_in_a_subdirectory(self):
        os.chdir(self.repo / "docs")
        self.assertEqual(self.review(["plan.md"]), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        self.assertEqual(call["cwd"], str(self.repo))
        self.assertEqual(call["argv"][-1], str(self.repo / "docs" / "plan.md"))

    def test_no_files_means_the_branch_diff(self):
        self.assertEqual(self.review([]), 0, self.stderr)
        [call] = self.recorded("crit")
        self.assertEqual(call["argv"][-2:], ["-o", str(self.crit_home / ".crit")])

    def test_environment_is_an_allowlist(self):
        leaked = {"GH_TOKEN": "x", "GITHUB_TOKEN": "x", "CRIT_HOST": "0.0.0.0", "CRIT_PUBLIC_URL": "http://x",
                  "GIT_DIR": "/tmp/x", "SSH_AUTH_SOCK": "/tmp/agent", "OPENAI_API_KEY": "x"}
        with mock.patch.dict(os.environ, leaked):
            self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        env = call["env"]
        for name in leaked:
            self.assertNotIn(name, env)
        self.assertEqual(env["HOME"], str(self.crit_home))
        self.assertEqual(env["TMPDIR"], f"{self.home / '.cc-crit' / 'tmp'}/")
        self.assertEqual(env["PATH"], "/opt/homebrew/bin:/usr/bin:/bin")
        for name, value in (("GIT_CONFIG_GLOBAL", "/dev/null"), ("GIT_CONFIG_NOSYSTEM", "1"),
                            ("GIT_CONFIG_COUNT", "2"),
                            ("GIT_CONFIG_KEY_0", "core.fsmonitor"), ("GIT_CONFIG_VALUE_0", "false"),
                            ("GIT_CONFIG_KEY_1", "core.hooksPath"), ("GIT_CONFIG_VALUE_1", "/dev/null"),
                            ("CRIT_NO_UPDATE_CHECK", "1"), ("CRIT_NO_INTEGRATION_CHECK", "1"),
                            # crit はパスを git diff … -- <パス> で渡す。glob や「:」の magic として読ませない。
                            ("GIT_LITERAL_PATHSPECS", "1")):
            self.assertEqual(env.get(name), value, name)
        allowed = {"HOME", "USER", "LOGNAME", "PATH", "LANG", "TMPDIR", "CRIT_NO_UPDATE_CHECK",
                   "CRIT_NO_INTEGRATION_CHECK", "GIT_LITERAL_PATHSPECS", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM",
                   "GIT_CONFIG_COUNT",
                   "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0", "GIT_CONFIG_KEY_1", "GIT_CONFIG_VALUE_1",
                   "__CF_USER_TEXT_ENCODING"}
        self.assertEqual(set(env) - allowed, set())

    def test_config_pins_the_host_and_ignores_project_hooks(self):
        self.assertEqual(self.review(), 0, self.stderr)
        config = json.loads((self.crit_home / ".crit.config.json").read_text(encoding="utf-8"))
        key = "sha256:" + hashlib.sha256(str(self.repo).encode("utf-8")).hexdigest()
        self.assertEqual(wrapper.repo_root_hash(self.repo), key)
        self.assertEqual(config["host"], "127.0.0.1")
        self.assertTrue(config["no_update_check"])
        self.assertTrue(config["no_integration_check"])
        self.assertEqual(config["trusted_project_prompts"], {key: {"mode": "defaults"}})

    def test_config_replaces_the_finish_prompt(self):
        # crit の既定の案内（crit comment で返信し、crit --session で次のラウンド）は、この環境では実行できない。
        self.assertEqual(self.review(), 0, self.stderr)
        prompt = self.config()["prompts"]["on_finish_unresolved"]
        self.assertTrue(prompt.startswith("inline:"))
        self.assertIn("{{.session_key}}", prompt)
        self.assertIn("/usr/local/libexec/claude-crit/cc-crit reply", prompt)
        self.assertIn("/usr/local/libexec/claude-crit/cc-crit review", prompt)
        self.assertNotIn("crit comment", prompt)
        self.assertNotIn("crit --session", prompt)

    def finish_prompts(self):
        self.assertEqual(self.review(), 0, self.stderr)
        prompts = self.config()["prompts"]
        self.assertEqual(set(prompts), {"on_finish_unresolved", "on_finish_approved"})
        return prompts.items()

    def test_both_finish_prompts_list_all_comments(self):
        for name, prompt in self.finish_prompts():
            with self.subTest(name=name):
                self.assertTrue(prompt.startswith("inline:"))
                lines = prompt.splitlines()
                self.assertEqual(lines.count("ALL COMMENTS (JSON):"), 1)
                self.assertEqual(wrapper.COMMENTS_HEADER, "ALL COMMENTS (JSON):")
                self.assertEqual(lines[lines.index(wrapper.COMMENTS_HEADER) + 1],
                                 "{{if .comments_json}}{{.comments_json}}{{else}}[]{{end}}")
                self.assertNotIn("comments_unresolved_json", prompt)

    def test_finish_prompts_have_no_verdict_line(self):
        # 承認かどうかは、crit が出すこの行で決める。案内文の行と取り違えさせない。
        for name, prompt in self.finish_prompts():
            with self.subTest(name=name):
                self.assertFalse({"approved: true", "approved: false"} & {line.strip() for line in prompt.splitlines()})

    def config(self):
        return json.loads((self.crit_home / ".crit.config.json").read_text(encoding="utf-8"))

    def make_home(self):
        (self.crit_home / ".crit").mkdir(parents=True)
        (self.home / ".cc-crit" / "tmp").mkdir()

    def test_trust_of_other_repositories_is_kept(self):
        other = self.root / "other"
        (other / ".git").mkdir(parents=True)
        (other / "notes.md").write_text("notes\n", encoding="utf-8")
        self.assertEqual(self.review(), 0, self.stderr)
        os.chdir(other)
        self.assertEqual(self.review(["notes.md"]), 0, self.stderr)
        self.assertEqual(self.config()["trusted_project_prompts"], {
            wrapper.repo_root_hash(self.repo): {"mode": "defaults"},
            wrapper.repo_root_hash(other): {"mode": "defaults"},
        })

    def test_only_fixed_keys_and_defaults_trust_survive(self):
        self.make_home()
        (self.crit_home / ".crit.config.json").write_text(json.dumps({
            "agent_cmd": "touch /tmp/pwned",
            "open_cmd": "/tmp/evil",
            "trusted_project_prompts": {"sha256:always": {"mode": "always"},
                                        "sha256:kept": {"mode": "defaults"}},
        }), encoding="utf-8")
        self.assertEqual(self.review(), 0, self.stderr)
        config = self.config()
        self.assertNotIn("agent_cmd", config)
        self.assertNotIn("open_cmd", config)
        self.assertEqual(config["trusted_project_prompts"], {
            "sha256:kept": {"mode": "defaults"},
            wrapper.repo_root_hash(self.repo): {"mode": "defaults"},
        })

    def test_hard_linked_config_is_denied(self):
        self.make_home()
        victim = self.root / "victim"
        victim.write_text("keep", encoding="utf-8")
        os.link(victim, self.crit_home / ".crit.config.json")
        self.assertEqual(self.review(), 2)
        self.assertEqual(victim.read_text(encoding="utf-8"), "keep")
        self.assertEqual(self.recorded("crit"), [])

    def test_config_is_replaced_not_rewritten_in_place(self):
        # 書き換えの途中を crit に読ませないように、一時ファイルを rename で置き換える。
        self.make_home()
        path = self.crit_home / ".crit.config.json"
        path.write_text("{}", encoding="utf-8")
        before = os.stat(path).st_ino
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertNotEqual(os.stat(path).st_ino, before)
        self.assertEqual([p.name for p in self.crit_home.iterdir() if p.name.startswith(".crit.config.json.")], [])

    def test_broken_config_is_rewritten(self):
        self.make_home()
        (self.crit_home / ".crit.config.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(self.config()["host"], "127.0.0.1")

    def test_config_symlink_is_denied(self):
        victim = self.root / "victim"
        victim.write_text("keep", encoding="utf-8")
        (self.crit_home / ".crit").mkdir(parents=True)
        (self.home / ".cc-crit" / "tmp").mkdir()
        os.symlink(victim, self.crit_home / ".crit.config.json")
        self.assertEqual(self.review(), 2)
        self.assertEqual(victim.read_text(encoding="utf-8"), "keep")
        self.assertEqual(self.recorded("crit"), [])

    def test_symlinked_private_home_is_denied(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        os.symlink(elsewhere, self.home / ".cc-crit")
        self.assertEqual(self.review(), 2)
        self.assertEqual(self.recorded("crit"), [])
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_unwritable_home_fails_with_a_hint(self):
        os.chmod(self.home, 0o500)
        self.addCleanup(os.chmod, self.home, 0o700)
        self.assertEqual(self.review(), 1)
        self.assertIn("run cc-crit alone", self.stderr)
        self.assertEqual(self.recorded("crit"), [])


class CopyBase(RunBase):
    """push のレビューの、ハッシュを検証した写し。偽の sandbox-exec は git をそのまま動かす。"""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(wrapper, "GIT", shutil.which("git"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git("init", "-q", "-b", "feature/demo")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")
        (self.repo / "README.md").write_text("base\n", encoding="utf-8")
        self.git("add", "README.md")
        self.git("commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        (self.repo / "a.txt").write_text("hello\n", encoding="utf-8")
        self.git("add", "a.txt")
        self.git("commit", "-q", "-m", "add a")
        self.head = self.git("rev-parse", "HEAD")
        self.crit_home = wrapper.prepare_home(self.home)

    def git(self, *args):
        # 標準入力はつながない。hash-object --stdin などが、対話ターミナルで入力を待たないように。
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True).stdout.strip()

    def copy(self, head=None):
        return wrapper.make_copy(self.repo, "feature/demo", head or self.head, self.home, self.crit_home)

    def check(self, copy, base=None, head=None):
        wrapper.check_range(copy, base or self.base, head or self.head, self.home, self.crit_home)

    def leftovers(self):
        return sorted(p.name for p in wrapper.private_tmp(self.crit_home).iterdir())


class CopyTests(CopyBase):
    def test_copy_has_the_range_with_verified_objects(self):
        copy = self.copy()
        self.check(copy)
        self.assertEqual(copy.parent, wrapper.private_tmp(self.crit_home))
        for sha in (self.base, self.head):
            subprocess.run(["git", "-C", str(copy), "cat-file", "-e", sha + "^{commit}"], check=True)
        self.assertFalse((copy / ".git" / "objects" / "info" / "alternates").exists())
        self.assertFalse((copy / "a.txt").exists())
        self.assertEqual(self.leftovers(), [copy.name])

    def test_tampered_object_is_denied(self):
        # a.txt の blob のファイルを、別の中身の正しい形式の loose object に差し替える。
        blob = self.git("rev-parse", f"{self.head}:a.txt")
        scratch = self.root / "scratch"
        subprocess.run(["git", "init", "-q", str(scratch)], check=True)
        fake = subprocess.run(["git", "-C", str(scratch), "hash-object", "-w", "--stdin"], input="harmless\n",
                              capture_output=True, text=True, check=True).stdout.strip()
        target = self.repo / ".git" / "objects" / blob[:2] / blob[2:]
        os.chmod(target, 0o644)
        shutil.copyfile(scratch / ".git" / "objects" / fake[:2] / fake[2:], target)
        self.assertEqual(self.git("show", f"{self.head}:a.txt"), "harmless")
        self.assertDenied(self.copy)
        self.assertEqual(self.leftovers(), [])

    def test_moved_branch_is_denied(self):
        self.assertDenied(self.copy, self.base)
        self.assertEqual(self.leftovers(), [])

    def test_since_not_an_ancestor_is_denied(self):
        self.git("checkout", "-q", "-b", "side", self.base)
        self.git("commit", "-q", "--allow-empty", "-m", "side")
        side = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "feature/demo")
        copy = self.copy()
        with self.assertRaises(wrapper.Denied) as raised:
            self.check(copy, base=side)
        self.assertIn("ancestor", raised.exception.reason)

    def test_gitlink_in_the_range_is_denied(self):
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.base},vendor/sub")
        self.git("commit", "-q", "-m", "add a submodule")
        head = self.git("rev-parse", "HEAD")
        copy = self.copy(head)
        with self.assertRaises(wrapper.Denied) as raised:
            self.check(copy, head=head)
        self.assertIn("submodule", raised.exception.reason)

    def test_listing_path_in_the_range_is_denied(self):
        (self.repo / ".cc-crit-push").mkdir()
        (self.repo / ".cc-crit-push" / "PUSH.md").write_text("planted\n", encoding="utf-8")
        self.git("add", ".cc-crit-push/PUSH.md")
        self.git("commit", "-q", "-m", "plant")
        self.git("rm", "-q", "-r", ".cc-crit-push")
        self.git("commit", "-q", "-m", "remove")
        head = self.git("rev-parse", "HEAD")
        self.assertDenied(self.check, self.copy(head), self.base, head)

    def index_entry(self, line):
        subprocess.run(["git", "-C", str(self.repo), "update-index", "-z", "--index-info"], input=line, check=True)

    def test_listing_dir_with_other_case_or_width_is_denied(self):
        # 本物の一覧と並べて、似た名前のファイルを見せさせない。大文字・小文字と NFKC（全角など）だけの違いも拒否する。
        blob = self.git("hash-object", "-w", "--stdin", "--path", "x")
        fullwidth = "".join(chr(ord(ch) + 0xFEE0) for ch in wrapper.LISTING_DIR)
        # 英数字以外の違い（前後の空白、ゼロ幅の文字、別のハイフン、異体字セレクタ）も同じとみなす。
        variants = (" .cc-crit-push/PUSH.md", ".cc-crit-push /PUSH.md", ".cc-crit" + chr(0x200B) + "-push/PUSH.md",
                    ".cc" + chr(0x2010) + "crit" + chr(0x2010) + "push/PUSH.md", ".cc-crit-push" + chr(0xFE0F) + "/x")
        for name in (".CC-CRIT-PUSH/PUSH.md", ".Cc-Crit-Push", fullwidth + "/PUSH.md", *variants):
            with self.subTest(name=name):
                start = self.git("rev-parse", "HEAD")
                self.index_entry(f"100644 {blob}\t{name}\0".encode())
                self.git("commit", "-q", "-m", "plant")
                self.index_entry(f"0 {'0' * 40}\t{name}\0".encode())
                self.git("commit", "-q", "-m", "remove")
                head = self.git("rev-parse", "HEAD")
                with self.assertRaises(wrapper.Denied) as raised:
                    self.check(self.copy(head), base=start, head=head)
                self.assertIn("reserved", raised.exception.reason)
        # 直下でなければ、今のとおり通す。
        start = self.git("rev-parse", "HEAD")
        head = self.commit_file("docs/.cc-crit-push/x.txt", "nested\n")
        self.check(self.copy(head), base=start, head=head)

    def test_listing_dir_variant_kept_from_base_is_denied(self):
        # base にある別表記は範囲の差分に出ないが、一覧のコミットの木で本物と並ぶので、HEAD の直下の名前も調べる。
        start = self.commit_file(".CC-CRIT-PUSH/PUSH.md", "planted\n")
        head = self.commit_file("other.txt", "change\n")
        with self.assertRaises(wrapper.Denied) as raised:
            self.check(self.copy(head), base=start, head=head)
        self.assertIn("reserved", raised.exception.reason)

    def commit_file(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        self.git("--literal-pathspecs", "add", "--", name)
        self.git("commit", "-q", "-m", "add " + name)
        return self.git("rev-parse", "HEAD")

    def mktree(self, entries):
        return subprocess.run(["git", "-C", str(self.repo), "mktree"], input=entries.encode(), capture_output=True,
                              check=True).stdout.decode().strip()

    def test_empty_tree_in_the_range_is_denied(self):
        # 空の木（空のディレクトリ）は名前だけが公開され、画面にも一覧にも出ない。途中のコミットにだけあっても拒否する。
        empty = self.mktree("")
        nested = self.mktree(f"040000 tree {empty}\tinner\n")
        for name, tree in (("secret-dir", empty), ("outer", nested)):
            with self.subTest(name=name):
                start = self.git("rev-parse", "HEAD")
                root = self.mktree(self.git("ls-tree", "HEAD") + f"\n040000 tree {tree}\t{name}\n")
                self.git("update-ref", "refs/heads/feature/demo", self.git("commit-tree", root, "-p", "HEAD", "-m", "dir"))
                # index には空の木がないので、そのままコミットすると空の木を消したコミットになる。
                self.git("commit", "-q", "--allow-empty", "-m", "remove the empty tree")
                head = self.git("rev-parse", "HEAD")
                self.assertNotIn(name, self.git("ls-tree", "--name-only", head))
                with self.assertRaises(wrapper.Denied) as raised:
                    self.check(self.copy(head), base=start, head=head)
                self.assertIn("empty", raised.exception.reason)
        # 中身のあるディレクトリの追加は通す。
        start = self.git("rev-parse", "HEAD")
        head = self.commit_file("dir/sub/x.txt", "plain\n")
        self.check(self.copy(head), base=start, head=head)

    def test_binary_blob_in_the_range_is_denied(self):
        # 中身が画面に出ないので、NUL を含む blob は、途中のコミットにだけあっても、後ろの方に 1 つだけでも拒否する。
        for name, content in (("start.bin", b"\x00\x01binary"), ("late.txt", b"x" * 9000 + b"\x00")):
            with self.subTest(name=name):
                (self.repo / name).write_bytes(content)
                self.git("add", name)
                self.git("commit", "-q", "-m", "add " + name)
                self.git("rm", "-q", name)
                self.git("commit", "-q", "-m", "remove " + name)
                head = self.git("rev-parse", "HEAD")
                with self.assertRaises(wrapper.Denied) as raised:
                    self.check(self.copy(head), head=head)
                self.assertIn("binary", raised.exception.reason)

    def test_binary_already_in_base_through_a_merge_is_allowed(self):
        # base（GitHub にあるコミット）がすでに持つバイナリは、マージで取り込んでも新しく公開されないので通す。
        self.git("checkout", "-q", "-b", "main", self.base)
        (self.repo / "logo.png").write_bytes(b"\x89PNG\x00\x01")
        self.git("add", "logo.png")
        self.git("commit", "-q", "-m", "logo on main")
        main = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "feature/demo")
        self.git("merge", "-q", "--no-edit", "main")
        head = self.git("rev-parse", "HEAD")
        self.check(self.copy(head), base=main, head=head)

    def test_symlink_blob_with_nul_is_denied(self):
        blob = subprocess.run(["git", "-C", str(self.repo), "hash-object", "-w", "--stdin"], input=b"a\x00b",
                              capture_output=True, check=True).stdout.decode().strip()
        self.git("update-index", "--add", "--cacheinfo", f"120000,{blob},link")
        self.git("commit", "-q", "-m", "odd link")
        head = self.git("rev-parse", "HEAD")
        with self.assertRaises(wrapper.Denied) as raised:
            self.check(self.copy(head), head=head)
        self.assertIn("binary", raised.exception.reason)

    def test_path_with_an_extension_crit_hides_is_denied(self):
        # crit は拡張子だけで画面からファイルを外す（中身が NUL のないテキストでも）。Go の strings.ToLower と同じく、
        # İ（U+0130）は i になる。
        for name in ("notes.svg", "dir/DATA.BIN", ".pdf", "x.b" + chr(0x130) + "n"):
            with self.subTest(name=name):
                path = self.repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("plain text\n", encoding="utf-8")
                self.git("add", "--", name)
                self.git("commit", "-q", "-m", "add")
                head = self.git("rev-parse", "HEAD")
                with self.assertRaises(wrapper.Denied) as raised:
                    self.check(self.copy(head), head=head)
                self.assertIn("crit does not show", raised.exception.reason)
                self.git("rm", "-q", "--", name)
                self.git("commit", "-q", "-m", "remove")

    def test_file_name_crit_cannot_show_is_denied(self):
        # crit の画面で中身を取り損ねる名前。途中のコミットにだけあっても拒否する。ファイルシステムを通さずに木に入れる。
        blob = self.git("hash-object", "-w", "--stdin", "--path", "x")
        names = (b":(literal)notes.txt", b"note-\xff.txt", "café.txt".encode(), b"line\nbreak.txt")
        for name in names:
            with self.subTest(name=name):
                subprocess.run(["git", "-C", str(self.repo), "update-index", "-z", "--index-info"],
                               input=b"100644 " + blob.encode() + b"\t" + name + b"\0", check=True)
                self.git("commit", "-q", "-m", "add")
                subprocess.run(["git", "-C", str(self.repo), "update-index", "-z", "--index-info"],
                               input=b"0 " + ("0" * 40).encode() + b"\t" + name + b"\0", check=True)
                self.git("commit", "-q", "-m", "remove")
                head = self.git("rev-parse", "HEAD")
                with self.assertRaises(wrapper.Denied) as raised:
                    self.check(self.copy(head), head=head)
                self.assertIn("file names", raised.exception.reason)

    def test_unexpected_batch_check_output_is_denied(self):
        sha = "a" * 40
        for out in (b"", f"{'b' * 40} blob\n".encode(), f"{sha} blob\n{sha} blob\n".encode()):
            with self.subTest(out=out), \
                    mock.patch.object(wrapper, "profile_git", side_effect=[f"{sha}\n".encode(), out]):
                self.assertDenied(wrapper.new_blobs, self.repo, self.base, self.head, self.home, self.crit_home)

    def test_extension_only_in_base_or_deleted_is_allowed(self):
        # base がすでに持つものと、消すだけのものは、新しく公開されないので通す。
        (self.repo / "old.svg").write_text("<svg/>\n", encoding="utf-8")
        self.git("add", "old.svg")
        self.git("commit", "-q", "-m", "svg in base")
        base = self.git("rev-parse", "HEAD")
        self.git("rm", "-q", "old.svg")
        (self.repo / "svg.txt").write_text("not hidden\n", encoding="utf-8")
        self.git("add", "svg.txt")
        self.git("commit", "-q", "-m", "remove svg")
        head = self.git("rev-parse", "HEAD")
        self.check(self.copy(head), base=base, head=head)

    def test_unexpected_cat_file_output_is_denied(self):
        sha = "a" * 40
        bad = (f"{'b' * 40} blob 3\nabc\n", f"{sha} blob 4\nabc\n", f"{sha} blob x\nabc\n", f"{sha} blob 3abc",
               f"{sha} missing\n", f"{sha} blob -1\nabc\n")
        for out in bad:
            with self.subTest(out=out), mock.patch.object(wrapper, "profile_git", return_value=out.encode()):
                self.assertDenied(wrapper.batch_blobs, self.repo, [sha], self.home, self.crit_home)
        with mock.patch.object(wrapper, "profile_git", return_value=f"{sha} blob 3\nabc\n".encode()):
            self.assertEqual(wrapper.batch_blobs(self.repo, [sha], self.home, self.crit_home), [b"abc"])

    def test_path_that_looks_like_a_raw_header_is_a_path(self):
        name = ":000000 160000 x"
        (self.repo / name).write_text("odd name\n", encoding="utf-8")
        self.git("--literal-pathspecs", "add", "--", name)
        self.git("commit", "-q", "-m", "odd name")
        head = self.git("rev-parse", "HEAD")
        # 見出し（gitlink の追加）とは読まず、パスとして読む。そのうえで「:」で始まる名前として拒否する。
        with self.assertRaises(wrapper.Denied) as raised:
            self.check(self.copy(head), head=head)
        self.assertIn("file names", raised.exception.reason)
        raw = self.git("log", "--format=", "--raw", "-z", "--no-abbrev", "-1", head)
        self.assertEqual([entry[4] for entry in wrapper.raw_entries(raw.encode())], [name])

    def test_git_runs_in_the_profile(self):
        self.check(self.copy())
        calls = self.recorded("sandbox-exec")
        self.assertGreaterEqual(len(calls), 4)
        for call in calls:
            self.assertEqual(call["argv"][:2], ["-f", str(self.profile)])
            self.assertEqual(call["argv"][8], wrapper.GIT)
            self.assertEqual(call["env"]["HOME"], str(self.crit_home))

    def test_remove_copy_only_removes_copies(self):
        copy = self.copy()
        outside = self.root / "push-outside"
        outside.mkdir()
        self.assertDenied(wrapper.remove_copy, outside, self.crit_home)
        self.assertTrue(outside.exists())
        wrapper.remove_copy(copy, self.crit_home)
        self.assertEqual(self.leftovers(), [])


def escaped(cp):
    # バックスラッシュと u と 16 進 4 桁（一覧での見えない文字の書き方）。
    return chr(92) + "u%04x" % cp


class InvisibleTests(Base):
    def test_zero_width_space_is_found(self):
        self.assertEqual(wrapper.invisible_chars("a" + chr(0x200B) + "b"), [(1, 2, escaped(0x200B))])

    def test_bidi_override_is_found(self):
        self.assertEqual(wrapper.invisible_chars("x\nab" + chr(0x202E) + "c"), [(2, 3, escaped(0x202E))])

    def test_zwj_is_listed_but_not_denied(self):
        family = chr(0x1F468) + chr(0x200D) + chr(0x1F469)
        self.assertEqual(wrapper.invisible_chars(family), [(1, 2, escaped(0x200D))])
        pr_module, _ = wrapper.load_push_wrappers(BIN)
        pr = {"title": "feat: family", "body": family}
        self.assertEqual(wrapper.parse_push({"pr": pr}, pr_module), {"since": None, "pr": pr})
        self.assertEqual(wrapper.escape(family), chr(0x1F468) + escaped(0x200D) + chr(0x1F469))

    def test_tab_and_newline_are_not_listed(self):
        # CRLF の CR は改行の一部とみなす。単独の CR は挙げる。
        self.assertEqual(wrapper.invisible_chars("a\tb\nc d\r\ne"), [])
        self.assertEqual(wrapper.invisible_chars("a\rb"), [(1, 2, escaped(0x000D))])

    def test_hangul_filler_and_nbsp_are_found(self):
        self.assertEqual([c for _, _, c in wrapper.invisible_chars(chr(0x3164) + chr(0x00A0) + " ")],
                         [escaped(0x3164), escaped(0x00A0)])


def unescape(text):
    """一覧の表記を読み戻す。一覧の冒頭に書く読み方の規則を、そのまま書いたもの。

    バックスラッシュ 2 つは 1 つのバックスラッシュ、バックスラッシュと u・U・x は 16 進 4・8・2 桁の表記の始まり
    （x は UTF-8 として読めないバイト）、ほかのバックスラッシュはそのまま。
    """
    backslash, out, i = chr(92), [], 0
    while i < len(text):
        nxt = text[i + 1:i + 2]
        if text[i] != backslash or nxt not in ("u", "U", "x", backslash):
            out.append(text[i])
            i += 1
        elif nxt == backslash:
            out.append(backslash)
            i += 2
        else:
            width = {"u": 4, "U": 8, "x": 2}[nxt]
            digits = text[i + 2:i + 2 + width]
            if len(digits) != width or not all(ch in "0123456789abcdef" for ch in digits):
                raise ValueError(f"broken notation at {i}: {text!r}")
            code = int(digits, 16)
            # surrogateescape は、読めないバイト N を U+DC00 + N にする。
            out.append(chr(0xDC00 + code) if nxt == "x" else chr(code))
            i += 2 + width
    return "".join(out)


class EscapeTests(unittest.TestCase):
    """一覧の表記は一通りに読める（取り違えるペアがない）。"""

    # バックスラッシュ、表記の始まりの文字、16 進の文字、改行・タブ・CR、見えない文字、読めないバイト、BMP の外の文字。
    PIECES = ("a", chr(92), "u", "U", "x", "0", "f", "\n", "\t", "\r", chr(0x200B), chr(0xDCFF), chr(0xDCE9), " ",
              chr(0x1F468), chr(0xE0100))

    def test_every_notation_reads_back_to_the_original(self):
        pieces = self.PIECES
        for line in (False, True):
            for a in pieces:
                for b in pieces:
                    for c in pieces:
                        for d in pieces:
                            text = a + b + c + d
                            notation = wrapper.escape(text, line)
                            if unescape(notation) != text:
                                self.fail(f"{text!r} (line={line}) -> {notation!r}")

    def test_lookalike_strings_get_different_notation(self):
        backslash = chr(92)
        self.assertEqual(wrapper.escape("a\nb", True), "a" + escaped(0x000A) + "b")
        self.assertEqual(wrapper.escape("a" + backslash + "u000ab", True), "a" + backslash + escaped(0x000A) + "b")
        self.assertEqual(wrapper.escape(chr(0xDCFF)), backslash + "xff")
        self.assertEqual(wrapper.escape(backslash + "xff"), backslash * 2 + "xff")

    def test_backslash_before_other_text_stays_single(self):
        # 途中の変更のパッチ（シェルや正規表現）の見た目を変えない。
        backslash = chr(92)
        for text in (backslash + "d+", "a" + backslash + "n", backslash + ".", "end" + backslash):
            self.assertEqual(wrapper.escape(text), text)
        # 直後が表記になるときは 2 つ重ねる。
        self.assertEqual(wrapper.escape(backslash + chr(0x200B)), backslash * 2 + escaped(0x200B))

    def test_unreadable_bytes_are_listed_as_hex(self):
        self.assertEqual(wrapper.invisible_chars("caf" + chr(0xDCE9)), [(1, 4, chr(92) + "xe9")])

    def test_unassigned_default_ignorable_chars_are_found(self):
        # 未割り当てでも、既定で無視される範囲の文字は描画で何も出ない（Unicode の Default_Ignorable_Code_Point）。
        for cp in (0x2065, 0xFFF0, 0xE0000, 0xE0FFF):
            with self.subTest(cp=hex(cp)):
                self.assertEqual(wrapper.invisible_chars("a" + chr(cp)), [(1, 2, wrapper.escape_char(chr(cp)))])

    def test_notation_has_no_raw_cr_or_invisible_chars(self):
        # CR は CRLF の一部でも表記にする（描画で LF と区別するため）。1 行の値には改行とタブも残さない。
        pieces = self.PIECES
        for line in (False, True):
            for a in pieces:
                for b in pieces:
                    for c in pieces:
                        notation = wrapper.escape(a + b + c, line)
                        self.assertEqual(wrapper.invisible_chars(notation), [], repr(notation))
                        self.assertNotIn("\r", notation, repr(notation))
                        if line:
                            self.assertFalse(set(notation) & {"\n", "\t"}, repr(notation))


class NameStatusTests(unittest.TestCase):
    """git の --name-status -z の出力の解析。想定と違う形は拒否する。"""

    def test_renames_and_plain_changes_are_parsed(self):
        self.assertEqual(wrapper.name_status(b"R100\0a\0b\0M\0c\0D\0d\0T\0e\0"),
                         [("R", "a", "b"), ("M", "", "c"), ("D", "", "d"), ("T", "", "e")])
        self.assertEqual(wrapper.name_status(b""), [])

    def test_unexpected_output_is_denied(self):
        for raw in (b"M\0a", b"Z\0a\0", b"R100\0old\0", b"A\0\0", b"R\0a\0b\0", b"R1000\0a\0b\0", b"R101\0a\0b\0",
                    b"R999\0a\0b\0", b"A123\0x\0", b"\0"):
            with self.subTest(raw=raw):
                with self.assertRaises(wrapper.Denied):
                    wrapper.name_status(raw)


class ListingTests(CopyBase):
    """公開されるもの一覧と、表示のためだけのコミット。"""

    def setUp(self):
        super().setUp()
        self.decision = SimpleNamespace(slug="Example/Safe", branch="feature/demo")
        self.pr = {"title": "feat: demo", "body": "PR body line", "base": "main", "draft": False}

    def listing(self, head=None, pr=None, base=None):
        head = head or self.head
        copy = self.copy(head)
        self.addCleanup(wrapper.remove_copy, copy, self.crit_home)
        text = wrapper.listing_text(copy, base or self.base, head, self.decision, {"since": None, "pr": pr},
                                    self.home, self.crit_home)
        return copy, text

    def commit_file(self, name, content, message):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        self.git("--literal-pathspecs", "add", "--", name)
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_lists_destination_range_and_pr_text(self):
        _, text = self.listing(pr=self.pr)
        for expected in ("Example/Safe", "feature/demo", f"{self.base}..{self.head}", "feat: demo", "PR body line",
                         "add a", "push されない"):
            self.assertIn(expected, text)
        _, text = self.listing(pr=None)
        self.assertIn("PR の文面はない", text)

    def test_raw_commit_headers_are_listed(self):
        tree = self.git("rev-parse", f"{self.head}^{{tree}}")
        raw = (f"tree {tree}\nparent {self.head}\nauthor T <t@e> 0 +0000\ncommitter Other <o@e> 0 +0000\n"
               f"encoding ISO-8859-1\nx-extra hidden-header-value\n\nodd commit\n")
        sha = subprocess.run(["git", "-C", str(self.repo), "hash-object", "--literally", "-t", "commit", "-w", "--stdin"],
                             input=raw, capture_output=True, text=True, check=True).stdout.strip()
        self.git("update-ref", "refs/heads/feature/demo", sha)
        _, text = self.listing(head=sha)
        for expected in ("x-extra hidden-header-value", "encoding ISO-8859-1", "committer Other <o@e> 0 +0000"):
            self.assertIn(expected, text)

    def test_change_hidden_by_a_later_commit_is_listed(self):
        first = self.commit_file("tmp-note.txt", "TEMP-ONLY-LINE\n", "add note")
        self.commit_file("a.txt", "hello\nline-only-in-the-middle\n", "middle version")
        self.git("rm", "-q", "tmp-note.txt")
        self.commit_file("a.txt", "hello\nfinal\n", "final version")
        head = self.git("rev-parse", "HEAD")
        _, text = self.listing(head=head)
        hidden = text.split("## 累積の差分に出ない変更", 1)[1]
        self.assertIn("TEMP-ONLY-LINE", hidden)
        self.assertIn("line-only-in-the-middle", hidden)
        self.assertIn(first[:12], hidden)
        self.assertNotIn("+final", hidden)

    def test_mode_change_and_symlink_target_are_listed(self):
        (self.repo / "run.sh").write_text("echo hi\n", encoding="utf-8")
        os.chmod(self.repo / "run.sh", 0o755)
        os.symlink("README.md", self.repo / "link")
        self.git("add", "run.sh", "link")
        self.git("commit", "-q", "-m", "script and link")
        self.git("update-index", "--chmod=-x", "run.sh")
        self.git("commit", "-q", "-m", "not executable")
        head = self.git("rev-parse", "HEAD")
        _, text = self.listing(head=head)
        self.assertIn("` link ` -> ` README.md `", text)
        self.assertIn("100755", text)

    def test_invisible_characters_in_paths_messages_and_pr_are_listed(self):
        head = self.commit_file("a" + chr(0x200B) + ".txt", "see" + chr(0x2060) + "this\n",
                                "docs: zero" + chr(0x200B) + "width")
        pr = dict(self.pr, body="right" + chr(0x202E) + "left")
        _, text = self.listing(head=head, pr=pr)
        section = text.split("## 見えない文字", 1)[1]
        for cp in (0x200B, 0x2060, 0x202E):
            self.assertIn(escaped(cp), section)
        # 一覧の本文にも、見えない文字そのものは残さない。
        self.assertEqual(wrapper.invisible_chars(text), [])

    def test_listing_commit_adds_only_the_listing_file(self):
        copy, text = self.listing(pr=self.pr)
        listing = wrapper.add_listing_commit(copy, self.head, text, self.home, self.crit_home)

        def in_copy(*args):
            return subprocess.run(["git", "-C", str(copy), *args], check=True, capture_output=True,
                                  text=True).stdout.strip()

        self.assertEqual(in_copy("rev-parse", f"{listing}^"), self.head)
        self.assertEqual(in_copy("diff-tree", "-r", "--name-only", "--no-commit-id", self.head, listing),
                         wrapper.LISTING_PATH)
        self.assertEqual(in_copy("show", f"{listing}:{wrapper.LISTING_PATH}"), text.rstrip("\n"))
        self.assertIn("not pushed", in_copy("log", "-1", "--format=%s", listing))

    def test_listing_has_every_changed_path(self):
        # 画面のファイルの数と見比べられるように、累積で変わるパスをすべて状態つきで書く。
        (self.repo / "README.md").write_text("changed\n", encoding="utf-8")
        (self.repo / ".crit").mkdir()
        (self.repo / ".crit" / "notes.txt").write_text("plain\n", encoding="utf-8")
        self.git("add", "-f", "README.md", ".crit/notes.txt")
        self.git("rm", "-q", "a.txt")
        self.git("commit", "-q", "-m", "change")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        section = text.split("## 変わるファイル", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(section.splitlines()[0], "（2 件。画面に出るのは、この一覧を含めて 3 件）")
        for line in ("- 変更: ` README.md `", "- 追加: ` .crit/notes.txt `"):
            self.assertIn(line, section)
        self.assertNotIn("a.txt", section)  # base..HEAD で足して消したので、累積では変わらない

    def test_listing_is_markdown_with_values_in_code_spans(self):
        # 一覧は Markdown。外から入る 1 行の値はコードスパンに入れ、描画しても HTML のコメントやリンクで隠させない。
        self.assertEqual(wrapper.LISTING_PATH, ".cc-crit-push/PUSH.md")
        self.assertEqual(wrapper.code_span("x"), "` x `")
        self.assertEqual(wrapper.code_span("a`b``c"), "``` a`b``c ```")
        title = "feat: x <!-- hidden --> [a](http://e) `b`"
        _, text = self.listing(pr=dict(self.pr, title=title))
        self.assertIn("- タイトル: `` " + title + " ``", text)
        self.assertIn("- ブランチ: ` feature/demo `", text)

    def test_newline_in_symlink_target_stays_on_one_line(self):
        os.symlink("README.md\n## 見えない文字\nなし。", self.repo / "link")
        self.git("add", "link")
        self.git("commit", "-q", "-m", "link")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        # 差し込もうとした見出しは、行として独立しない（同じ行の中に、改行を書き換えた形で残る）。
        self.assertEqual(text.splitlines().count("## 見えない文字"), 1)
        self.assertIn("README.md" + escaped(0x000A) + "## ", text)

    def test_new_executable_file_is_listed(self):
        (self.repo / "run2.sh").write_text("echo hi\n", encoding="utf-8")
        os.chmod(self.repo / "run2.sh", 0o755)
        self.git("add", "run2.sh")
        self.git("commit", "-q", "-m", "new script")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        section = text.split("## mode の変化と symlink の先", 1)[1].split("## ", 1)[0]
        self.assertIn("run2.sh", section)
        self.assertIn("100755", section)

    def test_invalid_utf8_in_a_file_is_listed(self):
        # 最後の版のファイルの、UTF-8 として読めないバイトも、場所を一覧に出す。
        (self.repo / "latin.txt").write_bytes(b"caf\xe9\n")
        self.git("add", "latin.txt")
        self.git("commit", "-q", "-m", "latin")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        self.assertIn("` ファイル latin.txt `: 1 行 4 列 " + chr(92) + "xe9", text)

    def raw_commit(self, raw):
        """生のテキストのコミットを作り、ブランチを進める。"""
        sha = subprocess.run(["git", "-C", str(self.repo), "hash-object", "--literally", "-t", "commit", "-w", "--stdin"],
                             input=raw, capture_output=True, check=True).stdout.decode().strip()
        self.git("update-ref", "refs/heads/feature/demo", sha)
        return sha

    def test_invalid_utf8_in_a_commit_message_is_shown_as_bytes(self):
        tree = self.git("rev-parse", f"{self.head}^{{tree}}")
        sha = self.raw_commit(b"tree " + tree.encode() + b"\nparent " + self.head.encode() +
                              b"\nauthor T <t@e> 0 +0000\ncommitter T <t@e> 0 +0000\nencoding ISO-8859-1\n\nlatin \xe9\xff\n")
        _, text = self.listing(head=sha)
        self.assertIn("latin " + chr(92) + "xe9" + chr(92) + "xff", text)
        # 読めないバイトの場所も、見えない文字の節に出す。
        section = text.split("## 見えない文字", 1)[1]
        self.assertIn(f"` コミット {sha[:12]} `: 7 行 7 列 " + chr(92) + "xe9", section)

    def section(self, text, heading):
        return text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]

    def test_listing_explains_the_notation(self):
        _, text = self.listing()
        intro = text.split("## 送り先", 1)[0]
        for piece in (chr(92) + "uXXXX", chr(92) + "xNN", chr(92) * 2):
            self.assertIn(piece, intro)
        # 書き方だけでなく、読み方の規則も冒頭に書く。CRLF の CR を見えない文字の節に挙げないことも書く。
        self.assertIn("読み方: `" + chr(92) * 2 + "` は 1 つのバックスラッシュ", intro)
        self.assertIn("ほかのバックスラッシュはそのまま", intro)
        self.assertIn("CRLF の CR は挙げない", intro)

    def test_lookalike_symlink_targets_are_distinguished(self):
        # 実際の改行と、文字列の「バックスラッシュ u000a」を、一覧で別の表記にする。
        backslash = chr(92)
        os.symlink("a\nb", self.repo / "real")
        os.symlink("a" + backslash + "u000ab", self.repo / "text")
        self.git("add", "real", "text")
        self.git("commit", "-q", "-m", "links")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        self.assertIn("- symlink: ` real ` -> ` a" + escaped(0x000A) + "b `", text)
        self.assertIn("- symlink: ` text ` -> ` a" + backslash + escaped(0x000A) + "b `", text)

    def test_trailing_newlines_are_counted(self):
        # 囲みは末尾の改行を落とすので、PR の本文とコミットの生のテキストには数を書く。CR は表記になるので、
        # 数えるのは最後の表記の後の LF だけ。
        for body, count in (("body", 0), ("body\n", 1), ("body\n\n\n", 3), ("body\r\n\r\n", 1)):
            with self.subTest(body=body):
                _, text = self.listing(pr=dict(self.pr, body=body))
                self.assertIn(f"末尾の LF: {count} 個", text.split("本文:", 1)[1].split("\n## ", 1)[0])
        tree = self.git("rev-parse", f"{self.head}^{{tree}}")
        sha = self.raw_commit(b"tree " + tree.encode() + b"\nparent " + self.head.encode() +
                              b"\nauthor T <t@e> 0 +0000\ncommitter T <t@e> 0 +0000\n\nno newline at the end")
        _, text = self.listing(head=sha)
        self.assertIn("末尾の LF: 0 個", text.split(f"### {sha}", 1)[1].split("\n### ", 1)[0])
        self.assertIn("末尾の LF: 1 個", text.split(f"### {self.head}", 1)[1].split("\n### ", 1)[0])

    def test_deletion_restored_later_is_listed(self):
        # 消して次のコミットで戻したファイルの削除は、累積の差分に出ないので、一覧に 1 行で出す。
        self.git("rm", "-q", "README.md")
        self.git("commit", "-q", "-m", "remove readme")
        removed = self.git("rev-parse", "HEAD")
        head = self.commit_file("README.md", "base\n", "restore readme")
        _, text = self.listing(head=head)
        hidden = self.section(text, "累積の差分に出ない変更")
        self.assertIn(f"### {removed[:12]} ` README.md `\n\nこのコミットで削除した。", hidden)

    def test_deletion_kept_in_head_is_not_repeated(self):
        self.git("rm", "-q", "README.md")
        self.git("commit", "-q", "-m", "remove readme")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        self.assertNotIn("README.md", self.section(text, "累積の差分に出ない変更"))
        self.assertIn("- 削除: ` README.md `", self.section(text, "変わるファイル"))

    def test_change_on_a_merged_side_branch_is_listed(self):
        # マージで捨てた側の変更は、その側のコミットの変更として出る（ほかの親との差分は出さない。plan の D1）。
        self.git("checkout", "-q", "-b", "side")
        side = self.commit_file("a.txt", "hello\nSIDE-ONLY-LINE\n", "side change")
        self.git("checkout", "-q", "feature/demo")
        self.commit_file("README.md", "feature\n", "feature change")
        self.git("merge", "-q", "-s", "ours", "--no-edit", "side")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        hidden = self.section(text, "累積の差分に出ない変更")
        self.assertIn(f"### {side[:12]} ` a.txt `", hidden)
        self.assertIn("+SIDE-ONLY-LINE", hidden)
        self.assertIn("最初の親", hidden)

    def test_rename_is_one_file_and_the_screen_count_is_listed(self):
        # crit と同じく名前の変更を 1 件に数え、拡張子で画面から外れる削除に印を付けて、画面の件数から外す。
        (self.repo / "logo.png").write_text("png-like text\n", encoding="utf-8")
        self.git("add", "logo.png")
        self.git("commit", "-q", "-m", "logo")
        base = self.git("rev-parse", "HEAD")
        self.git("mv", "a.txt", "b.txt")
        self.git("rm", "-q", "logo.png")
        self.git("commit", "-q", "-m", "rename and remove")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"), base=base)
        changed = self.section(text, "変わるファイル")
        self.assertEqual(changed.splitlines()[0], "（2 件。画面に出るのは、この一覧を含めて 2 件）")
        self.assertIn("- 名前の変更: ` a.txt ` -> ` b.txt `", changed)
        self.assertIn("- 削除（画面に出ない）: ` logo.png `", changed)

    def test_screen_count_includes_the_listing_file(self):
        _, text = self.listing()
        self.assertEqual(self.section(text, "変わるファイル").splitlines()[0], "（1 件。画面に出るのは、この一覧を含めて 2 件）")

    def test_file_list_that_disagrees_with_the_cumulative_diff_is_denied(self):
        # 名前の変更を数える出力が、名前の変更なしの累積の差分とパスで合わなければ、件数を書かずに拒否する。
        with mock.patch.object(wrapper, "name_status", return_value=[]), self.assertRaises(wrapper.Denied):
            self.listing()

    def test_lf_and_crlf_are_distinguished(self):
        # CR は CRLF の一部でも表記にする。描画しても LF と CRLF を取り違えない。
        _, lf = self.listing(pr=dict(self.pr, body="demo\n"))
        _, crlf = self.listing(pr=dict(self.pr, body="demo\r\n"))
        def body(text):
            return text.split("本文:", 1)[1].split("\n## ", 1)[0]

        self.assertNotEqual(body(lf), body(crlf))
        self.assertIn("demo" + escaped(0x000D) + "\n```", body(crlf))

    def blob(self, content):
        return subprocess.run(["git", "-C", str(self.repo), "hash-object", "-w", "--stdin"], input=content,
                              capture_output=True, check=True).stdout.decode().strip()

    def commit_blob(self, path, content, message):
        """フィルターを通さずに、中身そのままのファイルをコミットする。"""
        self.git("update-index", "--add", "--cacheinfo", f"100644,{self.blob(content)},{path}")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_cr_at_the_end_of_an_intermediate_patch_is_shown(self):
        added = self.commit_blob("t.txt", b"secret\r\n", "crlf file")
        self.git("update-index", "--force-remove", "t.txt")
        self.git("commit", "-q", "-m", "remove")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        hidden = self.section(text, "累積の差分に出ない変更")
        self.assertIn(f"### {added[:12]} ` t.txt `", hidden)
        self.assertIn("+secret" + escaped(0x000D) + "\n```", hidden)

    def test_invalid_utf8_in_an_intermediate_patch_is_shown_as_bytes(self):
        middle = self.commit_blob("latin.txt", b"caf\xe9\n", "latin")
        head = self.commit_file("latin.txt", "cafe\n", "ascii")
        _, text = self.listing(head=head)
        self.assertIn("+caf" + chr(92) + "xe9", self.section(text, "累積の差分に出ない変更"))
        self.assertIn(f"` 途中の変更 {middle[:12]} latin.txt `", self.section(text, "見えない文字"))

    def test_new_text_behind_a_binary_patch_is_shown(self):
        # base のバイナリを途中でテキストにして戻すと、git のパッチは Binary files の行だけになる。新しい版の中身を出す。
        base = self.commit_blob("data.txt", b"\0base\n", "binary in base")
        middle = self.commit_blob("data.txt", b"only-maintainer-note\n", "text in the middle")
        head = self.commit_blob("data.txt", b"\0base\n", "binary again")
        _, text = self.listing(head=head, base=base)
        hidden = self.section(text, "累積の差分に出ない変更")
        self.assertIn(f"### {middle[:12]} ` data.txt `", hidden)
        self.assertIn("only-maintainer-note", hidden)

    def test_final_text_behind_a_binary_diff_is_shown(self):
        # base のバイナリを最終版でテキストにすると、crit の画面の差分は Binary files の行だけになる。中身を一覧に出す。
        base = self.commit_blob("data.txt", b"\0base\n", "binary in base")
        head = self.commit_blob("data.txt", b"release-notes\n", "text now")
        _, text = self.listing(head=head, base=base)
        self.assertIn("` data.txt `", self.section(text, "画面の差分に出ない最終版の中身"))
        self.assertIn("release-notes", self.section(text, "画面の差分に出ない最終版の中身"))
        self.assertIn("なし（途中のコミットにだけある変更はない）", self.section(text, "累積の差分に出ない変更"))

    def test_binary_marker_of_another_path_is_not_attributed(self):
        # パッチの別の区画（ディレクトリ d の下の d/f の削除）がバイナリでも、ファイル d の版をバイナリの裏の中身とは書かない。
        base = self.commit_blob("d/f", b"\0base\n", "binary under d")
        self.git("update-index", "--force-remove", "d/f")
        self.commit_blob("d", b"ordinary\n", "d becomes a file")
        self.git("update-index", "--force-remove", "d")
        head = self.commit_blob("d/f", b"\0base\n", "d is a directory again")
        _, text = self.listing(head=head, base=base)
        hidden = self.section(text, "累積の差分に出ない変更")
        self.assertIn("+ordinary", hidden)
        self.assertNotIn("新しい版の中身", hidden)

    def test_patch_paths_are_not_quoted_by_git(self):
        # git は ASCII でないパスを 8 進数で引用する。一覧の表記の規則だけで読めるように、引用させない。
        self.commit_file("é.txt", "one\n", "add")
        head = self.commit_file("é.txt", "two\n", "change")
        self.commit_file("é.txt", "three\n", "final")
        _, text = self.listing(head=self.git("rev-parse", "HEAD"))
        hidden = self.section(text, "累積の差分に出ない変更")
        self.assertIn(f"### {head[:12]} ` é.txt `", hidden)
        self.assertIn("diff --git a/é.txt b/é.txt", hidden)
        self.assertNotIn(chr(92) + "303", hidden)

    def test_duplicate_file_list_entries_are_denied(self):
        # 名前の変更を数える出力は、累積の差分のパスと、重複も含めて同じ数でなければならない。
        with mock.patch.object(wrapper, "name_status", return_value=[("A", "", "a.txt"), ("A", "", "a.txt")]), \
                self.assertRaises(wrapper.Denied):
            self.listing()

    def test_listing_paired_as_a_rename_is_denied(self):
        # 一覧のファイルが、範囲で消したファイルの名前の変更の相手に組まれると、画面の件数が一覧と合わない。
        # 先に、普通の一覧が通ることを確かめる（ブランチを進める前に）。
        copy, text = self.listing(pr=self.pr)
        listing = wrapper.add_listing_commit(copy, self.head, text, self.home, self.crit_home)
        wrapper.check_screen_files(copy, self.base, self.head, listing, self.home, self.crit_home)
        content = "review note 0123456789\n" * 1000
        base = self.commit_file("old.md", content, "old note")
        self.git("rm", "-q", "old.md")
        self.git("commit", "-q", "-m", "remove the note")
        head = self.git("rev-parse", "HEAD")
        copy, text = self.listing(head=head, base=base, pr=dict(self.pr, body=content))
        listing = wrapper.add_listing_commit(copy, head, text, self.home, self.crit_home)
        with self.assertRaises(wrapper.Denied) as raised:
            wrapper.check_screen_files(copy, base, head, listing, self.home, self.crit_home)
        self.assertIn("rename", raised.exception.reason)

    def test_listing_commit_is_not_in_the_working_repository(self):
        copy, text = self.listing()
        listing = wrapper.add_listing_commit(copy, self.head, text, self.home, self.crit_home)
        missing = subprocess.run(["git", "-C", str(self.repo), "cat-file", "-e", listing], capture_output=True)
        self.assertNotEqual(missing.returncode, 0)


class ActionsListingTests(CopyBase):
    """一覧の先頭の、GitHub Actions のファイルの変更のセクション（KAD-93 の plan の D8）。"""

    # ListingTests を継ぐと、そのテストがもう一度動くので、補助だけを借りる。
    listing = ListingTests.listing
    section = ListingTests.section

    def setUp(self):
        super().setUp()
        self.decision = SimpleNamespace(slug="Example/Safe", branch="feature/demo")

    ACTIONS = "## GitHub Actions のファイルの変更"
    ASK = ("パスと名前から、GitHub Actions のワークフローかアクションとみなしたファイル。承認すると、push か PR の作成のときに、"
           "変更した内容が GitHub Actions で動きうる。使う権限とシークレットを確認してから承認する。"
           "パスの表記は、下の「この一覧の読み方」の節のとおり。")
    LAST = ("ワークフローやアクションが使う、ほかのファイル（スクリプトや Dockerfile など）の変更は、この節に出ない。"
            "途中のコミットだけにある変更は、「累積の差分に出ない変更」の節に出る。")

    def actions_section(self, text):
        """先頭のセクションの、見出しから次の ## の前までの行。ほかのセクションの同じパスと取り違えないように切り出す。"""
        lines = text.splitlines()
        [start] = [i for i, line in enumerate(lines) if line.startswith(self.ACTIONS)]
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        return lines[start:end]

    def content(self, name):
        # 名前の変更を正しく組ませるため、ファイルごとに違う 20 行以上の中身にする。
        return "".join(f"{name} line {i}\n" for i in range(24))

    def write(self, name, content=None):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.content(name) if content is None else content, encoding="utf-8")
        self.git("--literal-pathspecs", "add", "--", name)

    def commit_all(self, message):
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def assert_items(self, section, count, items):
        self.assertEqual(section[0], f"{self.ACTIONS}（{count} 件）")
        self.assertEqual(section[1:4], ["", self.ASK, ""])
        self.assertEqual(section[-3:], ["", self.LAST, ""])
        self.assertEqual(sorted(section[4:-3]), sorted(items))

    def test_actions_files_come_first(self):
        names = [".github/workflows/ci.yaml", ".github/actions/x/run.sh", "tools/action.yaml", "action.yml"]
        for name in names:
            self.write(name)
        _, text = self.listing(head=self.commit_all("add actions"))
        headings = [line for line in text.splitlines() if line.startswith("#")][:4]
        self.assertEqual(headings, ["# 公開されるもの一覧（push のレビュー）", f"{self.ACTIONS}（4 件）",
                                    "## この一覧の読み方", "## 送り先"])
        self.assertIn("このファイルは、画面に出ないものを見せるために cc-crit が作った。push されない。",
                      self.section(text, "この一覧の読み方"))
        self.assert_items(self.actions_section(text), 4, [f"- 追加: {wrapper.inline(n)}" for n in names])

    def test_changed_deleted_and_moved_actions_files_are_listed(self):
        w = ".github/workflows/"
        for name in ("mod.yml", "del.yml", "link.yml", "out.yml", "old.yml"):
            self.write(w + name)
        self.write("docs/in.yml")
        base = self.commit_all("base actions")
        self.write(w + "mod.yml", self.content(w + "mod.yml") + "changed\n")
        self.git("rm", "-q", w + "del.yml", w + "link.yml")
        os.symlink("mod.yml", self.repo / w / "link.yml")
        self.git("add", w + "link.yml")
        self.git("mv", w + "out.yml", "docs/out.yml")
        self.git("mv", w + "old.yml", w + "new.yml")
        self.git("mv", "docs/in.yml", w + "in.yml")
        _, text = self.listing(head=self.commit_all("change actions"), base=base)
        i = wrapper.inline
        self.assert_items(self.actions_section(text), 6, [
            f"- 変更: {i(w + 'mod.yml')}", f"- 変更: {i(w + 'link.yml')}", f"- 削除: {i(w + 'del.yml')}",
            f"- 名前の変更: {i(w + 'out.yml')} -> {i('docs/out.yml')}",
            f"- 名前の変更: {i(w + 'old.yml')} -> {i(w + 'new.yml')}",
            f"- 名前の変更: {i('docs/in.yml')} -> {i(w + 'in.yml')}"])

    def test_symlinked_actions_directories_are_listed(self):
        # ディレクトリそのものを symlink にすると、ランナーは symlink の先のアクションを読む。
        os.makedirs(self.repo / ".github")
        for name, target in ((".github/actions", "../tools"), (".github/workflows", "../ci")):
            os.symlink(target, self.repo / name)
            self.git("--literal-pathspecs", "add", "--", name)
        _, text = self.listing(head=self.commit_all("link the action directories"))
        self.assert_items(self.actions_section(text), 2,
                          [f"- 追加: {wrapper.inline(n)}" for n in (".github/actions", ".github/workflows")])

    def test_symlinked_github_directory_is_listed(self):
        os.symlink("ci", self.repo / ".github")
        self.git("--literal-pathspecs", "add", "--", ".github")
        _, text = self.listing(head=self.commit_all("link the github directory"))
        self.assert_items(self.actions_section(text), 1, [f"- 追加: {wrapper.inline('.github')}"])

    def test_actions_paths_ignore_case(self):
        names = [".GitHub/Workflows/X.yml", "tools/ACTION.YML"]
        for name in names:
            self.write(name)
        _, text = self.listing(head=self.commit_all("upper case"))
        self.assert_items(self.actions_section(text), 2, [f"- 追加: {wrapper.inline(n)}" for n in names])

    def test_other_files_are_not_actions_files(self):
        for name in (".github/scripts/x.py", ".github/workflows.md", ".github/actions.md", "docs/action.yml.md",
                     "tools/not-action.yml", "docs/.github/workflows/x.yml"):
            self.write(name)
        _, text = self.listing(head=self.commit_all("other files"))
        self.assertEqual(self.actions_section(text), [f"{self.ACTIONS}（0 件）", "", "なし。", "", self.LAST, ""])

    def test_reverted_actions_change_is_not_counted(self):
        path = ".github/workflows/ci.yaml"
        self.write(path)
        base = self.commit_all("base workflow")
        self.write(path, "changed in the middle\n")
        self.commit_all("change workflow")
        self.write(path)
        _, text = self.listing(head=self.commit_all("revert workflow"), base=base)
        self.assertEqual(self.actions_section(text), [f"{self.ACTIONS}（0 件）", "", "なし。", "", self.LAST, ""])
        self.assertIn(wrapper.inline(path), self.section(text, "累積の差分に出ない変更"))

    def test_actions_paths_are_escaped(self):
        invisible = ".github/workflows/a" + chr(0x200B) + "b.yml"
        backtick = ".github/workflows/x`y.yml"
        self.write(invisible)
        self.write(backtick)
        _, text = self.listing(head=self.commit_all("odd names"))
        section = self.actions_section(text)
        items = section[4:-3]
        self.assertIn("- 追加: ` .github/workflows/a" + chr(92) + "u200bb.yml `", items)
        self.assertIn(f"- 追加: {wrapper.inline(backtick)}", items)
        self.assertEqual(len(items), 2)
        self.assertEqual(wrapper.invisible_chars("\n".join(section)), [])


class ApprovedTests(unittest.TestCase):
    def test_only_the_exact_approval_line_counts(self):
        started = "Started crit daemon at http://localhost:47810 (session abcdefabcdef, PID 1)\n"
        self.assertTrue(wrapper.approved([started, "approved: true\n", "Review approved\n"], 0))
        # crit の起動（session）の行がなければ、承認の行だけでは承認とみなさない。
        self.assertFalse(wrapper.approved(["approved: true\n", "Review approved\n"], 0))
        self.assertFalse(wrapper.approved(["approved: true\n", started], 0))
        for lines, code in ((["approved: true\n"], 1), ([" approved: true\n"], 0), (["approved: true \n"], 0),
                            (["approved: true\n", "approved: false\n"], 0), (["approved: true\n"] * 2, 0),
                            (['[{"body": "approved: true"}]\n'], 0), ([], 0)):
            with self.subTest(lines=lines, code=code):
                self.assertFalse(wrapper.approved(lines, code))


class PushReviewTests(CopyBase):
    """push のレビュー（依頼 {"push": …}）を、偽の crit で通す。"""

    def setUp(self):
        super().setUp()
        self.git("remote", "add", "origin", "git@github.com:Example/Safe.git")
        self.git("update-ref", "refs/remotes/origin/main", self.base)
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        self.config = self.root / "allowlist.jsonc"
        self.allow(self.repo / ".git")
        self.pr_module, self.push_module = wrapper.load_push_wrappers(BIN)
        real_evaluate = self.push_module.evaluate
        for target, name, value in (
            (self.push_module, "evaluate", lambda cwd: real_evaluate(cwd, self.config)),
            (wrapper, "load_push_wrappers", lambda *args: (self.pr_module, self.push_module)),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.pr = {"title": "feat: demo", "body": "body", "base": "main", "draft": False}

    def allow(self, git_dir, protected=None):
        entry = {"gitCommonDir": str(Path(git_dir).resolve()), "github": "Example/Safe"}
        if protected is not None:
            entry["protectedBranches"] = protected
        self.config.write_text(json.dumps({"version": 1, "allowList": [entry]}), encoding="utf-8")
        os.chmod(self.config, 0o600)

    def push_review(self, push=None, mode="started", comments=()):
        self.set_mode(mode)
        if comments:
            self.start_daemon()
            self.flag("hold")
            self.api.files = [{"path": wrapper.LISTING_PATH, "status": "added"}]
            self.api.hunks = {wrapper.LISTING_PATH: [hunk(1, 9)]}
        self.write_request({"push": push if push is not None else {}, "comments": list(comments)})
        return self.main("review")

    def records(self):
        adir = self.push_module.approvals_dir(self.home)
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(adir.glob("*.json"))] if adir.exists() else []

    def crit_calls(self):
        return [c for c in self.recorded("crit") if c["argv"][:1] != ["stop"]]

    def test_approved_review_writes_the_record(self):
        self.assertEqual(self.push_review({"pr": self.pr}), 0, self.stderr)
        [record] = self.records()
        self.assertEqual({k: record[k] for k in ("version", "github", "branch", "head", "base", "pr", "crit_session")},
                         {"version": 1, "github": "Example/Safe", "branch": "feature/demo", "head": self.head,
                          "base": self.base, "pr": self.pr, "crit_session": "abcdefabcdef"})
        self.assertEqual(record["git_common_dir"], str((self.repo / ".git").resolve()))
        self.assertIn("approved_at", record)
        self.assertIn(f"APPROVED FOR PUSH: Example/Safe feature/demo {self.head[:12]}", self.stdout)

    def test_push_review_posts_to_the_copy(self):
        self.assertEqual(self.push_review(comments=[comment(path=wrapper.LISTING_PATH, line=None)]), 0, self.stderr)
        [review, post] = self.crit_calls()
        self.assertEqual(post["argv"][0], "comment")
        self.assertEqual(post["cwd"], review["cwd"])
        self.assertNotEqual(post["cwd"], str(self.repo))
        self.assertEqual(len(self.records()), 1)

    def test_push_review_with_a_bad_place_writes_no_record(self):
        self.assertEqual(self.push_review(comments=[comment(path=wrapper.LISTING_PATH, line=10)]), wrapper.EXIT_DENIED)
        self.assertIn("comments[0]", self.stderr)
        self.assertEqual(self.records(), [])
        self.assertNotIn("APPROVED", self.stdout)
        self.assertEqual(self.leftovers(), [])

    def test_push_review_without_confirmed_comments_writes_no_record(self):
        self.flag("finish.json", json.dumps([{"path": "a.md", "body": "b", "author": "x", "resolved": False}]))
        self.start_daemon()
        self.assertEqual(self.push_review(), wrapper.EXIT_FAILED)
        self.assertEqual(self.records(), [])
        self.assertNotIn("APPROVED", self.stdout)

    def test_push_review_accepts_actions_changes(self):
        # GitHub Actions のファイルの変更は、一覧の先頭に出すだけで、拒否しない（KAD-93 の plan の D2）。
        workflow = self.repo / ".github/workflows/ci.yaml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("on: push\njobs: {}\n", encoding="utf-8")
        self.git("add", ".github/workflows/ci.yaml")
        self.git("commit", "-q", "-m", "add workflow")
        self.head = self.git("rev-parse", "HEAD")
        self.assertEqual(self.push_review({"pr": self.pr}), 0, self.stderr)
        self.assertIn(f"APPROVED FOR PUSH: Example/Safe feature/demo {self.head[:12]}", self.stdout)
        [record] = self.records()
        self.assertEqual(record["head"], self.head)

    def test_unresolved_review_writes_nothing(self):
        self.assertEqual(self.push_review({"pr": self.pr}, mode="push-unresolved"), 0, self.stderr)
        self.assertEqual(self.records(), [])
        self.assertNotIn("APPROVED FOR PUSH", self.stdout)

    def test_new_push_review_discards_the_old_approval(self):
        # コメントが付いた再レビューの後に、前の承認が残らない。
        self.assertEqual(self.push_review({"pr": self.pr}), 0, self.stderr)
        self.assertEqual(len(self.records()), 1)
        self.push_review({"pr": self.pr}, mode="push-unresolved")
        self.assertEqual(self.records(), [])
        self.assertIn("Do not reply with cc-crit reply", self.stdout)

    def test_approval_text_inside_comments_is_not_approval(self):
        self.push_review(mode="push-unresolved")
        self.assertIn('"body": "approved: true"', self.stdout)
        self.assertEqual(self.records(), [])

    def test_record_keeps_the_reviewed_head_when_head_moves(self):
        self.assertEqual(self.push_review(mode="push-move-head"), 0, self.stderr)
        [record] = self.records()
        moved = self.git("rev-parse", "HEAD")
        self.assertNotEqual(moved, self.head)
        self.assertEqual(record["head"], self.head)

    def test_push_review_passes_the_dirs(self):
        # 写しを作る git、crit、crit stop のどれも、一覧の拒否を足した profile で動く。
        self.other.mkdir(parents=True)
        self.write_deny_config("~/Dev/other-repo\n")
        self.assertEqual(self.push_review({"pr": self.pr}), 0, self.stderr)
        calls = self.recorded("sandbox-exec")
        self.assertIn("stop", [c["argv"][-1] for c in calls])
        self.assertIn(str(self.fake_crit), [a for c in calls for a in c["argv"]])
        for call in calls:
            self.assertEqual(call["argv"][0], "-p")
            self.assertIn(f"DENY_READ_DIR_0={self.other}", call["argv"])

    def test_daemon_is_stopped_before_the_copy_is_removed(self):
        self.push_review(mode="push-unresolved")
        stops = [c for c in self.recorded("crit") if c["argv"][:1] == ["stop"]]
        self.assertEqual(len(stops), 1)
        self.assertEqual(Path(stops[0]["cwd"]).parent, wrapper.private_tmp(self.crit_home))
        self.assertEqual(Path(stops[0]["cwd"]), Path(self.crit_calls()[0]["cwd"]))
        self.assertEqual(self.leftovers(), [])

    def test_crit_gets_the_range_and_runs_in_the_copy(self):
        self.push_review({"pr": self.pr})
        [call] = self.crit_calls()
        argv = call["argv"]
        left, right = argv[argv.index("--range") + 1].split("..")
        self.assertEqual(left, self.base)
        self.assertRegex(right, r"\A[0-9a-f]{40}\Z")
        self.assertNotEqual(right, self.head)
        self.assertTrue(Path(call["cwd"]).name.startswith("push-"))
        self.assertEqual(argv[:6], ["--no-open", "-p", argv[2], "-o", str(self.crit_home / ".crit"), "--range"])
        # crit の既定の ignore_patterns（.crit/）で、画面からファイルを外させない。
        self.assertEqual(argv[7], "--no-ignore")

    def test_unlisted_repository_is_denied_before_copying(self):
        self.allow(self.root / "other" / ".git")
        self.assertEqual(self.push_review(), wrapper.EXIT_DENIED)
        self.assertIn("not on the allowlist", self.stderr)
        self.assertEqual(self.recorded("crit"), [])
        self.assertEqual(self.leftovers(), [])

    def test_protected_branch_is_denied(self):
        self.git("branch", "-m", "feature/demo", "main")
        self.assertEqual(self.push_review(), wrapper.EXIT_DENIED)
        self.assertIn("protected", self.stderr)
        self.assertEqual(self.recorded("crit"), [])

    def test_listed_protected_branch_is_denied(self):
        self.allow(self.repo / ".git", ["develop*"])
        self.git("branch", "-m", "feature/demo", "develop_next")
        self.assertEqual(self.push_review(), wrapper.EXIT_DENIED)
        self.assertIn("protected destination branch", self.stderr)
        self.assertEqual(self.recorded("crit"), [])

    def test_listed_patterns_keep_other_branches_reviewable(self):
        self.allow(self.repo / ".git", ["develop*"])
        self.assertEqual(self.push_review(), 0, self.stderr)

    def test_since_sets_the_base(self):
        self.assertEqual(self.push_review({"since": self.head}), 0, self.stderr)
        self.assertEqual(self.records()[0]["base"], self.head)

    def test_default_base_is_the_merge_base_with_origin_head(self):
        self.push_review()
        self.assertEqual(self.records()[0]["base"], self.base)
        # PR の base があれば、そのブランチとの merge-base にする。
        self.git("update-ref", "refs/remotes/origin/develop", self.head)
        self.push_review({"pr": dict(self.pr, base="develop")})
        self.assertEqual(self.records()[0]["base"], self.head)

    def test_missing_base_branch_is_denied(self):
        self.git("symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
        self.assertEqual(self.push_review(), wrapper.EXIT_DENIED)
        self.assertIn("base branch", self.stderr)

    def test_branch_diff_and_file_reviews_are_unchanged(self):
        for request in ({"comments": []}, {"files": ["docs/plan.md"], "comments": []}):
            with self.subTest(request=request):
                self.calls.unlink(missing_ok=True)
                self.write_request(request)
                self.assertEqual(self.main("review"), 0, self.stderr)
                [call] = self.crit_calls()
                self.assertNotIn("--range", call["argv"])
                self.assertEqual(call["cwd"], str(self.repo))
        self.assertEqual(self.records(), [])


class BrowserTests(RunBase):
    def opened(self):
        return [c["argv"] for c in self.recorded("open")]

    def test_opens_the_browser_after_a_new_daemon_starts(self):
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(self.opened(), [[f"http://127.0.0.1:{self.ports[0]}/"]])

    def test_does_not_open_when_the_endpoint_does_not_answer(self):
        self.healthy = False
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(self.opened(), [])

    def test_does_not_open_when_the_daemon_pid_is_not_alive(self):
        self.alive = set()
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(self.opened(), [])

    def test_reconnect_with_a_browser_already_open_does_not_open_again(self):
        self.set_mode("connected")
        self.browser_clients = True
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(self.opened(), [])

    def test_reconnect_without_a_browser_opens_it(self):
        self.set_mode("connected")
        self.browser_clients = False
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(self.opened(), [[f"http://127.0.0.1:{self.ports[0]}/"]])


class PortTests(RunBase):
    def setUp(self):
        super().setUp()
        # sandbox の中でも動くように、待ち受けているポートは差し替えで指定する。
        self.listening = set()
        patcher = mock.patch.object(wrapper, "port_listening", lambda port: port in self.listening)
        patcher.start()
        self.addCleanup(patcher.stop)

    def listen(self, port):
        self.listening.add(port)

    def register(self, port, pid, name=None):
        sessions = self.crit_home / ".crit" / "sessions"
        sessions.mkdir(parents=True, exist_ok=True)
        (sessions / f"{name or f'k{port}'}.json").write_text(json.dumps({"pid": pid, "port": port, "host": "127.0.0.1"}))

    def test_stale_entry_for_the_same_port_does_not_hide_the_live_daemon(self):
        # 異常終了した daemon の session が残り、同じポートを新しい daemon が使っている。
        # 古い方のファイル名が後に並んでも、生きている daemon を crit とみなす。
        self.listen(self.ports[0])
        self.register(self.ports[0], os.getpid(), name="aa-live")
        self.register(self.ports[0], 999999, name="zz-stale")
        self.alive = {os.getpid()}
        self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("crit")
        self.assertEqual(call["argv"][call["argv"].index("-p") + 1], str(self.ports[1]))

    def test_foreign_listener_in_the_range_is_denied(self):
        self.listen(self.ports[0])
        self.assertEqual(self.review(), 2)
        self.assertIn(str(self.ports[0]), self.stderr)
        self.assertEqual(self.recorded("crit"), [])

    def test_known_daemon_is_skipped_and_the_next_free_port_is_used(self):
        self.listen(self.ports[0])
        self.register(self.ports[0], os.getpid())
        self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("crit")
        self.assertEqual(call["argv"][call["argv"].index("-p") + 1], str(self.ports[1]))

    def test_stale_session_with_a_dead_pid_does_not_cover_a_foreign_listener(self):
        self.listen(self.ports[0])
        self.register(self.ports[0], 999999)
        self.alive = {os.getpid()}
        self.assertEqual(self.review(), 2)
        self.assertEqual(self.recorded("crit"), [])

    def take_every_port(self):
        for port in self.ports:
            self.listen(port)
            self.register(port, os.getpid())

    def test_no_free_port_still_reconnects(self):
        # 同じ session の daemon が生きていれば、crit は -p を使わずにつなぐ。
        self.take_every_port()
        self.set_mode("connected")
        self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("crit")
        self.assertEqual(call["argv"][call["argv"].index("-p") + 1], str(self.ports[0]))

    def test_no_free_port_without_a_session_explains(self):
        self.take_every_port()
        self.set_mode("fail")
        self.assertEqual(self.review(), 1)
        self.assertIn("no free port is left", self.stderr)
        # 利用者の HOME の crit stop は、専用 HOME の daemon に届かない。
        self.assertNotIn("crit stop", self.stderr)


class LockTests(RunBase):
    """同時に動く cc-crit が、信頼の設定とポートを取り合わないこと（PR #15 の Codex の指摘 1・2）。"""

    def lock_path(self):
        base = self.home / ".cc-crit"
        base.mkdir(parents=True, exist_ok=True)
        return base / "lock"

    def hold_lock(self):
        fd = os.open(self.lock_path(), os.O_RDWR | os.O_CREAT, 0o600)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def assert_lock_free(self):
        fd = os.open(self.lock_path(), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(fd)

    def test_config_write_waits_for_the_lock(self):
        self.hold_lock()
        with mock.patch.object(wrapper, "LOCK_TIMEOUT", 0.3, create=True):
            self.assertEqual(self.review(), 1)
        self.assertIn("another cc-crit is starting", self.stderr)
        self.assertEqual(self.recorded("crit"), [])
        self.assertFalse((self.crit_home / ".crit.config.json").exists())

    def test_lock_is_released_after_the_daemon_starts(self):
        # daemon が動いている間は持ち続けない。crit にロックの fd を引き継がないことも、これで確かめる。
        self.set_mode("lockcheck")
        self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual((self.root / "lockcheck").read_text(), "acquired")

    def test_lock_is_released_when_crit_exits_without_starting(self):
        self.set_mode("fail")
        self.assertEqual(self.review(), 1)
        self.assert_lock_free()

    def test_reply_releases_the_lock_before_running_crit(self):
        self.write_request(reply_request())
        self.assertEqual(self.main("reply"), 0, self.stderr)
        self.assertEqual((self.root / "lockcheck-comment").read_text(), "acquired")


class ReplyTests(RunBase):
    def test_sends_only_reply_to_and_body_with_a_fixed_author(self):
        self.write_request(reply_request())
        self.assertEqual(self.main("reply"), 0, self.stderr)
        [call] = self.recorded("crit")
        self.assertEqual(call["argv"], ["comment", "--session", SESSION, "--json", "--author", "Claude Code"])
        self.assertEqual(json.loads(call["stdin"]), reply_request()["replies"])
        self.assertEqual(call["cwd"], str(self.repo))
        self.assertEqual(self.recorded("open"), [])

    def test_reply_runs_in_the_profile(self):
        self.write_request(reply_request())
        self.assertEqual(self.main("reply"), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        self.assertEqual(call["argv"][:2], ["-f", str(self.profile)])


class DenyReadTests(RunBase):
    def settings(self, path, deny_read=None, deny=None):
        data = {}
        if deny_read is not None:
            data["sandbox"] = {"filesystem": {"denyRead": deny_read}}
        if deny is not None:
            data["permissions"] = {"deny": deny}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def project(self, deny_read=None, deny=None):
        self.settings(self.repo / ".claude" / "settings.json", deny_read, deny)

    def list_other(self):
        self.other.mkdir(parents=True)
        self.write_deny_config("~/Dev/other-repo\n")

    def assertProject(self, code, deny_read=None, deny=None):
        with self.subTest(deny_read=deny_read, deny=deny):
            self.project(deny_read, deny)
            self.assertEqual(self.review(), code, self.stderr)

    def test_covered_entries_pass(self):
        self.settings(self.home / ".claude" / "settings.json", COVERED)
        self.assertEqual(self.review(), 0, self.stderr)

    def test_own_private_home_entry_passes(self):
        # ~/.cc-crit は Claude の sandbox から読ませないための項目で、crit 自身は読む。
        self.settings(self.home / ".claude" / "settings.json", COVERED + ["~/.cc-crit"])
        self.assertEqual(self.review(), 0, self.stderr)

    def test_uncovered_project_entry_is_denied(self):
        self.settings(self.repo / ".claude" / "settings.json", ["~/.netrc"])
        self.assertEqual(self.review(), 2)
        self.assertIn("~/.netrc", self.stderr)
        self.assertEqual(self.recorded("crit"), [])

    def test_uncovered_local_entry_is_denied(self):
        self.settings(self.repo / ".claude" / "settings.local.json", ["~/.config/gh"])
        self.assertEqual(self.review(), 2)

    def test_fifo_settings_are_denied(self):
        # 入れ子のリポジトリなどに FIFO を置かれても、読み込みで止まらないこと。
        path = self.repo / ".claude" / "settings.local.json"
        path.parent.mkdir()
        os.mkfifo(path)
        result = {}

        def check():
            try:
                wrapper.check_deny_read(self.home, self.repo)
            except wrapper.Denied as e:
                result["reason"] = e.reason

        thread = threading.Thread(target=check, daemon=True)
        thread.start()
        thread.join(5)
        if thread.is_alive():
            # 止まっているスレッドを、書き込み側を開いて解放する。
            os.close(os.open(path, os.O_WRONLY | os.O_NONBLOCK))
            thread.join(5)
            self.fail("check_deny_read blocked on a FIFO")
        self.assertIn("cannot read the sandbox settings", result.get("reason", ""))

    def test_broken_settings_are_denied(self):
        path = self.repo / ".claude" / "settings.local.json"
        path.parent.mkdir()
        path.write_text("{", encoding="utf-8")
        self.assertEqual(self.review(), 2)
        self.assertEqual(self.recorded("crit"), [])

    def test_covered_list_matches_the_profile(self):
        profile = (BIN / "cc-crit.sb").read_text(encoding="utf-8")
        marked = {line.split("; denyRead: ", 1)[1].strip()
                  for line in profile.splitlines() if line.startswith("; denyRead: ")}
        self.assertEqual(marked, set(wrapper.COVERED_DENY_READ))
        self.assertEqual(marked, set(COVERED))

    def test_repository_settings_are_covered(self):
        # claude/settings.json の denyRead を足したら、cc-crit.sb と COVERED_DENY_READ も一緒に変える。
        # 変えないと、インストール済みの cc-crit が拒否する。
        settings = json.loads((BIN.parent / "settings.json").read_text(encoding="utf-8"))
        deny_read = set(settings["sandbox"]["filesystem"]["denyRead"])
        self.assertEqual(deny_read - wrapper.COVERED_DENY_READ - wrapper.OWN_DENY_READ, set())

    # --- 一覧のディレクトリ（deny-read-dirs）による照合 ---

    def test_listed_dir_covers_deny_read(self):
        self.list_other()
        self.assertProject(0, ["~/Dev/other-repo", "~/Dev/other-repo/**/.env", f"{self.other}/secret"])

    def test_listed_dir_covers_read_rules(self):
        self.list_other()
        self.assertProject(0, deny=["Read(~/Dev/other-repo/**)", f"Read(/{self.other}/**)", f"Read(/{self.other}/x.txt)"])

    def test_symlinked_spelling_covers_both_forms(self):
        self.other.mkdir(parents=True)
        (self.home / "link").symlink_to(self.other)
        self.write_deny_config("~/link\n")
        self.assertProject(0, ["~/link/**/.env", f"{self.other}/secret"])

    def test_neighbour_with_the_same_prefix_is_denied(self):
        self.list_other()
        self.assertProject(2, ["~/Dev/other-repo2/**"])
        self.assertProject(2, deny=["Read(~/Dev/other-repo2/**)"])

    def test_glob_in_the_last_part_is_denied(self):
        self.list_other()
        self.assertProject(2, ["~/Dev/other-repo*/x"])
        self.assertProject(2, deny=["Read(~/Dev/other-repo*/**)"])

    def test_dotdot_is_denied(self):
        self.list_other()
        self.assertProject(2, ["~/Dev/other-repo/../x"])
        for rule in ("Read(~/Dev/other-repo/../x)", "Read(../x/**)", "Read(docs/../../x)"):
            self.assertProject(2, deny=[rule])

    def test_relative_read_rules_are_not_checked(self):
        # リポジトリの中を指す形。crit はリポジトリを読めないとレビューできない（設計の 4.2）。
        self.assertProject(0, deny=["Read(/x/**)", "Read(./x)", "Read(**/x)", "Read(x)", "Read(*.pem)", "Read()"])

    def test_read_rule_inside_the_repository_is_not_checked(self):
        self.assertProject(0, deny=[f"Read(/{self.repo})", f"Read(/{self.repo}/docs/**)"])

    def test_other_rules_are_not_checked(self):
        self.assertProject(0, deny=["Read", "Edit(~/elsewhere/**)", "Bash(rm *)", "WebFetch(domain:example.com)"])

    def test_spaces_inside_read_are_denied(self):
        # Claude Code がどう読むかを確かめていないので、覆えないとみなす。
        self.list_other()
        self.assertProject(2, deny=["Read( ~/Dev/other-repo/** )"])
        self.assertProject(2, deny=["Read(~/Dev/other-repo/** )"])

    def test_broken_permissions_are_denied(self):
        path = self.repo / ".claude" / "settings.json"
        path.parent.mkdir()
        for data in ({"permissions": []}, {"permissions": {"deny": {}}}, {"permissions": {"deny": [1]}}):
            with self.subTest(data=data):
                path.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(self.review(), 2)
        self.assertEqual(self.recorded("crit"), [])

    def test_relative_deny_read_is_unchanged(self):
        self.list_other()
        self.assertProject(2, ["./secrets"])

    def test_generic_outside_read_rule_is_denied(self):
        # cc-crit.sb が正規表現で拒否していても、対応表がないので覆えない（設計の 10 章の 8。KAD-70）。
        self.assertProject(2, deny=["Read(~/.ssh/**)"])

    def test_user_read_rules_are_not_checked(self):
        # ユーザー設定の Read(...) は KAD-70 で扱う。
        self.settings(self.home / ".claude" / "settings.json", deny=["Read(~/elsewhere/**)"])
        self.assertEqual(self.review(), 0, self.stderr)

    def test_denied_message_names_the_config_and_candidates(self):
        (self.home / "Dev" / "third").mkdir(parents=True)
        self.assertProject(2, ["~/Dev/other-repo/**/.env", "~/Dev/other-repo/sub/x"], ["Read(~/Dev/third/**)"])
        self.assertIn(str(wrapper.DENY_READ_CONFIG), self.stderr)
        self.assertIn("claude/README.md#cc-crit-deny-read-dirs", self.stderr)
        self.assertIn("Read(~/Dev/third/**)", self.stderr)
        # ほかの候補の下（~/Dev/other-repo/sub）は出さない。
        self.assertIn("candidates: ['~/Dev/other-repo', '~/Dev/third']", self.stderr)

    def test_dotfiles_project_settings_pass(self):
        # dotfiles 自身のプロジェクト設定は、一覧がなくても通る。
        target = self.repo / ".claude" / "settings.json"
        target.parent.mkdir()
        shutil.copyfile(BIN.parent.parent / ".claude" / "settings.json", target)
        self.assertEqual(self.review(), 0, self.stderr)

    def test_local_read_rule_is_checked(self):
        self.settings(self.repo / ".claude" / "settings.local.json", deny=["Read(~/Dev/other-repo/**)"])
        self.assertEqual(self.review(), 2)
        self.list_other()
        self.assertEqual(self.review(), 0, self.stderr)

    def test_symlink_below_listed_dir_is_not_covered(self):
        # 一覧の下に見えても、実体が一覧の外なら、profile はそこを拒否しない。
        self.list_other()
        elsewhere = self.home / "elsewhere"
        elsewhere.mkdir()
        (self.other / "data").symlink_to(elsewhere)
        (self.other / "secret").symlink_to(elsewhere / "secret")
        self.assertProject(2, ["~/Dev/other-repo/data/**"])
        self.assertProject(2, ["~/Dev/other-repo/secret"])
        self.assertProject(2, deny=["Read(~/Dev/other-repo/data/**)"])
        # 一覧の中を指す symlink は覆われる。
        (self.other / "sub").mkdir()
        (self.other / "alias").symlink_to(self.other / "sub")
        self.assertProject(0, ["~/Dev/other-repo/alias/**"])

    def test_read_rule_through_a_repository_symlink_is_checked(self):
        # リポジトリの中に見えても、実体がリポジトリの外なら照合する。
        (self.repo / "docs" / "out").symlink_to(self.home)
        self.assertProject(2, deny=[f"Read(/{self.repo}/docs/out/**)"])

    def test_hidden_dotdot_is_denied(self):
        self.list_other()
        self.assertProject(2, ["~/Dev/other-repo/{..,x}/secret"])
        self.assertProject(2, deny=["Read(~/Dev/other-repo/{..,x}/**)"])
        self.assertProject(2, deny=["Read(docs/{..,x}/**)"])

    def test_tilde_without_slash_is_denied(self):
        self.assertProject(2, deny=["Read(~)"])
        self.assertProject(2, deny=["Read(~other/**)"])

    def test_candidates_skip_links_into_the_repository(self):
        # 実体がリポジトリと重なる候補は、一覧に足すと DENIED になるので出さない。
        (self.home / "Dev").mkdir()
        (self.home / "Dev" / "repo-link").symlink_to(self.repo)
        self.assertProject(2, ["~/Dev/repo-link/x/**"])
        self.assertNotIn("candidates:", self.stderr)


class DenyReadConstantTests(unittest.TestCase):
    def test_production_constants(self):
        self.assertEqual(wrapper.DENY_READ_CONFIG, Path("/usr/local/etc/claude-crit/deny-read-dirs"))
        self.assertEqual(wrapper.DENY_READ_CONFIG_OWNER, 0)
        self.assertEqual(wrapper.DENY_READ_CONFIG_TOP, Path("/"))
        self.assertEqual(wrapper.DENY_DIRS, ())


class DenyReadConfigTests(RunBase):
    def read(self):
        return wrapper.read_deny_read_config()

    def assertConfigDenied(self, *needles):
        with self.assertRaises(wrapper.Denied) as cm:
            self.read()
        for needle in (str(self.deny_config), *needles):
            self.assertIn(needle, cm.exception.reason)

    def test_missing_file_is_empty(self):
        self.assertEqual(self.read(), [])

    def test_missing_file_under_unsafe_ancestor_is_empty(self):
        # 設定ファイルのない Mac は、/usr/local/etc が root 所有でなくても今と同じに動く。
        self.deny_config.parent.mkdir(parents=True)
        os.chmod(self.deny_config.parent, 0o777)
        self.assertEqual(self.read(), [])

    def test_comments_and_blank_lines_are_skipped(self):
        self.write_deny_config("# other repo\n\n~/Dev/other-repo/\n~/Dev/third\n")
        self.assertEqual(self.read(), ["~/Dev/other-repo", "~/Dev/third"])

    def test_largest_size_passes(self):
        self.write_deny_config("#" * (64 * 1024 - 1) + "\n")
        self.assertEqual(self.read(), [])

    def test_too_large_is_denied(self):
        self.write_deny_config("#" * (64 * 1024) + "\n")
        self.assertConfigDenied()

    def test_symlink_is_denied(self):
        self.write_deny_config("~/Dev/other-repo\n")
        real = self.root / "real-config"
        self.deny_config.rename(real)
        os.symlink(real, self.deny_config)
        self.assertConfigDenied()

    def test_directory_is_denied(self):
        self.write_deny_config("").unlink()
        self.deny_config.mkdir()
        self.assertConfigDenied()

    def test_other_owner_is_denied(self):
        self.write_deny_config("~/Dev/other-repo\n")
        with mock.patch.object(wrapper, "DENY_READ_CONFIG_OWNER", os.getuid() + 1):
            self.assertConfigDenied()

    def test_group_or_other_writable_is_denied(self):
        path = self.write_deny_config("~/Dev/other-repo\n")
        for mode in (0o664, 0o646):
            with self.subTest(mode=oct(mode)):
                os.chmod(path, mode)
                self.assertConfigDenied()

    def test_unsafe_ancestor_is_denied(self):
        self.write_deny_config("~/Dev/other-repo\n")
        os.chmod(self.deny_config.parent, 0o775)
        self.assertConfigDenied(str(self.deny_config.parent))

    def test_not_utf8_is_denied(self):
        self.write_deny_config("").write_bytes(b"~/Dev/\xff\n")
        self.assertConfigDenied()

    def test_bad_lines_are_denied(self):
        for line in ("Dev/other-repo", "/Users/example/Dev", "~", "~/", "~//x", "~/Dev//x", "~/Dev/x//", "~/Dev/../x",
                     "~/Dev/a..b", "~/./x", "~/Dev/x/..", " ~/Dev/x", "~/Dev/x ", "  ", "~/Dev/x\t", "~/Dev/x\r", "~/Dev/\x1bx",
                     "~/Dev/x" + chr(0x3000), "~/Dev/*", "~/Dev/x?", "~/Dev/[x]", "~/Dev/{a,b}", "~/Dev/a\\b"):
            with self.subTest(line=line):
                self.write_deny_config(f"~/Dev/other-repo\n{line}\n")
                self.assertConfigDenied(repr(line))

    def test_too_many_dirs_are_denied(self):
        # 引数の長さの上限（E2BIG）に届く前に止める。
        lines = [f"~/Dev/d{i}" for i in range(257)]
        self.write_deny_config("\n".join(lines[:256]) + "\n")
        self.assertEqual(self.read(), lines[:256])
        self.write_deny_config("\n".join(lines) + "\n")
        self.assertConfigDenied("256")

    def test_symlinked_ancestor_is_denied(self):
        self.write_deny_config("~/Dev/other-repo\n")
        real = self.root / "etc-real"
        (self.root / "etc").rename(real)
        (self.root / "etc").symlink_to(real)
        self.assertConfigDenied(str(self.root / "etc"))

    def test_ancestor_with_another_owner_is_denied(self):
        self.write_deny_config("~/Dev/other-repo\n")
        parent, real_lstat = self.deny_config.parent, os.lstat

        def other_owner(path):
            st = real_lstat(path)
            if Path(path) != parent:
                return st
            return os.stat_result((st.st_mode, st.st_ino, st.st_dev, st.st_nlink, os.getuid() + 1, *st[5:]))

        with mock.patch.object(os, "lstat", other_owner):
            self.assertConfigDenied(str(parent))


class DenyReadDirTests(RunBase):
    def setUp(self):
        super().setUp()
        self.other.mkdir(parents=True)

    def check(self, *lines, top=None):
        return wrapper.check_deny_read_dirs(list(lines), self.home, top or self.repo)

    def assertDirDenied(self, line, top=None):
        with self.assertRaises(wrapper.Denied) as cm:
            self.check(line, top=top)
        self.assertIn(str(wrapper.DENY_READ_CONFIG), cm.exception.reason)
        self.assertIn(line, cm.exception.reason)

    def test_listed_dir_is_returned(self):
        self.assertEqual(self.check("~/Dev/other-repo"), (wrapper.DenyDir(str(self.other), str(self.other)),))

    def test_symlinked_spelling_resolves(self):
        (self.home / "link").symlink_to(self.other)
        self.assertEqual(self.check("~/link"), (wrapper.DenyDir(str(self.home / "link"), str(self.other)),))

    def test_missing_dir_is_denied(self):
        self.assertDirDenied("~/Dev/missing")

    def test_file_is_denied(self):
        (self.home / "Dev" / "file").write_text("x", encoding="utf-8")
        self.assertDirDenied("~/Dev/file")

    def test_wrong_case_is_denied(self):
        if not (self.home / "dev" / "OTHER-REPO").exists():
            self.skipTest("this volume is case-sensitive")
        self.assertDirDenied("~/dev/OTHER-REPO")

    def test_repository_overlap_is_denied(self):
        # 同じ・中（claude -w の worktree の形も）・外。
        for top in (self.other, self.other / "nested", self.other / ".claude" / "worktrees" / "x", self.home / "Dev"):
            with self.subTest(top=str(top)):
                top.mkdir(parents=True, exist_ok=True)
                self.assertDirDenied("~/Dev/other-repo", top=top)

    def test_private_home_overlap_is_denied(self):
        for line in ("~/.cc-crit", "~/.cc-crit/crit-home"):
            with self.subTest(line=line):
                (self.home / line[2:]).mkdir(parents=True, exist_ok=True)
                self.assertDirDenied(line)

    def test_tools_inside_are_denied(self):
        tool = self.other / "tool"
        tool.write_text("x", encoding="utf-8")
        for name, value in (("CRIT", str(tool)), ("GIT", str(tool)), ("PROFILE", tool)):
            with self.subTest(name=name), mock.patch.object(wrapper, name, value):
                self.assertDirDenied("~/Dev/other-repo")

    def test_resolved_with_glob_or_control_characters_is_denied(self):
        # 照合は解決した形でも行うので、解決した形にもグロブの文字と制御文字を許さない。
        for name in ("a[1]", "b{x}", "c" + chr(1) + "d"):
            with self.subTest(name=repr(name)):
                target = self.home / "Dev" / name
                target.mkdir()
                link = self.home / f"link-{len(name)}-{ord(name[0])}"
                link.symlink_to(target)
                self.assertDirDenied(f"~/{link.name}")


class DenyReadProfileTests(RunBase):
    def setUp(self):
        super().setUp()
        self.other.mkdir(parents=True)

    def deny_params(self, call):
        return [a for a in call["argv"] if a.startswith("DENY_READ_DIR_")]

    def test_profile_text_appends_the_rules_last(self):
        text = wrapper.profile_text(2)
        self.assertTrue(text.startswith(self.profile.read_text(encoding="utf-8")))
        self.assertEqual(text.rstrip("\n").splitlines()[-2:], [
            '(deny file-read* (subpath (param "DENY_READ_DIR_0")))',
            '(deny file-read* (subpath (param "DENY_READ_DIR_1")))',
        ])

    def test_review_passes_the_dirs(self):
        third = self.root / "third"
        third.mkdir()
        (self.home / "third-link").symlink_to(third)
        self.write_deny_config("~/Dev/other-repo\n~/third-link\n")
        self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        argv = call["argv"]
        self.assertEqual(argv[:2], ["-p", wrapper.profile_text(2)])
        self.assertEqual(argv[2:argv.index(str(self.fake_crit))], [
            "-D", f"HOME_REAL={self.home}",
            "-D", f"CRIT_HOME={self.crit_home}",
            "-D", f"PRIVATE_TMP={self.crit_home.parent / 'tmp'}",
            "-D", f"DENY_READ_DIR_0={self.other}",
            "-D", f"DENY_READ_DIR_1={third}",
        ])

    def test_reply_passes_the_dirs(self):
        self.write_deny_config("~/Dev/other-repo\n")
        self.write_request(reply_request())
        self.assertEqual(self.main("reply"), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        self.assertEqual(call["argv"][0], "-p")
        self.assertEqual(self.deny_params(call), [f"DENY_READ_DIR_0={self.other}"])

    def test_comment_only_config_keeps_the_file_profile(self):
        self.write_deny_config("# none\n\n")
        self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        self.assertEqual(call["argv"][:2], ["-f", str(self.profile)])
        self.assertEqual(self.deny_params(call), [])

    def test_nested_and_duplicate_dirs(self):
        (self.other / "sub").mkdir()
        self.write_deny_config("~/Dev/other-repo\n~/Dev/other-repo/sub\n~/Dev/other-repo\n")
        settings = self.repo / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"sandbox": {"filesystem": {"denyRead": ["~/Dev/other-repo/sub/**"]}}}),
                            encoding="utf-8")
        self.assertEqual(self.review(), 0, self.stderr)
        [call] = self.recorded("sandbox-exec")
        self.assertEqual(self.deny_params(call), [f"DENY_READ_DIR_0={self.other}",
                                                  f"DENY_READ_DIR_1={self.other / 'sub'}",
                                                  f"DENY_READ_DIR_2={self.other}"])

    def test_bad_config_stops_before_crit(self):
        self.write_deny_config("Dev/other-repo\n")
        self.assertEqual(self.review(), 2)
        self.assertIn(str(self.deny_config), self.stderr)
        self.assertEqual(self.recorded("sandbox-exec"), [])

    def test_config_is_read_once(self):
        self.write_deny_config("~/Dev/other-repo\n")
        with mock.patch.object(wrapper, "read_deny_read_config", wraps=wrapper.read_deny_read_config) as read:
            self.assertEqual(self.review(), 0, self.stderr)
        self.assertEqual(read.call_count, 1)


class MainTests(RunBase):
    def test_wrong_arguments_are_denied(self):
        for args in ((), ("review", "x"), ("create",), ("--help",)):
            with self.subTest(args=args):
                self.assertEqual(self.main(*args), 2)
        self.assertEqual(self.recorded("crit"), [])

    def test_missing_request_is_denied(self):
        self.assertEqual(self.main("review"), 2)
        self.assertEqual(self.recorded("crit"), [])

    def test_missing_tools_fail_closed(self):
        for name in ("SANDBOX_EXEC", "CRIT", "PROFILE"):
            with self.subTest(name=name), mock.patch.object(wrapper, name, str(self.root / "missing")):
                self.write_request({"files": [], "comments": []})
                self.assertEqual(self.main("review"), 2)
                with contextlib.suppress(FileNotFoundError):
                    Path(REQUEST).unlink()
        self.assertEqual(self.recorded("crit"), [])
        self.assertEqual(self.recorded("sandbox-exec"), [])


class SigtermTests(RunBase):
    def test_sigterm_stops_crit_and_does_not_open_the_browser(self):
        self.set_mode("hang")
        self.write_request({"files": ["docs/plan.md"], "comments": []})
        launcher = textwrap.dedent(f"""\
            import importlib.machinery, importlib.util, sys
            from pathlib import Path
            loader = importlib.machinery.SourceFileLoader("cc_crit", {str(BIN / "cc-crit")!r})
            spec = importlib.util.spec_from_loader(loader.name, loader)
            m = importlib.util.module_from_spec(spec)
            loader.exec_module(m)
            m.SANDBOX_EXEC = {str(self.fake_sandbox)!r}
            m.CRIT = {str(self.fake_crit)!r}
            m.OPEN = {str(self.fake_open)!r}
            m.PROFILE = Path({str(self.profile)!r})
            m.PORTS = {self.ports!r}
            m.real_home = lambda: Path({str(self.home)!r})
            m.crit_health = lambda port: {{"status": "ok", "browser_clients": False}}
            sys.argv = ["cc-crit", "review"]
            sys.exit(m.main())
        """)
        proc = subprocess.Popen([sys.executable, "-I", "-c", launcher], cwd=self.repo,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            self.assertEqual(proc.stdout.readline().strip(), "waiting")
            proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=10)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.stdout.close()
        self.assertNotEqual(proc.returncode, 0)
        deadline = time.monotonic() + 5
        while not (self.root / "terminated").exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue((self.root / "terminated").exists())
        self.assertEqual(self.recorded("open"), [])


class PortRangeTests(unittest.TestCase):
    """ラッパーが使うポート（PORTS）を、profile と Playwright MCP の守りにそろえる。"""

    def test_profile_network_ports_match_the_wrapper(self):
        profile = (BIN / "cc-crit.sb").read_text(encoding="utf-8")
        for kind, side in (("bind", "local"), ("inbound", "local"), ("outbound", "remote")):
            with self.subTest(kind=kind):
                rules = re.findall(rf'\(allow network-{kind}((?:\s*\({side} ip "localhost:\d+"\))+)\)', profile)
                self.assertEqual(len(rules), 1, rules)
                ports = [int(p) for p in re.findall(r'"localhost:(\d+)"', rules[0])]
                self.assertEqual(ports, list(wrapper.PORTS))
        # 上の 3 つの規則のほかに、localhost のポートを許す規則を置かない。
        self.assertEqual(len(re.findall(r'"localhost:\d+"', profile)), 3 * len(wrapper.PORTS))

    def test_ports_exclude_47809(self):
        # 47809 を別のアプリケーションが使う端末がある。範囲に入れると、check_ports がそこで常に拒否する。
        self.assertNotIn(47809, wrapper.PORTS)

    def test_playwright_guards_cover_the_wrapper_ports(self):
        # Playwright MCP から Crit を開かせない守り（--blocked-origins とフック）は、PORTS をすべて止める。
        # 移す前の範囲も止めているので、一致ではなく包含を確かめる。
        claude = BIN.parent
        args = json.loads((claude / "mcp" / "playwright.json").read_text(encoding="utf-8"))["args"]
        blocked = set(args[args.index("--blocked-origins") + 1].split(";"))
        self.assertLessEqual({f"*:{p}" for p in wrapper.PORTS}, blocked)
        hook = claude / "hooks" / "guard-playwright-mcp.sh"
        for port in wrapper.PORTS:
            with self.subTest(port=port):
                payload = json.dumps({"tool_name": "mcp__playwright__browser_navigate",
                                      "tool_input": {"url": f"http://127.0.0.1:{port}/"}})
                cp = subprocess.run(["/bin/bash", str(hook)], input=payload, text=True, capture_output=True)
                self.assertEqual(cp.returncode, 2, cp.stderr)


CLT = "/Library/Developer/CommandLineTools/usr/bin"


class InterpreterTests(unittest.TestCase):
    """xcrun の shim と呼び出し元の環境変数に、実行されるプログラムを左右させない。"""

    def test_shebang_clears_env_and_skips_xcrun(self):
        first = (BIN / "cc-crit").read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(first, f"#!/usr/bin/env -i {CLT}/python3 -I")

    def test_ignores_caller_developer_dir(self):
        with tempfile.TemporaryDirectory(prefix="claude-crit-") as tmp:
            copy = Path(tmp) / "cc-crit"
            copy.write_bytes((BIN / "cc-crit").read_bytes())
            copy.chmod(0o755)
            cp = subprocess.run([str(copy), "bogus"], capture_output=True, text=True, cwd=tmp,
                                env={"DEVELOPER_DIR": "/nonexistent", "PATH": "/usr/bin:/bin"})
        self.assertNotIn("xcrun", cp.stderr)
        self.assertEqual(cp.returncode, wrapper.EXIT_DENIED)
        self.assertIn("DENIED: exactly one argument is allowed: review or reply", cp.stderr)

    def test_empty_environment_prints_utf8(self):
        # env -i で起動するとロケールの環境変数がない。crit の出力（日本語のコメント）をそのまま中継できること。
        cp = subprocess.run(["/usr/bin/env", "-i", f"{CLT}/python3", "-I", "-c", "print('日本語')"],
                            capture_output=True)
        self.assertEqual(cp.stdout, "日本語\n".encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
