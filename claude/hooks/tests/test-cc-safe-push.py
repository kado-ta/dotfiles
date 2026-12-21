import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

FILE = Path(__file__).resolve().parents[2] / "bin" / "cc-safe-push"
loader = importlib.machinery.SourceFileLoader("cc_safe_push", str(FILE))
spec = importlib.util.spec_from_loader(loader.name, loader)
policy = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = policy
loader.exec_module(policy)


def local_git(cwd, *args):
    cp = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if cp.returncode:
        raise AssertionError(cp.stderr)
    return cp.stdout.strip()


def has_ref(bare, ref):
    return subprocess.run(["git", "-C", str(bare), "rev-parse", "-q", "--verify", ref], capture_output=True).returncode == 0


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="claude-push-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        local_git(self.repo, "init", "-b", "feature/demo")
        local_git(self.repo, "config", "user.name", "Test")
        local_git(self.repo, "config", "user.email", "test@example.com")
        (self.repo / "README.md").write_text("demo\n", encoding="utf-8")
        local_git(self.repo, "add", "README.md")
        local_git(self.repo, "commit", "-m", "init")
        local_git(self.repo, "remote", "add", "origin", "git@github.com:Example/Safe.git")
        self.config = self.root / "allowlist.jsonc"
        self.set_allowlist([{"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe"}])

    def set_allowlist(self, entries):
        self.config.write_text(json.dumps({"version": 1, "allowList": entries}), encoding="utf-8")
        os.chmod(self.config, 0o600)

    def evaluate(self, cwd=None):
        return policy.evaluate(cwd or self.repo, self.config)

    def link_into_git_dir(self, name):
        canary = self.root / "canary"
        canary.write_text("CANARY-LINE-1234\n", encoding="utf-8")
        target = self.repo / ".git" / name
        if target.exists():
            target.unlink()
        target.symlink_to(canary)


