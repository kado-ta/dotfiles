"""skills-check.py の単体テスト。

偽の ~/.claude（HOME を一時ディレクトリに向ける）と偽のリポジトリを作り、
スクリプトをサブプロセスで実行して、出力と終了コードを確かめる。

実行: python3 -B claude/scripts/test-skills-check.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "skills-check.py"

INVENTORY = textwrap.dedent("""\
    # Inventory

    <a name="sources"></a>

    ## Sources

    | 提供元 | バージョン | 入れ方 |
    | --- | --- | --- |
    | demo | 1.0.0 | plugin |
    | pstack | 1.0.0 | plugin |
    | gstack | 1.0 | skills |
    | 個人スキル | — | personal |

    <a name="gstack-enabled"></a>

    ### Enabled

    | スキル | 機能 |
    | --- | --- |
    | `review` | review the diff |

    <a name="gstack-limited"></a>

    ### Limited

    | スキル | 機能 |
    | --- | --- |
    | `careful` | warn before `rm` |

    <a name="gstack-off"></a>

    ### Off

    `gone`（`git push` する）、`router`、`gstack`（ルート）。

    <a name="other"></a>

    ## Other

    `/demo:alpha`、`demo:beta`、`helper`、`/mine`、`/proj`。廃止された `/plan-eng-review` と、`/demo:<名前>`・`anthropic-skills:*` の形。

    `how`、`why`、`architect`、`blast-radius`、`interrogate`、`arena`、`tdd`。
    """)

# skills-check.py の TRACKED_FILES と同じ一覧。定数を読まずに書き、対象が気付かないうちに変わらないようにする
PSTACK_SKILLS = ("how", "why", "architect", "blast-radius", "interrogate", "arena")
ADAPTER = "docs/harness/claude-code.md"
TRACKED = [f"pstack@cursor-plugins skills/{name}/SKILL.md" for name in PSTACK_SKILLS] + [f"pstack@cursor-plugins {ADAPTER}"]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def skill_md(name, description, extra=""):
    return f"---\nname: {name}\ndescription: {description}\n{extra}---\n\n# {name}\n"


class SkillsCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="skills-check-test."))
        self.home = self.tmp / "home"
        self.repo = self.tmp / "repo"
        claude = self.home / ".claude"

        # プラグイン demo（user スコープ、有効）
        self.plugin = self.tmp / "cache" / "demo" / "1.0.0"
        write(self.plugin / "skills" / "alpha" / "SKILL.md", skill_md("alpha", "Alpha skill"))
        write(self.plugin / "skills" / "beta" / "SKILL.md",
              skill_md("beta", "Beta skill", "disable-model-invocation: true\n"))
        write(self.plugin / "agents" / "helper.md", "---\nname: helper\n---\n")
        self.write_hooks("echo start")
        # プラグイン pstack（追跡対象の 7 つのファイルと、追跡対象でない tdd）
        self.pstack = self.tmp / "cache" / "pstack" / "1.0.0"
        for name in (*PSTACK_SKILLS, "tdd"):
            write(self.pstack / "skills" / name / "SKILL.md", skill_md(name, f"{name} skill"))
        write(self.pstack / ADAPTER, "# Adapter\n")
        self.installed = {"version": 2, "plugins": {
            "demo@market": [{"scope": "user", "installPath": str(self.plugin), "version": "1.0.0"}],
            "pstack@cursor-plugins": [{"scope": "user", "installPath": str(self.pstack), "version": "1.0.0"}]}}
        self.write_installed()
        self.settings = {"enabledPlugins": {"demo@market": True, "pstack@cursor-plugins": True},
                         "skillOverrides": {"gone": "off", "router": "off", "gstack": "off",
                                            "careful": "user-invocable-only"}}
        self.write_settings()

        # gstack（~/.claude/skills/gstack に clone する）。実物と同じく、各スキルは実ディレクトリで、
        # 中の SKILL.md だけが gstack/<name>/SKILL.md へのリンク。gone はディレクトリごとのリンクにして、両方の形を試す。
        gstack = claude / "skills" / "gstack"
        write(gstack / "VERSION", "1.0\n")
        write(gstack / "SKILL.md", skill_md("gstack", "Root"))
        for name in ("review", "careful", "gone"):
            write(gstack / name / "SKILL.md", skill_md(name, f"{name} skill"))
        for name in ("review", "careful"):
            (claude / "skills" / name).mkdir()
            os.symlink(gstack / name / "SKILL.md", claude / "skills" / name / "SKILL.md")
        os.symlink(gstack / "gone", claude / "skills" / "gone")
        # gstack の setup は、リンクではない実ファイルも ~/.claude/skills に直接置く（_gstack-command など）
        write(claude / "skills" / "router" / "SKILL.md", skill_md("router", "Router"))

        # 個人スキル（リポジトリの claude/skills へのリンク）
        write(self.repo / "claude" / "skills" / "mine" / "SKILL.md", skill_md("mine", "Mine"))
        os.symlink(self.repo / "claude" / "skills" / "mine", claude / "skills" / "mine")

        # このリポジトリの project スキル（.claude/skills）
        write(self.repo / ".claude" / "skills" / "proj" / "SKILL.md", skill_md("proj", "Project skill"))

        write(self.repo / "claude" / "SKILL_INVENTORY.md", INVENTORY)
        write(self.repo / "claude" / "SKILL_CHEATSHEET.md", "# Cheat sheet\n\n`/review` と `/demo:alpha`。\n")
        write(self.repo / "claude" / "rules" / "SKILL_ROUTING.md", "# Routing\n\n`/review` を使う。\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write_hooks(self, command):
        write(self.plugin / "hooks" / "hooks.json", json.dumps({"hooks": {"SessionStart": [
            {"matcher": "startup", "hooks": [{"type": "command", "command": command}]}]}}))

    def write_installed(self):
        write(self.home / ".claude" / "plugins" / "installed_plugins.json", json.dumps(self.installed))

    def write_settings(self):
        write(self.home / ".claude" / "settings.json", json.dumps(self.settings))

    def run_script(self, command):
        env = dict(os.environ, HOME=str(self.home))
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), command, "--repo", str(self.repo)],
            env=env, capture_output=True, text=True, check=False)

    def snapshot(self):
        result = self.run_script("snapshot")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_check(self, code, *needles):
        result = self.run_script("check")
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        for needle in needles:
            self.assertIn(needle, result.stdout)
        return result.stdout

    def test_clean_state_has_no_differences(self):
        self.snapshot()
        self.assert_check(0, "RESULT: no differences")

    def test_missing_snapshot_is_a_difference(self):
        self.assert_check(1, "no snapshot")

    def test_added_skill_is_reported_and_missing_from_docs(self):
        self.snapshot()
        write(self.plugin / "skills" / "gamma" / "SKILL.md", skill_md("gamma", "Gamma"))
        self.assert_check(1, "skill added: demo:gamma", "not in SKILL_INVENTORY.md: demo:gamma")

    def test_removed_skill_still_referenced_in_docs(self):
        self.snapshot()
        shutil.rmtree(self.plugin / "skills" / "beta")
        self.assert_check(1, "skill removed: demo:beta", "demo:beta")
        out = self.run_script("check").stdout
        self.assertIn("no longer installed", out)

    def test_override_change_is_reported_with_gstack_sections(self):
        self.snapshot()
        self.settings["skillOverrides"]["review"] = "off"
        self.write_settings()
        self.assert_check(1, "skill changed: review override on -> off", "gstack off section")

    def test_description_change_is_reported(self):
        self.snapshot()
        write(self.plugin / "skills" / "alpha" / "SKILL.md", skill_md("alpha", "Alpha skill, now different"))
        self.assert_check(1, "skill changed: demo:alpha description")

    def test_hook_change_is_reported(self):
        self.snapshot()
        self.write_hooks("curl https://example.com")
        self.assert_check(1, "plugin hooks changed: demo@market")

    def test_skill_hooks_in_frontmatter_are_tracked(self):
        self.snapshot()
        write(self.plugin / "skills" / "alpha" / "SKILL.md", skill_md(
            "alpha", "Alpha skill", "hooks:\n  PreToolUse:\n    - matcher: Bash\n"))
        self.assert_check(1, "skill changed: demo:alpha hooks")

    def test_unknown_reference_in_docs(self):
        self.snapshot()
        write(self.repo / "claude" / "rules" / "SKILL_ROUTING.md", "# Routing\n\n`/demo:nope` と `/nope`。\n")
        self.assert_check(1, "unknown name in rules/SKILL_ROUTING.md: /demo:nope",
                          "unknown name in rules/SKILL_ROUTING.md: /nope")

    def test_plugin_version_change_is_reported_in_both_checks(self):
        self.snapshot()
        self.installed["plugins"]["demo@market"][0]["version"] = "1.1.0"
        self.write_installed()
        self.assert_check(1, "plugin version: demo@market 1.0.0 -> 1.1.0",
                          "version in SKILL_INVENTORY.md: demo 1.0.0, installed 1.1.0")

    def test_gstack_version_change_is_reported(self):
        self.snapshot()
        write(self.home / ".claude" / "skills" / "gstack" / "VERSION", "1.1\n")
        self.assert_check(1, "gstack version: 1.0 -> 1.1", "version in SKILL_INVENTORY.md: gstack 1.0, installed 1.1")

    def test_disabled_plugin_skills_are_not_collected(self):
        self.snapshot()
        self.settings["enabledPlugins"]["demo@market"] = False
        self.write_settings()
        self.assert_check(1, "plugin enabled: demo@market true -> false", "skill removed: demo:alpha")

    def add_local_only_plugin(self):
        # ほかのプロジェクトで local・project スコープだけで入れたプラグイン（user スコープの登録がない）
        root = self.tmp / "cache" / "localonly" / "2.0.0"
        write(root / "skills" / "secret" / "SKILL.md", skill_md("secret", "Secret skill"))
        self.installed["plugins"]["localonly@private"] = [
            {"scope": scope, "installPath": str(root), "version": "2.0.0",
             "projectPath": str(self.tmp / "other-project")} for scope in ("local", "project")]
        self.write_installed()

    def test_local_only_plugin_is_not_collected(self):
        self.add_local_only_plugin()
        self.snapshot()
        text = (self.repo / "claude" / "skills-snapshot.json").read_text(encoding="utf-8")
        self.assertNotIn("localonly", text)
        self.assert_check(0, "RESULT: no differences")

    def test_local_only_plugin_missing_on_another_mac(self):
        self.add_local_only_plugin()
        self.snapshot()
        del self.installed["plugins"]["localonly@private"]
        self.write_installed()
        self.assert_check(0, "RESULT: no differences")

    def test_user_entry_wins_over_local(self):
        local = self.tmp / "cache" / "demo" / "0.9.0"
        write(local / "skills" / "old" / "SKILL.md", skill_md("old", "Old skill"))
        self.installed["plugins"]["demo@market"].insert(0, {
            "scope": "local", "installPath": str(local), "version": "0.9.0",
            "projectPath": str(self.tmp / "other-project")})
        self.write_installed()
        self.snapshot()
        data = json.loads((self.repo / "claude" / "skills-snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(data["plugins"]["demo@market"]["version"], "1.0.0")
        self.assertEqual(data["plugins"]["demo@market"]["scopes"], ["local", "user"])
        self.assertNotIn("demo:old", data["skills"])
        self.assertIn("demo:alpha", data["skills"])

    def test_snapshot_has_no_local_paths(self):
        self.snapshot()
        text = (self.repo / "claude" / "skills-snapshot.json").read_text(encoding="utf-8")
        self.assertNotIn(str(self.tmp), text)
        self.assertNotIn("/Users/", text)
        data = json.loads(text)
        self.assertEqual(data["plugins"]["demo@market"]["version"], "1.0.0")
        self.assertTrue(data["skills"]["demo:beta"]["dmi"])
        self.assertEqual(data["skills"]["mine"]["provider"], "personal")
        self.assertEqual(data["skills"]["review"]["provider"], "gstack")
        self.assertEqual(data["skills"]["gone"]["provider"], "gstack")
        self.assertEqual(data["skills"]["router"]["provider"], "gstack")
        self.assertEqual(data["skills"]["proj"]["provider"], "project")
        self.assertIn("demo:helper", data["agents"])

    def test_gstack_section_mismatch_without_snapshot(self):
        write(self.repo / "claude" / "SKILL_INVENTORY.md",
              INVENTORY.replace("| `review` | review the diff |", "| `other` | not a gstack skill |"))
        self.assert_check(1, "gstack enabled section: missing ['review']")

    def test_provider_change_is_reported(self):
        self.snapshot()
        snapshot = self.repo / "claude" / "skills-snapshot.json"
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        data["skills"]["review"]["provider"] = "personal"
        snapshot.write_text(json.dumps(data), encoding="utf-8")
        self.assert_check(1, "skill changed: review provider personal -> gstack")

    def test_missing_anchor_is_an_error(self):
        self.snapshot()
        write(self.repo / "claude" / "SKILL_INVENTORY.md", INVENTORY.replace('<a name="gstack-off"></a>', ""))
        self.assert_check(2, "gstack-off")

    def write_manifest(self, agents):
        write(self.plugin / ".claude-plugin" / "plugin.json", json.dumps({"name": "demo", "agents": agents}))

    def snapshot_agents(self):
        self.snapshot()
        return json.loads((self.repo / "claude" / "skills-snapshot.json").read_text(encoding="utf-8"))["agents"]

    def test_manifest_agents_replace_default_dir(self):
        # plugin.json の agents があると、Claude Code は直下の agents/ を読まず、名前は frontmatter の name になる
        self.snapshot()
        write(self.plugin / ".claude-plugin" / "agents" / "file_name.md", "---\nname: demo-one\n---\n")
        self.write_manifest(["./.claude-plugin/agents/file_name.md"])
        self.assert_check(1, "agent added: demo:demo-one", "agent removed: demo:helper",
                          "not in SKILL_INVENTORY.md: demo:demo-one")
        self.assertEqual(list(self.snapshot_agents()), ["demo:demo-one"])

    def test_manifest_agents_as_a_single_path(self):
        write(self.plugin / ".claude-plugin" / "agents" / "file_name.md", "---\nname: demo-one\n---\n")
        self.write_manifest("./.claude-plugin/agents/file_name.md")
        self.assertEqual(list(self.snapshot_agents()), ["demo:demo-one"])

    def test_manifest_agents_skip_paths_claude_code_does_not_load(self):
        # ない・.md でない・プラグインの外（中の symlink の先が外のものも）のパスは、Claude Code も読み込まない
        write(self.plugin / ".claude-plugin" / "agents" / "file_name.md", "---\nname: demo-one\n---\n")
        write(self.plugin / ".claude-plugin" / "agents" / "notes.txt", "---\nname: notes\n---\n")
        write(self.plugin.parent / "outside.md", "---\nname: outside\n---\n")
        os.symlink(self.plugin.parent / "outside.md", self.plugin / ".claude-plugin" / "agents" / "link.md")
        self.write_manifest(["./.claude-plugin/agents/file_name.md", "./.claude-plugin/agents/missing.md",
                             "./.claude-plugin/agents/notes.txt", "../outside.md", "./.claude-plugin/agents/link.md"])
        self.assertEqual(list(self.snapshot_agents()), ["demo:demo-one"])

    def test_manifest_agents_directory_entry_is_loaded(self):
        # 公式ドキュメントはディレクトリを受け付けないとするが、Claude Code（2.1.337）は中の .md を読み込む
        write(self.plugin / "extra" / "in_dir.md", "---\nname: in-dir\n---\n")
        write(self.plugin / "extra" / "notes.txt", "---\nname: notes\n---\n")
        write(self.plugin.parent / "outside" / "out.md", "---\nname: outside\n---\n")
        self.write_manifest(["./extra", "../outside"])
        self.assertEqual(list(self.snapshot_agents()), ["demo:in-dir"])

    def test_default_dir_agents_use_frontmatter_name(self):
        # plugin.json に agents がなければ直下の agents/ を読む。name がなければファイル名で読み込まれる
        write(self.plugin / "agents" / "file_name.md", "---\nname: renamed\n---\n")
        write(self.plugin / "agents" / "nameless.md", "---\ndescription: no name\n---\n")
        write(self.plugin / ".claude-plugin" / "plugin.json", json.dumps({"name": "demo"}))
        self.assertEqual(sorted(self.snapshot_agents()), ["demo:helper", "demo:nameless", "demo:renamed"])

    def test_agent_tools_change_is_reported(self):
        write(self.plugin / "agents" / "helper.md", "---\nname: helper\ntools: [Read, Grep]\n---\n")
        self.snapshot()
        write(self.plugin / "agents" / "helper.md",
              "---\nname: helper\ntools: [Read, Grep, Bash]\ndisallowedTools: [Write]\n---\n")
        self.assert_check(1, "agent changed: demo:helper tools", "agent changed: demo:helper disallowed_tools")

    def test_agent_frontmatter_change_is_reported(self):
        # memory を足すと Read・Write・Edit が使えるようになる。tools の行が同じでも出す
        write(self.plugin / "agents" / "helper.md", "---\nname: helper\ntools: [Read]\n---\n")
        self.snapshot()
        write(self.plugin / "agents" / "helper.md", "---\nname: helper\ntools: [Read]\nmemory: project\n---\n")
        out = self.assert_check(1, "agent changed: demo:helper frontmatter")
        self.assertNotIn("demo:helper tools", out)

    def test_old_snapshot_version_is_treated_as_missing(self):
        # 形の古いスナップショットは、ないときと同じく作り直しを促し、文書の照合は続ける。
        # version 1 は agents が名前の配列で、version 2 までは tracked_files がない
        self.snapshot()
        path = self.repo / "claude" / "skills-snapshot.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.pop("tracked_files", None)
        for old in (dict(data, version=1, agents=sorted(data["agents"])), dict(data, version=2)):
            with self.subTest(version=old["version"]):
                path.write_text(json.dumps(old), encoding="utf-8")
                self.assert_check(1, f"snapshot version {old['version']} is not 3",
                                  "== docs vs installed ==\n  none", "RESULT: 1 differences")

    def append_body(self, path):
        write(path, path.read_text(encoding="utf-8") + "\nNew step.\n")

    def test_snapshot_records_tracked_files(self):
        self.snapshot()
        data = json.loads((self.repo / "claude" / "skills-snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(data["version"], 3)
        self.assertEqual(sorted(data.get("tracked_files", {})), sorted(TRACKED))

    def test_tracked_skill_body_change_is_reported(self):
        self.snapshot()
        self.append_body(self.pstack / "skills" / "architect" / "SKILL.md")
        self.assert_check(1, "tracked file changed: pstack@cursor-plugins skills/architect/SKILL.md "
                             "(compare the docs with this file)", "RESULT: 1 differences")

    def test_tracked_adapter_change_is_reported(self):
        self.snapshot()
        self.append_body(self.pstack / ADAPTER)
        self.assert_check(1, f"tracked file changed: pstack@cursor-plugins {ADAPTER}", "RESULT: 1 differences")

    def test_untracked_skill_body_change_is_not_reported(self):
        self.snapshot()
        self.append_body(self.plugin / "skills" / "alpha" / "SKILL.md")
        self.append_body(self.pstack / "skills" / "tdd" / "SKILL.md")
        self.assert_check(0, "RESULT: no differences")

    def test_missing_tracked_file_is_reported_after_new_snapshot(self):
        # スナップショットを作り直しても、追跡が気付かれずに終わらないよう、missing は残る
        missing = (f"tracked file missing: pstack@cursor-plugins {ADAPTER} "
                   "(check that the plugin is installed and enabled before changing TRACKED_FILES)")
        self.snapshot()
        (self.pstack / ADAPTER).unlink()
        self.assert_check(1, f"tracked file removed: pstack@cursor-plugins {ADAPTER}", missing)
        self.snapshot()
        self.assert_check(1, missing, "RESULT: 1 differences")

    def test_unreadable_tracked_file_is_an_error(self):
        # 読めないことを「違いあり」（終了コード 1）と取り違えさせない
        self.snapshot()
        (self.pstack / ADAPTER).write_bytes(b"\xff\xfe")
        self.assert_check(2, "ERROR: ", ADAPTER)

    def test_disabled_plugin_reports_missing_tracked_files(self):
        self.snapshot()
        self.settings["enabledPlugins"]["pstack@cursor-plugins"] = False
        self.write_settings()
        out = self.assert_check(1)
        self.assertEqual(out.count("tracked file missing: "), 7)
        self.assertEqual(out.count("tracked file removed: "), 7)

    def test_tracked_file_absent_from_snapshot_is_reported(self):
        self.snapshot()
        path = self.repo / "claude" / "skills-snapshot.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.get("tracked_files", {}).pop(f"pstack@cursor-plugins {ADAPTER}", None)
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assert_check(1, f"tracked file added: pstack@cursor-plugins {ADAPTER}", "RESULT: 1 differences")

    def test_removing_agent_tools_is_reported(self):
        # tools の行を消すと、すべてのツールを持つ
        write(self.plugin / "agents" / "helper.md", "---\nname: helper\ntools: [Read]\n---\n")
        self.snapshot()
        write(self.plugin / "agents" / "helper.md", "---\nname: helper\n---\n")
        self.assert_check(1, "agent changed: demo:helper tools")


if __name__ == "__main__":
    unittest.main()