class PolicyTests(Base):
    def test_allowed_feature(self):
        d = self.evaluate()
        self.assertEqual((d.kind, d.slug, d.branch), ("allow", "Example/Safe", "feature/demo"))
        self.assertEqual(d.sha, local_git(self.repo, "rev-parse", "HEAD"))

    def test_unlisted_clone_denied(self):
        self.set_allowlist([])
        self.assertEqual(self.evaluate().kind, "deny")

    def test_unlisted_repository_is_denied_before_reading_it(self):
        self.set_allowlist([])
        with mock.patch.object(policy, "run", wraps=policy.run) as run:
            self.assertEqual(self.evaluate().kind, "deny")
        self.assertEqual(run.call_args.args[-1], "--git-common-dir")

    def test_allowed_repo_mismatched_remote_denied(self):
        local_git(self.repo, "remote", "set-url", "origin", "git@github.com:Other/Repo.git")
        self.assertEqual(self.evaluate().kind, "deny")

    def test_inspection_does_not_run_configured_programs(self):
        marker = self.root / "ran"
        program = self.root / "program"
        program.write_text(f'#!/bin/sh\ntouch "{marker}"\n', encoding="utf-8")
        program.chmod(0o755)
        for key in ("core.fsmonitor", "core.sshCommand", "core.pager", "core.askPass", "core.editor",
                    "credential.helper", "diff.external", "gpg.program"):
            local_git(self.repo, "config", key, str(program))
        for hook in ("post-checkout", "reference-transaction"):
            path = self.repo / ".git/hooks" / hook
            path.write_text(f'#!/bin/sh\ntouch "{marker}"\n', encoding="utf-8")
            path.chmod(0o755)
        self.assertEqual(self.evaluate().kind, "allow")
        self.assertFalse(marker.exists())

    def test_protected_branch_deny(self):
        for branch in ("main", "master", "staging"):
            local_git(self.repo, "switch", "-c", branch)
            self.assertEqual(self.evaluate().kind, "deny", branch)
            local_git(self.repo, "switch", "feature/demo")

    def test_protected_branch_is_denied_on_unlisted_repository(self):
        self.set_allowlist([])
        local_git(self.repo, "switch", "-c", "main")
        self.assertEqual(self.evaluate().kind, "deny")

    def test_protected_branch_case_variant_denied(self):
        local_git(self.repo, "switch", "-c", "Main")
        self.assertEqual(self.evaluate().kind, "deny")

    def test_protected_branch_with_same_named_tag_denied(self):
        local_git(self.repo, "switch", "-c", "main")
        local_git(self.repo, "tag", "main")
        d = self.evaluate()
        self.assertEqual((d.kind, d.branch), ("deny", "main"))

    def protect(self, patterns):
        self.set_allowlist([{"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe",
                             "protectedBranches": patterns}])

    def evaluate_on(self, branch):
        # develop と develop/sub は同時に作れないので、確かめるたびに消す。
        local_git(self.repo, "switch", "-c", branch)
        try:
            return self.evaluate()
        finally:
            local_git(self.repo, "switch", "feature/demo")
            local_git(self.repo, "branch", "-D", branch)

    def test_listed_protected_branches_are_denied(self):
        self.protect(["develop*", "Release/*"])
        for branch in ("develop", "develop_next", "DEVELOP-x", "develop/sub", "release/1.0", "main"):
            d = self.evaluate_on(branch)
            self.assertEqual((d.kind, d.branch), ("deny", branch))
            self.assertIn("protected destination branch", d.reason, branch)

    def test_branches_outside_the_patterns_are_allowed(self):
        self.protect(["develop*", "Release/*"])
        self.assertEqual(self.evaluate().kind, "allow")
        for branch in ("pre-develop", "prerelease/1.0", "release"):
            self.assertEqual(self.evaluate_on(branch).kind, "allow", branch)

    def test_patterns_apply_only_to_their_repository(self):
        self.set_allowlist([
            {"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe"},
            {"gitCommonDir": str(self.root / "gone/.git"), "github": "Example/Gone", "protectedBranches": ["*"]},
        ])
        self.assertEqual(self.evaluate().kind, "allow")
        self.protect(["*"])
        self.assertEqual(self.evaluate().kind, "deny")

    def test_invalid_protected_branches_deny_every_push(self):
        for value in ("develop*", [], None, [""], [1], ["dev?"], ["dev[a]"], ["dev elop"], ["develop* "],
                      ["-x"], [".x"], ["/x"], ["dev\\x"],
                      # 正しいパターンの後の誤りも見落とさない。
                      ["develop*", "develop "], ["develop*", ""], ["develop*", 1], ["develop*", "dev?"],
                      # 文字は正しくても、git のブランチ名に当たりえない形は書き間違いとみなす。
                      ["release/"], ["develop."], ["release//*"], ["release/.x*"], ["develop..*"],
                      ["develop.lock"], ["*/"], ["refs/heads/develop"], ["Refs/heads/*"]):
            self.set_allowlist([
                {"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe"},
                {"gitCommonDir": str(self.root / "gone/.git"), "github": "Example/Gone", "protectedBranches": value},
            ])
            d = self.evaluate()
            self.assertEqual(d.kind, "deny", value)
            self.assertIn("invalid protectedBranches", d.reason, value)

    def test_dot_lock_follows_the_case_rule_of_git(self):
        # git が禁じるのは小文字の .lock だけで、release.LOCK は有効なブランチ名。
        self.protect(["release.LOCK"])
        self.assertEqual(self.evaluate().kind, "allow")
        d = self.evaluate_on("release.LOCK")
        self.assertEqual(d.kind, "deny")
        self.assertIn("protected destination branch", d.reason)

    def test_duplicate_keys_deny_every_push(self):
        # json.loads は後の値を残すので、先に書いたパターンが黙って消える。
        entry = json.dumps(str(self.repo / ".git"))
        self.write_allowlist(['{"version": 1, "allowList": [',
                              '  {"gitCommonDir": ' + entry + ', "github": "Example/Safe",',
                              '   "protectedBranches": ["develop*"], "protectedBranches": ["release/*"]}',
                              "]}"])
        d = self.evaluate_on("develop")
        self.assertEqual(d.kind, "deny")
        self.assertIn("duplicate key", d.reason)

    def test_patterns_follow_the_github_repository(self):
        # 別のクローンの項目に書いたパターンも、同じリポジトリ（大文字・小文字は問わない）への push に効く。
        self.set_allowlist([
            {"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe"},
            {"gitCommonDir": str(self.root / "gone/.git"), "github": "example/safe", "protectedBranches": ["develop*"]},
        ])
        self.assertEqual(self.evaluate().kind, "allow")
        d = self.evaluate_on("develop_next")
        self.assertEqual(d.kind, "deny")
        self.assertIn("protected destination branch", d.reason)

    def test_branch_outside_the_grammar_is_denied_without_its_name(self):
        # 文法の確認を保護の照合より先にする。UTF-8 でない名前や表示を偽装する文字を、理由に出さない。
        self.protect(["*"])
        # U+202E（双方向の上書き）は、ソースに実物を置かないよう chr で作る。
        for name in (b"develop\xff", ("develop" + chr(0x202E) + "x").encode("utf-8")):
            (self.repo / ".git/HEAD").write_bytes(b"ref: refs/heads/" + name + b"\n")
            d = self.evaluate()
            self.assertEqual((d.kind, d.reason, d.branch), ("deny", "branch name outside restricted safe grammar", ""), name)

    def test_unknown_entry_keys_are_still_denied(self):
        # キーの書き間違いで、保護が黙って外れないように。
        self.set_allowlist([{"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe",
                             "protectedBranch": ["develop*"]}])
        d = self.evaluate()
        self.assertEqual(d.kind, "deny")
        self.assertIn("invalid allowList repository entry", d.reason)

    def test_branch_with_same_named_tag_keeps_its_name(self):
        local_git(self.repo, "tag", "feature/demo")
        self.assertEqual(self.evaluate().branch, "feature/demo")

    def test_worktree_shares_common_git_dir(self):
        wt = self.root / "worktree"
        local_git(self.repo, "worktree", "add", "-b", "feature/worktree", str(wt))
        d = self.evaluate(wt)
        self.assertEqual((d.kind, d.branch), ("allow", "feature/worktree"))

    def test_git_dir_differing_by_trailing_character_is_not_the_listed_one(self):
        for suffix in (" ", "\r", "\n"):
            work = self.root / f"work{ord(suffix)}"
            work.mkdir()
            local_git(work, "init", "-b", "feature/other")
            local_git(work, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "--allow-empty", "-m", "init")
            local_git(work, "remote", "add", "origin", "git@github.com:Example/Safe.git")
            hidden = self.repo / f".git{suffix}"
            (work / ".git").rename(hidden)
            (work / ".git").symlink_to(hidden)
            self.assertEqual(self.evaluate(work).kind, "deny", repr(suffix))

    def test_subdirectory(self):
        sub = self.repo / "sub"
        sub.mkdir()
        self.assertEqual(self.evaluate(sub).kind, "allow")

    def test_detached_head_denied(self):
        local_git(self.repo, "checkout", "--detach", "HEAD")
        self.assertEqual(self.evaluate().kind, "deny")

    def test_unsafe_remotes_denied(self):
        for remote in ("https://github.com/Example/Safe.git", "git@evil.com:Example/Safe.git", "ext::evil", "git@github.com:Example/Safe.git;echo evil"):
            local_git(self.repo, "remote", "set-url", "origin", remote)
            self.assertEqual(self.evaluate().kind, "deny", remote)

    def test_multiple_remotes_denied(self):
        local_git(self.repo, "remote", "set-url", "--add", "origin", "git@github.com:Example/Another.git")
        self.assertEqual(self.evaluate().kind, "deny")

    def test_alternates_denied(self):
        (self.repo / ".git/objects/info/alternates").write_text("/nonexistent\n", encoding="utf-8")
        self.assertEqual(self.evaluate().kind, "deny")

    def test_missing_commit_is_not_fetched(self):
        source = self.root / "source.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(self.repo), str(source)], check=True)
        tree = local_git(source, "rev-parse", "HEAD^{tree}")
        sha = local_git(source, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit-tree", tree, "-m", "only in the source")
        local_git(source, "update-ref", "refs/heads/feature/demo", sha)
        local_git(self.repo, "config", "core.repositoryformatversion", "1")
        local_git(self.repo, "config", "extensions.partialClone", "promisor")
        local_git(self.repo, "config", "remote.promisor.url", str(source))
        local_git(self.repo, "config", "remote.promisor.promisor", "true")
        (self.repo / ".git/refs/heads/feature/demo").write_text(sha + "\n", encoding="utf-8")
        with mock.patch.object(policy, "TRANSPORT", "file"):
            self.assertEqual(self.evaluate().kind, "deny")

    def test_untrusted_config_permissions_denied(self):
        os.chmod(self.config, 0o666)
        self.assertEqual(self.evaluate().kind, "deny")

    def test_invalid_json_denied(self):
        self.config.write_text('{"repositories": []}', encoding="utf-8")
        self.assertEqual(self.evaluate().kind, "deny")

    def write_allowlist(self, lines):
        self.config.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.chmod(self.config, 0o600)

    def entry(self, trailing=""):
        return json.dumps({"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe"}) + trailing

    def test_whole_line_comments_are_allowed(self):
        self.write_allowlist(['// note', '{"version": 1, "allowList": [', '  // why this repository', "  " + self.entry(), "]}"])
        self.assertEqual(self.evaluate().kind, "allow")

    def test_commented_out_entry_is_not_active(self):
        self.write_allowlist(['{"version": 1, "allowList": [', "  // " + self.entry(), "]}"])
        self.assertEqual(self.evaluate().kind, "deny")

    def test_double_slash_inside_a_value_is_kept(self):
        path = f"{self.repo}//.git"
        self.write_allowlist(['{"version": 1, "allowList": [', json.dumps({"gitCommonDir": path, "github": "Example/Safe"}), "]}"])
        self.assertEqual(self.evaluate().kind, "allow")

    def test_other_comment_forms_are_denied(self):
        for lines in (
            ['{"version": 1, "allowList": [', self.entry(" // trailing"), "]}"],
            ['/* block */ {"version": 1, "allowList": [', self.entry(), "]}"],
            ['{"version": 1, "allowList": [', self.entry(","), "]}"],
        ):
            self.write_allowlist(lines)
            self.assertEqual(self.evaluate().kind, "deny", lines)

    def test_private_root_ignores_tmpdir(self):
        with mock.patch.dict(os.environ, {"TMPDIR": str(self.root)}):
            root = policy.private_root()
        self.assertTrue(root.is_dir())
        self.assertNotEqual(root, self.root)
        self.assertTrue(str(root).startswith("/var/folders/"))

    def test_sigterm_is_handled(self):
        with mock.patch.object(policy.signal, "signal") as handler:
            with mock.patch.object(sys, "argv", ["cc-safe-push", "--force"]):
                with contextlib.redirect_stderr(io.StringIO()):
                    policy.main()
        self.assertEqual(handler.call_args.args[0], policy.signal.SIGTERM)
        with self.assertRaises(SystemExit):
            handler.call_args.args[1](None, None)

    def test_missing_allowlist_denied(self):
        self.config.unlink()
        self.assertEqual(self.evaluate().kind, "deny")

    def test_removed_clone_does_not_deny_other_repositories(self):
        self.set_allowlist([
            {"gitCommonDir": str(self.repo / ".git"), "github": "Example/Safe"},
            {"gitCommonDir": str(self.root / "gone/.git"), "github": "Example/Gone"},
        ])
        self.assertEqual(self.evaluate().kind, "allow")

    def test_git_errors_do_not_quote_linked_files(self):
        for name in ("shallow", "packed-refs"):
            self.link_into_git_dir(name)
            self.assertNotIn("CANARY", self.evaluate().reason, name)
            (self.repo / ".git" / name).unlink()

    def test_reject_all_extra_arguments(self):
        for arg in ("--force", "--mirror", "origin", "HEAD:refs/heads/main", "--tags", "--hook"):
            with mock.patch.object(sys, "argv", ["cc-safe-push", arg]):
                with mock.patch.object(policy, "execute") as execute:
                    with contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(policy.main(), policy.EXIT_DENIED)
            execute.assert_not_called()

    def test_clean_env_ignores_git_command_injection(self):
        with mock.patch.dict(os.environ, {"GIT_SSH_COMMAND": "sh -c 'evil'", "GIT_CONFIG_COUNT": "1", "GIT_DIR": "/tmp/x", "PATH": "/tmp/hijack"}):
            env = policy.clean_env(policy.user_home())
        self.assertEqual(env["PATH"], "/usr/bin:/bin")
        self.assertNotIn("GIT_CONFIG_COUNT", env)
        self.assertNotIn("GIT_DIR", env)
        self.assertNotIn("evil", env["GIT_SSH_COMMAND"])

    def test_ssh_command_is_accepted_by_ssh(self):
        home = Path("/Users/some one")
        cp = subprocess.run(["/bin/sh", "-c", policy.ssh_command(home) + " -G github.com"], capture_output=True, text=True)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        options = dict(line.split(" ", 1) for line in cp.stdout.splitlines() if " " in line)
        self.assertEqual(options["identityagent"], str(policy.agent_socket(home)))
        self.assertEqual(options["userknownhostsfile"], str(home / ".ssh/known_hosts"))
        self.assertEqual(options["identityfile"], "none")
        self.assertEqual(options["batchmode"], "yes")
        self.assertNotIn("proxycommand", options)
        self.assertEqual(options["controlmaster"], "false")

    def test_ssh_command_can_share_one_connection(self):
        # base の確認と push で、SSH の接続（1Password の承認）を 1 本にまとめる。
        home, control = Path("/Users/some one"), Path("/private/var/folders/x/T/cc-safe-push.ssh.abc")
        cp = subprocess.run(["/bin/sh", "-c", policy.ssh_command(home, control) + " -G github.com"],
                            capture_output=True, text=True)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        options = dict(line.split(" ", 1) for line in cp.stdout.splitlines() if " " in line)
        self.assertEqual(options["controlmaster"], "auto")
        self.assertEqual(options["controlpath"], str(control / "cm"))
        self.assertEqual(options["controlpersist"], str(policy.CONTROL_PERSIST))


class ProductionAllowlistTests(Base):
    """root 所有の確認は本番のパスでしか動かないので、lstat の結果だけを差し替える。"""

    FILE = stat.S_IFREG | 0o644
    DIR = stat.S_IFDIR | 0o755
    USER = 501

    def evaluate_as_production(self, overrides=None):
        def fake_lstat(path):
            mode, uid = (overrides or {}).get(path, (self.FILE if path == self.config else self.DIR, 0))
            return SimpleNamespace(st_mode=mode, st_uid=uid)
        with mock.patch.object(policy, "CONFIG", self.config):
            with mock.patch.object(policy.Path, "lstat", autospec=True, side_effect=fake_lstat):
                return policy.evaluate(self.repo, self.config)

    def test_root_owned_allowlist_is_accepted(self):
        self.assertEqual(self.evaluate_as_production().kind, "allow")

    def test_allowlist_not_owned_by_root_denied(self):
        d = self.evaluate_as_production({self.config: (self.FILE, self.USER)})
        self.assertEqual(d.kind, "deny")
        self.assertIn("owned by root", d.reason)

    def test_unsafe_allowlist_file_denied(self):
        for mode in (stat.S_IFLNK | 0o755, stat.S_IFREG | 0o664, stat.S_IFREG | 0o666):
            self.assertEqual(self.evaluate_as_production({self.config: (mode, 0)}).kind, "deny", oct(mode))

    def test_unsafe_parent_directory_denied(self):
        unsafe = ((self.DIR, self.USER), (stat.S_IFDIR | 0o775, 0), (stat.S_IFDIR | 0o777, 0), (stat.S_IFLNK | 0o755, 0))
        for parent in (self.config.parent, Path("/")):
            for entry in unsafe:
                d = self.evaluate_as_production({parent: entry})
                self.assertEqual(d.kind, "deny", (parent, oct(entry[0]), entry[1]))
                self.assertIn("parent directory", d.reason)


class ExecuteTests(Base):
    decision = {"slug": "Example/Safe", "branch": "feature/demo", "sha": "a" * 40, "objects": "/x", "common": "/r/.git"}

    def setUp(self):
        super().setUp()
        self.home = self.root / "home"
        self.home.mkdir()
        self.caches = self.root / "caches"
        self.caches.mkdir()
        for name, value in (("user_home", lambda: self.home), ("private_root", lambda: self.caches),
                            ("verify_not_default_branch", lambda d, control: None),
                            ("verify_base_on_remote", lambda d, base, control=None: None)):
            patcher = mock.patch.object(policy, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def execute(self, kind):
        d = policy.Decision(kind, "reason", **self.decision)
        with mock.patch.object(policy, "evaluate", return_value=d):
            with mock.patch.object(policy, "push", return_value=0) as pushed:
                with contextlib.redirect_stderr(io.StringIO()):
                    return policy.execute(), pushed.called

    def test_approved_head_pushes(self):
        d = policy.Decision("allow", "reason", **self.decision)
        policy.write_approval(self.home, {"version": 1, "git_common_dir": d.common, "github": d.slug,
                                          "branch": d.branch, "head": d.sha, "base": "b" * 40})
        self.assertEqual(self.execute("allow"), (0, True))
        self.assertEqual(list(self.caches.iterdir()), [])

    def test_missing_approval_never_pushes(self):
        self.assertEqual(self.execute("allow"), (policy.EXIT_DENIED, False))

    def test_deny_never_pushes(self):
        self.assertEqual(self.execute("deny"), (policy.EXIT_DENIED, False))


class PushBase(Base):
    """SSH と GitHub だけをローカルの bare リポジトリへの file 転送に置き換える。"""

    def setUp(self):
        super().setUp()
        self.dest = self.root / "dest.git"
        self.other = self.root / "other.git"
        for bare in (self.dest, self.other):
            subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        # git init --bare の HEAD は、実行する環境の init.defaultBranch で変わるので固定する。
        local_git(self.dest, "symbolic-ref", "HEAD", "refs/heads/main")
        # GitHub と同じく、コミットだけの取得（--filter）に応じる。
        local_git(self.dest, "config", "uploadpack.allowFilter", "true")
        self.caches = self.root / "caches"
        self.caches.mkdir()
        for name, value in (("TRANSPORT", "file"), ("private_root", lambda: self.caches), ("remote_url", lambda slug: str(self.dest))):
            patcher = mock.patch.object(policy, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def push(self, cwd=None):
        d = self.evaluate(cwd)
        self.assertEqual(d.kind, "allow", d.reason)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = policy.push(d)
        return rc, out.getvalue() + err.getvalue()


class RealPushTests(PushBase):
    def test_tampered_object_is_not_pushed(self):
        # 判定の後に作業リポジトリの blob の中身を差し替えても、送る前のハッシュの検証で止まり、何も送らない。
        (self.repo / "secret.txt").write_text("real\n", encoding="utf-8")
        local_git(self.repo, "add", "secret.txt")
        local_git(self.repo, "commit", "-q", "-m", "add secret")
        d = self.evaluate()
        blob = local_git(self.repo, "rev-parse", "HEAD:secret.txt")
        scratch = self.root / "scratch"
        subprocess.run(["git", "init", "-q", str(scratch)], check=True)
        fake = subprocess.run(["git", "-C", str(scratch), "hash-object", "-w", "--stdin"], input="TAMPERED\n",
                              capture_output=True, text=True, check=True).stdout.strip()
        target = self.repo / ".git" / "objects" / blob[:2] / blob[2:]
        os.chmod(target, 0o644)
        shutil.copyfile(scratch / ".git" / "objects" / fake[:2] / fake[2:], target)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = policy.push(d)
        self.assertEqual(rc, policy.EXIT_FAILED)
        self.assertIn("verified hashes", err.getvalue())
        self.assertFalse(has_ref(self.dest, "refs/heads/feature/demo"))
        self.assertNotEqual(subprocess.run(["git", "-C", str(self.dest), "cat-file", "-e", fake]).returncode, 0)
        self.assertEqual(list(self.caches.iterdir()), [])

    def test_pushes_only_the_current_branch(self):
        local_git(self.repo, "tag", "-a", "v1", "-m", "v1")
        local_git(self.repo, "branch", "feature/other")
        self.assertEqual(self.push()[0], 0)
        self.assertEqual(local_git(self.dest, "for-each-ref", "--format=%(refname)"), "refs/heads/feature/demo")
        self.assertEqual(local_git(self.dest, "rev-parse", "feature/demo"), local_git(self.repo, "rev-parse", "HEAD"))
        self.assertEqual(list(self.caches.iterdir()), [])

    def test_second_push_is_a_fast_forward(self):
        self.push()
        local_git(self.repo, "commit", "--allow-empty", "-m", "more")
        self.assertEqual(self.push()[0], 0)
        self.assertEqual(local_git(self.dest, "rev-parse", "feature/demo"), local_git(self.repo, "rev-parse", "HEAD"))

    def test_push_from_worktree(self):
        wt = self.root / "worktree"
        local_git(self.repo, "worktree", "add", "-b", "feature/worktree", str(wt))
        self.assertEqual(self.push(wt)[0], 0)
        self.assertTrue(has_ref(self.dest, "refs/heads/feature/worktree"))

    def test_repository_config_and_hooks_are_ignored(self):
        marker = self.root / "hook-ran"
        included = self.root / "included"
        included.write_text(f'[url "{self.other}"]\n\tpushInsteadOf = {self.dest}\n', encoding="utf-8")
        local_git(self.repo, "config", f"url.{self.other}.pushInsteadOf", str(self.dest))
        local_git(self.repo, "config", f"url.{self.other}.insteadOf", str(self.dest))
        local_git(self.repo, "config", f"remote.{self.dest}.pushurl", str(self.other))
        local_git(self.repo, "config", "include.path", str(included))
        for hook in ("pre-push", "reference-transaction"):
            path = self.repo / ".git/hooks" / hook
            path.write_text(f'#!/bin/sh\ntouch "{marker}"\n', encoding="utf-8")
            path.chmod(0o755)
        self.assertEqual(self.push()[0], 0)
        self.assertTrue(has_ref(self.dest, "refs/heads/feature/demo"))
        self.assertFalse(has_ref(self.other, "refs/heads/feature/demo"))
        self.assertFalse(marker.exists())

    def test_config_changed_after_the_decision_is_ignored(self):
        d = self.evaluate()
        local_git(self.repo, "config", f"url.{self.other}.pushInsteadOf", str(self.dest))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(policy.push(d), 0)
        self.assertFalse(has_ref(self.other, "refs/heads/feature/demo"))

    def test_commit_is_the_one_that_was_decided(self):
        d = self.evaluate()
        local_git(self.repo, "commit", "--allow-empty", "-m", "later")
        with contextlib.redirect_stdout(io.StringIO()):
            policy.push(d)
        self.assertEqual(local_git(self.dest, "rev-parse", "feature/demo"), d.sha)

    def test_working_repository_is_not_written(self):
        config = (self.repo / ".git/config").read_bytes()
        refs = local_git(self.repo, "for-each-ref")
        self.push()
        self.assertEqual((self.repo / ".git/config").read_bytes(), config)
        self.assertEqual(local_git(self.repo, "for-each-ref"), refs)

    def test_non_fast_forward_is_rejected(self):
        self.push()
        clone = self.root / "clone"
        subprocess.run(["git", "clone", "-q", "-b", "feature/demo", str(self.dest), str(clone)], check=True)
        local_git(clone, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "--allow-empty", "-m", "theirs")
        local_git(clone, "push", "-q", "origin", "feature/demo")
        remote = local_git(self.dest, "rev-parse", "feature/demo")
        local_git(self.repo, "commit", "--allow-empty", "-m", "ours")
        rc, output = self.push()
        self.assertEqual(rc, policy.EXIT_FAILED)
        self.assertIn("new commits", output)
        self.assertEqual(local_git(self.dest, "rev-parse", "feature/demo"), remote)

    def test_termination_removes_the_private_repository(self):
        d = self.evaluate()
        with mock.patch.object(policy, "run", side_effect=SystemExit(1)):
            with self.assertRaises(SystemExit):
                policy.push(d)
        self.assertEqual(list(self.caches.iterdir()), [])

    def test_failure_output_is_fixed_text(self):
        d = self.evaluate()
        result = subprocess.CompletedProcess([], 128, "", "fatal: CANARY-LINE-1234\n")
        with mock.patch.object(policy, "run", side_effect=[subprocess.CompletedProcess([], 0, "", ""), result]):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(policy.push(d), policy.EXIT_FAILED)
        self.assertNotIn("CANARY", err.getvalue())

    def test_unwritable_private_root_is_reported_without_a_traceback(self):
        d = self.evaluate()
        err = io.StringIO()
        with mock.patch.object(policy.tempfile, "mkdtemp", side_effect=PermissionError(1, "Operation not permitted")):
            with contextlib.redirect_stderr(err):
                self.assertEqual(policy.push(d), policy.EXIT_FAILED)
        self.assertIn("run cc-safe-push alone", err.getvalue())

    def test_refused_transport_does_not_push(self):
        with mock.patch.object(policy, "TRANSPORT", "ssh"):
            self.assertEqual(self.push()[0], policy.EXIT_FAILED)
        self.assertFalse(has_ref(self.dest, "refs/heads/feature/demo"))


class RemoteCheckBase(PushBase):
    """承認の記録を書いて execute() を動かす補助。push の前の確認のテストが使う。"""

    def setUp(self):
        super().setUp()
        self.home = self.root / "home"
        self.home.mkdir()
        self.init = local_git(self.repo, "rev-parse", "HEAD")

    def commit(self, message):
        local_git(self.repo, "commit", "-q", "--allow-empty", "-m", message)
        return local_git(self.repo, "rev-parse", "HEAD")

    def publish(self, sha, ref="refs/heads/main"):
        local_git(self.repo, "push", "-q", "--force", str(self.dest), f"{sha}:{ref}")

    def approve_and_execute(self, base):
        d = self.evaluate()
        policy.write_approval(self.home, {"version": 1, "git_common_dir": d.common, "github": d.slug,
                                          "branch": d.branch, "head": d.sha, "base": base})
        return self.execute_here()

    def execute_here(self):
        real_evaluate = policy.evaluate
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(policy, "evaluate", lambda cwd: real_evaluate(cwd, self.config)), \
                mock.patch.object(policy, "user_home", lambda: self.home), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            cwd = os.getcwd()
            os.chdir(self.repo)
            try:
                rc = policy.execute()
            finally:
                os.chdir(cwd)
        return rc, out.getvalue() + err.getvalue()


class BaseCheckTests(RemoteCheckBase):
    """push の前に、レビューの範囲の base が GitHub（ここでは dest）にあることを確かめる。"""

    def test_base_on_the_remote_default_branch_pushes(self):
        self.publish(self.init)
        head = self.commit("feature")
        self.assertEqual(self.approve_and_execute(self.init)[0], 0)
        self.assertEqual(local_git(self.dest, "rev-parse", "feature/demo"), head)
        self.assertEqual(list(self.caches.iterdir()), [])

    def test_base_at_the_remote_branch_tip_pushes(self):
        self.publish(self.init)
        first = self.commit("first")
        self.assertEqual(self.approve_and_execute(self.init)[0], 0)
        second = self.commit("second")
        self.assertEqual(self.approve_and_execute(first)[0], 0)
        self.assertEqual(local_git(self.dest, "rev-parse", "feature/demo"), second)

    def test_base_missing_on_remote_is_denied(self):
        self.publish(self.init)
        local_only = self.commit("local only")
        self.commit("feature")
        local_git(self.repo, "update-ref", "refs/remotes/origin/main", local_only)
        rc, output = self.approve_and_execute(local_only)
        self.assertEqual(rc, policy.EXIT_DENIED, output)
        self.assertIn("open the push review again", output)
        self.assertFalse(has_ref(self.dest, "refs/heads/feature/demo"))

    def test_base_check_ignores_local_objects(self):
        self.publish(self.init)
        local_only = self.commit("local only")
        self.commit("feature")
        self.assertEqual(self.approve_and_execute(local_only)[0], policy.EXIT_DENIED)

    def test_base_removed_from_remote_is_denied(self):
        self.publish(self.init)
        base = self.commit("base")
        self.publish(base)
        self.commit("feature")
        self.publish(self.init)
        self.assertEqual(self.approve_and_execute(base)[0], policy.EXIT_DENIED)
        self.assertFalse(has_ref(self.dest, "refs/heads/feature/demo"))

    def test_unreadable_remote_fails(self):
        self.publish(self.init)
        self.commit("feature")
        with mock.patch.object(policy, "remote_url", lambda slug: str(self.root / "missing.git")):
            rc, output = self.approve_and_execute(self.init)
        self.assertEqual(rc, policy.EXIT_FAILED)
        self.assertIn("PUSH FAILED: could not read the remote branches", output)

    def test_base_check_does_not_write_the_working_repository(self):
        self.publish(self.init)
        self.commit("feature")
        git_dir = self.repo / ".git"

        def snapshot():
            return sorted((str(p.relative_to(git_dir)), p.lstat().st_mtime_ns) for p in git_dir.rglob("*"))

        before = snapshot()
        policy.verify_base_on_remote(self.evaluate(), self.init)
        self.assertEqual(snapshot(), before)
        self.assertEqual(list(self.caches.iterdir()), [])

    def test_base_check_reports_an_unreadable_remote(self):
        # execute() では既定のブランチの確認が先に失敗するので、base の確認を直接呼ぶ。
        self.publish(self.init)
        with mock.patch.object(policy, "remote_url", lambda slug: str(self.root / "missing.git")):
            with self.assertRaises(policy.RemoteError):
                policy.verify_base_on_remote(self.evaluate(), self.init)


class DefaultBranchTests(RemoteCheckBase):
    """push の前に GitHub（ここでは dest）の既定のブランチを読み、送り先がそのブランチなら push しない。"""

    UNDETERMINED = "cannot determine the default branch on GitHub"
    SHA = "0123456789abcdef0123456789abcdef01234567"

    def set_default(self, ref):
        local_git(self.dest, "symbolic-ref", "HEAD", ref)

    def dest_refs(self):
        return local_git(self.dest, "for-each-ref", "--format=%(refname) %(objectname)")

    def assert_not_pushed(self, result, before, code, text):
        rc, output = result
        self.assertEqual(rc, code, output)
        self.assertIn(text, output)
        self.assertEqual(self.dest_refs(), before)

    @contextlib.contextmanager
    def patched_run(self, ls_remote=None):
        """run の呼び出しを（引数, control）で記録する。ls_remote を渡すと、ls-remote だけをその結果か例外にする。"""
        calls = []
        real_run = policy.run

        def fake(cwd, *args, **kwargs):
            calls.append((args, kwargs.get("control")))
            if ls_remote is not None and "ls-remote" in args:
                if isinstance(ls_remote, BaseException):
                    raise ls_remote
                return ls_remote
            return real_run(cwd, *args, **kwargs)

        with mock.patch.object(policy, "run", fake):
            yield calls

    def test_default_branch_on_the_remote_is_denied(self):
        self.publish(self.init, "refs/heads/feature/demo")
        self.set_default("refs/heads/feature/demo")
        self.commit("feature")
        before = self.dest_refs()
        self.assert_not_pushed(self.approve_and_execute(self.init), before, policy.EXIT_DENIED,
                               "DENIED: protected destination branch: feature/demo (the default branch on GitHub)")

    def test_default_branch_match_ignores_case(self):
        # Develop は作業リポジトリだけに、develop は dest だけに作る。大文字・小文字を区別しないボリュームのため。
        self.publish(self.init, "refs/heads/develop")
        self.set_default("refs/heads/develop")
        local_git(self.repo, "switch", "-q", "-c", "Develop")
        self.commit("feature")
        before = self.dest_refs()
        self.assert_not_pushed(self.approve_and_execute(self.init), before, policy.EXIT_DENIED,
                               "DENIED: protected destination branch: Develop (the default branch on GitHub)")

    def test_default_branch_match_ignores_case_on_the_remote_side(self):
        # 上と逆向き。GitHub から読んだ名前の casefold() も効くことを確かめる。Develop は dest だけに作る。
        self.publish(self.init, "refs/heads/Develop")
        self.set_default("refs/heads/Develop")
        local_git(self.repo, "switch", "-q", "-c", "develop")
        self.commit("feature")
        before = self.dest_refs()
        self.assert_not_pushed(self.approve_and_execute(self.init), before, policy.EXIT_DENIED,
                               "DENIED: protected destination branch: develop (the default branch on GitHub)")

    def test_undetermined_default_branch_is_denied(self):
        self.publish(self.init)
        self.commit("feature")
        for name, setup in (("missing", lambda: self.set_default("refs/heads/missing")),
                            ("detached", lambda: local_git(self.dest, "update-ref", "--no-deref", "HEAD", self.init))):
            with self.subTest(name):
                setup()
                before = self.dest_refs()
                self.assert_not_pushed(self.approve_and_execute(self.init), before, policy.EXIT_DENIED,
                                       "DENIED: " + self.UNDETERMINED)

    def test_retry_after_undetermined_default_branch_needs_no_new_review(self):
        # crit-review のスキルは、GitHub の設定が直れば、レビューを開き直さずに再実行できると案内する。
        # 拒否のときに承認の記録が消えないことを確かめる。
        self.publish(self.init)
        head = self.commit("feature")
        local_git(self.dest, "update-ref", "--no-deref", "HEAD", self.init)
        before = self.dest_refs()
        self.assert_not_pushed(self.approve_and_execute(self.init), before, policy.EXIT_DENIED,
                               "DENIED: " + self.UNDETERMINED)
        self.set_default("refs/heads/main")
        rc, output = self.execute_here()
        self.assertEqual(rc, 0, output)
        self.assertEqual(local_git(self.dest, "rev-parse", "refs/heads/feature/demo"), head)

    def test_only_one_symref_line_for_head_is_accepted(self):
        sha = self.SHA
        blocked = [
            b"",
            f"{sha}\tHEAD\n".encode(),
            b"ref: refs/heads/a\tHEAD\nref: refs/heads/b\tHEAD\n",
            b"ref: refs/heads/a\tHEAD\nref: refs/heads/a\tHEAD\n",
            b"ref: refs/heads/a\tHEAD\nref: refs/tags/a\tHEAD\n",
            b"ref: refs/heads/a\trefs/heads/x/HEAD\n",
            b"ref: refs/tags/a\tHEAD\n",
            b"ref: refs/heads/\tHEAD\n",
            b"ref: refs/heads/a HEAD\n",
            b"ref: refs/heads/a\tb\tHEAD\n",
            b"ref: refs/heads/a\tHEAD\r\n",
            b"ref: refs/heads/\xff\tHEAD\n",
        ]
        for raw in blocked:
            with self.subTest(raw=raw):
                with self.assertRaises(policy.PolicyError) as cm:
                    policy.parse_default_branch(raw)
                self.assertEqual(str(cm.exception), self.UNDETERMINED)
        readable = [
            (f"ref: refs/heads/a\tHEAD\n{sha}\tHEAD\n{sha}\trefs/heads/x/HEAD\n".encode(), "a"),
            (b"ref: refs/heads/x/HEAD\tHEAD\n", "x/HEAD"),
            ("ref: refs/heads/開発\tHEAD\n".encode(), "開発"),
        ]
        for raw, name in readable:
            with self.subTest(raw=raw):
                self.assertEqual(policy.parse_default_branch(raw), name)

    def test_default_branch_read_failure_stops_the_push(self):
        self.publish(self.init)
        self.commit("feature")
        well_formed = subprocess.CompletedProcess([], 128, b"ref: refs/heads/main\tHEAD\n", b"")
        for effect in (subprocess.TimeoutExpired("git", 1), OSError("cannot run git"), well_formed):
            with self.subTest(type(effect).__name__):
                before = self.dest_refs()
                with self.patched_run(ls_remote=effect):
                    result = self.approve_and_execute(self.init)
                self.assert_not_pushed(result, before, policy.EXIT_FAILED, policy.REMOTE_UNREADABLE)

    def test_default_branch_is_read_before_the_base(self):
        self.publish(self.init)
        self.commit("feature")
        with self.patched_run() as calls:
            rc, output = self.approve_and_execute(self.init)
        self.assertEqual(rc, 0, output)

        def only(predicate):
            found = [i for i, (args, _) in enumerate(calls) if predicate(args)]
            self.assertEqual(len(found), 1, calls)
            return found[0]

        url = str(self.dest)
        ls_remote = only(lambda args: "ls-remote" in args)
        fetch = only(lambda args: "fetch" in args)
        push = only(lambda args: "push" in args)
        self.assertLess(ls_remote, fetch)
        self.assertLess(fetch, push)
        controls = {calls[i][1] for i in (ls_remote, fetch, push)}
        self.assertEqual(len(controls), 1, calls)
        self.assertIsNotNone(controls.pop())
        self.assertEqual(calls[ls_remote][0], ("ls-remote", "--symref", "--", url, "HEAD"))
        self.assertEqual(calls[only(lambda args: args[:2] == ("config", "remote.check.url"))][0][2], url)
        self.assertIn(url, calls[push][0])

    def test_default_branch_is_not_read_without_approval(self):
        self.publish(self.init)
        self.commit("feature")
        for name, text in (("no approval", policy.NO_APPROVAL), ("main", "protected destination branch: main")):
            with self.subTest(name):
                if name == "main":
                    local_git(self.repo, "switch", "-q", "-c", "main")
                with self.patched_run() as calls:
                    rc, output = self.execute_here()
                self.assertEqual(rc, policy.EXIT_DENIED, output)
                self.assertIn(text, output)
                self.assertFalse([args for args, _ in calls if "ls-remote" in args])

    def test_default_branch_comes_from_the_remote(self):
        # 作業リポジトリの origin/HEAD は sandbox から書けるので、送り先の判定に使わない。
        self.publish(self.init)
        local_git(self.repo, "update-ref", "refs/remotes/origin/feature/demo", self.init)
        local_git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/feature/demo")
        head = self.commit("feature")
        rc, output = self.approve_and_execute(self.init)
        self.assertEqual(rc, 0, output)
        self.assertEqual(local_git(self.dest, "rev-parse", "refs/heads/feature/demo"), head)

    def test_default_branch_query_ignores_a_repository_above_it(self):
        # 一時ディレクトリの上の階層にリポジトリがあっても、その設定（URL の書き換え）で問い合わせ先を変えさせない。
        # 書き換え先の other の既定のブランチは main なので、設定を読むと、既定のブランチへの push が通ってしまう。
        self.publish(self.init, "refs/heads/feature/demo")
        self.set_default("refs/heads/feature/demo")
        local_git(self.repo, "push", "-q", str(self.other), f"{self.init}:refs/heads/main")
        local_git(self.other, "symbolic-ref", "HEAD", "refs/heads/main")
        subprocess.run(["git", "init", "-q", str(self.caches)], check=True)
        local_git(self.caches, "config", f"url.{self.other}.insteadOf", str(self.dest))
        self.commit("feature")
        before = self.dest_refs()
        self.assert_not_pushed(self.approve_and_execute(self.init), before, policy.EXIT_DENIED,
                               "DENIED: protected destination branch: feature/demo (the default branch on GitHub)")

    def test_similar_names_are_pushed(self):
        self.publish(self.init, "refs/heads/x/HEAD")
        # 送り先が既定のブランチの名前で終わる・始まる、既定のブランチが送り先の名前で終わる、の 3 通り。
        for default, branch in (("develop", "feature/develop"), ("develop", "develop-2"), ("feature/develop", "develop")):
            with self.subTest(default=default, branch=branch):
                self.publish(self.init, f"refs/heads/{default}")
                self.set_default(f"refs/heads/{default}")
                local_git(self.repo, "switch", "-q", "-c", branch, self.init)
                head = self.commit(branch)
                rc, output = self.approve_and_execute(self.init)
                self.assertEqual(rc, 0, output)
                self.assertEqual(local_git(self.dest, "rev-parse", f"refs/heads/{branch}"), head)


class ApprovalTests(Base):
    """Crit の push のレビューの承認の記録（~/.cc-crit/approvals）の読み書きと照合。"""

    def setUp(self):
        super().setUp()
        self.home = self.root / "home"
        self.home.mkdir()

    def record(self, d, **changes):
        return {"version": 1, "git_common_dir": d.common, "github": d.slug, "branch": d.branch,
                "head": d.sha, "base": "0" * 40, "pr": None,
                "approved_at": "2026-11-30T00:00:00+00:00", "crit_session": "abcdefabcdef", **changes}

    def approve(self, d, **changes):
        return policy.write_approval(self.home, self.record(d, **changes))

    def plant(self, d, data):
        # ラッパーを通さずに、このブランチの記録の場所へ書く。
        adir = policy.approvals_dir(self.home)
        adir.mkdir(parents=True, exist_ok=True)
        os.chmod(adir.parent, 0o700)
        os.chmod(adir, 0o700)
        path = adir / (policy.approval_key(d.common, d.branch) + ".json")
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        os.chmod(path, 0o600)
        return path

    def assert_denied(self, d):
        with self.assertRaises(policy.PolicyError):
            policy.check_approval(policy.load_approval(self.home, d), d)

    def test_record_that_cannot_be_removed_is_a_policy_error(self):
        # traceback で落ちずに拒否にする。記録の場所がディレクトリなど。
        d = self.evaluate()
        path = self.plant(d, {})
        os.unlink(path)
        path.mkdir()
        with self.assertRaises(policy.PolicyError):
            policy.discard_approval(self.home, d)
        policy.discard_approval(self.root / "nohome", d)

    def test_written_record_is_read_back(self):
        d = self.evaluate()
        self.assertEqual(d.common, str((self.repo / ".git").resolve()))
        path = self.approve(d)
        self.assertEqual(path.parent, policy.approvals_dir(self.home))
        record = policy.load_approval(self.home, d)
        policy.check_approval(record, d)
        self.assertEqual((record["head"], record["branch"]), (d.sha, "feature/demo"))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(policy.approvals_dir(self.home).stat().st_mode), 0o700)

    def test_missing_record_is_denied(self):
        self.assert_denied(self.evaluate())

    def test_other_head_is_denied(self):
        self.approve(self.evaluate())
        local_git(self.repo, "commit", "--allow-empty", "-m", "more")
        self.assert_denied(self.evaluate())

    def test_other_repository_is_denied(self):
        d = self.evaluate()
        for changes in ({"git_common_dir": "/elsewhere/.git"}, {"github": "Example/Other"}, {"branch": "feature/other"}):
            with self.subTest(changes=changes):
                self.plant(d, self.record(d, **changes))
                self.assert_denied(d)

    def test_version_mismatch_is_denied(self):
        d = self.evaluate()
        self.plant(d, self.record(d, version=2))
        self.assert_denied(d)

    def test_malformed_record_is_denied(self):
        d = self.evaluate()
        for data in ("not json", "[]", self.record(d, base="0" * 39), self.record(d, base="G" * 40)):
            with self.subTest(data=data):
                self.plant(d, data)
                self.assert_denied(d)

    def test_branches_have_separate_records(self):
        first = self.evaluate()
        self.approve(first)
        wt = self.root / "worktree"
        local_git(self.repo, "worktree", "add", "-b", "feature/other", str(wt))
        second = self.evaluate(wt)
        self.approve(second)
        for d in (first, second):
            policy.check_approval(policy.load_approval(self.home, d), d)
        self.assertEqual(len(list(policy.approvals_dir(self.home).glob("*.json"))), 2)

    def test_symlinked_record_is_denied(self):
        d = self.evaluate()
        path = self.approve(d)
        real = self.root / "real.json"
        real.write_bytes(path.read_bytes())
        os.chmod(real, 0o600)
        path.unlink()
        path.symlink_to(real)
        self.assert_denied(d)

    def test_hard_linked_record_is_denied(self):
        d = self.evaluate()
        path = self.approve(d)
        os.link(path, self.root / "second-link.json")
        self.assert_denied(d)

    def test_record_owned_by_someone_else_is_denied(self):
        d = self.evaluate()
        self.approve(d)
        real_fstat = os.fstat

        def other_owner(fd):
            st = real_fstat(fd)
            return os.stat_result((st.st_mode, st.st_ino, st.st_dev, st.st_nlink, st.st_uid + 1, *st[5:]))

        with mock.patch.object(os, "fstat", other_owner):
            self.assert_denied(d)

    def test_symlinked_approvals_directory_is_denied(self):
        d = self.evaluate()
        self.approve(d)
        adir = policy.approvals_dir(self.home)
        moved = self.root / "elsewhere"
        os.rename(adir, moved)
        adir.symlink_to(moved)
        self.assert_denied(d)

    def test_group_writable_directory_is_denied(self):
        d = self.evaluate()
        self.approve(d)
        for directory in (policy.approvals_dir(self.home), policy.approvals_dir(self.home).parent):
            with self.subTest(directory=directory):
                os.chmod(directory, 0o770)
                self.assert_denied(d)
                os.chmod(directory, 0o700)

    def test_write_does_not_follow_a_planted_symlink(self):
        d = self.evaluate()
        adir = policy.approvals_dir(self.home)
        adir.mkdir(parents=True)
        # umask が 002 でも、グループが書けるディレクトリとして拒否されないように。
        os.chmod(adir.parent, 0o700)
        os.chmod(adir, 0o700)
        victim = self.root / "victim.txt"
        victim.write_text("keep\n", encoding="utf-8")
        (adir / (policy.approval_key(d.common, d.branch) + ".json")).symlink_to(victim)
        self.approve(d)
        self.assertEqual(victim.read_text(encoding="utf-8"), "keep\n")
        policy.check_approval(policy.load_approval(self.home, d), d)

    def test_write_refuses_a_symlinked_directory(self):
        d = self.evaluate()
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        (self.home / ".cc-crit").mkdir()
        policy.approvals_dir(self.home).symlink_to(elsewhere)
        with self.assertRaises(policy.PolicyError):
            self.approve(d)
        self.assertEqual(list(elsewhere.iterdir()), [])


CLT = "/Library/Developer/CommandLineTools/usr/bin"


class InterpreterTests(unittest.TestCase):
    """xcrun の shim と呼び出し元の環境変数に、実行されるプログラムを左右させない。"""

    def test_shebang_clears_env_and_skips_xcrun(self):
        self.assertEqual(FILE.read_text(encoding="utf-8").splitlines()[0], f"#!/usr/bin/env -i {CLT}/python3 -I")

    def test_git_skips_xcrun(self):
        self.assertEqual(policy.GIT, f"{CLT}/git")

    def test_ignores_caller_developer_dir(self):
        with tempfile.TemporaryDirectory(prefix="claude-push-") as tmp:
            copy = Path(tmp) / "cc-safe-push"
            copy.write_bytes(FILE.read_bytes())
            copy.chmod(0o755)
            cp = subprocess.run([str(copy), "bogus"], capture_output=True, text=True, cwd=tmp,
                                env={"DEVELOPER_DIR": "/nonexistent", "PATH": "/usr/bin:/bin"})
        self.assertNotIn("xcrun", cp.stderr)
        self.assertEqual(cp.returncode, policy.EXIT_DENIED)
        self.assertIn("DENIED: no arguments allowed", cp.stderr)


if __name__ == "__main__":
    unittest.main()
