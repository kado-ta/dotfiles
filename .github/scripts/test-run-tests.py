"""run-tests.sh（hook-tests のテストを並行に動かす runner）の回帰テスト。

一時ディレクトリに偽のテストのファイルを作り、runner を /bin/bash で動かす。
使い方: python3 -B .github/scripts/test-run-tests.py
"""

import os
import re
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().parent / "run-tests.sh"


class RunTestsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="run-tests-test-")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def run_runner(self, *args, env=None, stdin="", timeout=60):
        cp = subprocess.run(["/bin/bash", str(RUNNER), *args], input=stdin, capture_output=True, text=True,
                            env=env, timeout=timeout)
        return cp.returncode, cp.stdout, cp.stderr

    def group(self, out, path):
        """path の group の見出しと中身を返す。"""
        found = re.search(rf"^(::group::\S+ {re.escape(path)} \(.*?\))\n(.*?)^::endgroup::$", out, re.M | re.S)
        self.assertIsNotNone(found, f"no group for {path}:\n{out}")
        return found.group(1), found.group(2)

    def test_all_pass(self):
        a = self.write("test-a.sh", "echo out-a\necho err-a >&2\n")
        b = self.write("test-b.sh", "echo out-b\n")
        c = self.write("test-c.py", "print('out-c')\n")
        code, out, err = self.run_runner("2", a, b, c)
        self.assertEqual(code, 0, out + err)
        for path, lines in ((a, "out-a\nerr-a\n"), (b, "out-b\n"), (c, "out-c\n")):
            self.assertIn(f"== start {path}\n", out)
            head, body = self.group(out, path)
            self.assertRegex(head, rf"^::group::PASS {re.escape(path)} \(\d+s\)$")
            # ほかのテストの出力が混ざらない。
            self.assertEqual(body, lines)
        self.assertIn("== 3 files, 0 failed\n", out)
        self.assertNotIn("::error::", out)

    def test_failure_fails_and_the_rest_still_run(self):
        a = self.write("test-a.sh", "echo broken\nexit 3\n")
        b = self.write("test-b.sh", "echo fine\n")
        c = self.write("test-c.py", "import sys\nsys.exit(4)\n")
        code, out, err = self.run_runner("1", a, b, c)
        self.assertEqual(code, 1, out + err)
        head, body = self.group(out, a)
        self.assertRegex(head, rf"^::group::FAIL {re.escape(a)} \(exit 3, \d+s\)$")
        self.assertEqual(body, "broken\n")
        self.assertRegex(self.group(out, b)[0], r"^::group::PASS ")
        self.assertRegex(self.group(out, c)[0], rf"^::group::FAIL {re.escape(c)} \(exit 4, \d+s\)$")
        self.assertIn("== 3 files, 2 failed\n", out)
        self.assertIn(f"::error::FAIL {a} (exit 3)\n", out)
        self.assertIn(f"::error::FAIL {c} (exit 4)\n", out)

    def test_missing_file_fails(self):
        for name in ("test-missing.sh", "test-missing.py"):
            with self.subTest(name=name):
                path = str(self.dir / name)
                code, out, err = self.run_runner("1", path)
                self.assertEqual(code, 1, out + err)
                self.assertRegex(self.group(out, path)[0], r"^::group::FAIL ")
                self.assertIn(f"::error::FAIL {path} (exit ", out)

    def test_unknown_file_type_fails(self):
        path = self.write("test-x.txt", "echo should-not-run\n")
        code, out, err = self.run_runner("1", path)
        self.assertEqual(code, 1, out + err)
        head, body = self.group(out, path)
        self.assertRegex(head, r"^::group::FAIL ")
        self.assertIn("unknown file type", body)
        self.assertNotIn("should-not-run", out)
        self.assertIn(f"::error::FAIL {path} (exit ", out)

    def test_bad_arguments_fail(self):
        ok = self.write("test-ok.sh", "echo ok\n")
        for args in ((), ("2",), ("0", ok), ("x", ok), ("", ok), ("-1", ok), ("100", ok),
                     ("99999999999999999999", ok)):
            with self.subTest(args=args):
                code, out, err = self.run_runner(*args)
                self.assertNotEqual(code, 0, out + err)
                self.assertNotIn("== start", out)

    def test_refuses_to_run_with_perl5opt(self):
        # perl は、テストを exec する前に PERL5OPT を読み、テストを動かさずに 0 で終えられる。
        ok = self.write("test-ok.sh", "echo ok\n")
        for value in ("-w", ""):
            with self.subTest(value=value):
                code, out, err = self.run_runner("1", ok, env={**os.environ, "PERL5OPT": value})
                self.assertEqual(code, 2, out + err)
                self.assertIn("PERL5OPT", err)
                self.assertNotIn("== start", out)

    def test_runs_up_to_the_limit_at_once(self):
        # 各テストは、動いている間だけ running/ に自分の印を置き、始めたときに見えた印の数を書く。
        running = self.dir / "running"
        running.mkdir()
        body = (f'mkdir "{running}/$$"\n'
                f'ls "{running}" | wc -l | tr -d " " > "{self.dir}/seen.$$"\n'
                'sleep 0.5\n'
                f'rmdir "{running}/$$"\n')
        paths = [self.write(f"test-{i}.sh", body) for i in range(5)]
        code, out, err = self.run_runner("2", *paths)
        self.assertEqual(code, 0, out + err)
        seen = [int(p.read_text(encoding="utf-8")) for p in self.dir.glob("seen.*")]
        self.assertEqual(len(seen), 5)
        self.assertLessEqual(max(seen), 2)
        # 実際に並ぶ（1 本ずつでもない）。
        self.assertEqual(max(seen), 2)

    def test_interpreters_stdin_and_environment(self):
        # PATH の先に偽の bash と python3 を置く。runner が PATH で探すと、偽物が動く。
        fake = self.dir / "fake-bin"
        fake.mkdir()
        for name in ("bash", "python3"):
            (fake / name).write_text("#!/bin/sh\necho FAKE\n", encoding="utf-8")
            (fake / name).chmod(0o755)
        sh = self.write("test-a.sh", 'echo "bash=$BASH"\necho "probe=$RUN_TESTS_PROBE"\n'
                        'if read -r line; then echo "stdin=$line"; else echo "stdin=eof"; fi\n')
        py = self.write("test-b.py", "import os, sys\nprint('bytecode', sys.flags.dont_write_bytecode)\n"
                        "print('probe', os.environ.get('RUN_TESTS_PROBE'))\nprint('stdin', repr(sys.stdin.read()))\n")
        env = {**os.environ, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}", "RUN_TESTS_PROBE": "kept"}
        code, out, err = self.run_runner("2", sh, py, env=env, stdin="from-the-runner\n")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("FAKE", out)
        self.assertEqual(self.group(out, sh)[1], "bash=/bin/bash\nprobe=kept\nstdin=eof\n")
        self.assertEqual(self.group(out, py)[1], "bytecode 1\nprobe kept\nstdin ''\n")

    def test_tests_get_the_default_sigint_and_sigquit(self):
        # 背景で動かしたコマンドは、ジョブ制御のない bash では SIGINT・SIGQUIT が無視の設定になる。前景で動かしたときと
        # 同じく、テストが INT を受け取れることを確かめる。
        sh = self.write("test-a.sh", "trap 'echo trapped' INT\nkill -INT $$\necho after\n")
        py = self.write("test-b.py", "import signal\nprint(signal.getsignal(signal.SIGINT) is signal.default_int_handler,\n"
                        "      signal.getsignal(signal.SIGQUIT) is signal.SIG_DFL)\n")
        code, out, err = self.run_runner("2", sh, py)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.group(out, sh)[1], "trapped\nafter\n")
        self.assertEqual(self.group(out, py)[1], "True True\n")

    def test_interrupted_runner_shows_unfinished_output(self):
        # ジョブの時間切れや取り消しで止められたとき、終わっていないテストの途中の出力を出し、失敗で終える。
        pid_file = self.dir / "slow.pid"
        slow = self.write("test-slow.sh", f'echo partial-line\necho "$$" > "{pid_file}"\nexec sleep 30\n')
        fast = self.write("test-fast.sh", "echo fast\n")
        self.addCleanup(self.kill_pid_in, pid_file)
        proc = subprocess.Popen(["/bin/bash", str(RUNNER), "2", slow, fast], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        deadline = time.monotonic() + 10
        while not pid_file.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        # 速いほうのテストが報告されるのを待ってから止める。
        time.sleep(1)
        proc.terminate()
        out, err = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 1, out + err)
        head, body = self.group(out, slow)
        self.assertRegex(head, rf"^::group::UNFINISHED {re.escape(slow)} \(\d+s\)$")
        self.assertEqual(body, "partial-line\n")
        self.assertRegex(self.group(out, fast)[0], r"^::group::PASS ")
        self.assertIn(f"::error::FAIL {slow} (unfinished)\n", out)

    def test_does_not_wait_for_background_processes(self):
        # テストが残した背景のプロセスは、テストの出力のファイルを持ったまま動く。runner はそれを待たない。
        pid_file = self.dir / "bg.pid"
        path = self.write("test-bg.sh", f'sleep 30 &\necho "$!" > "{pid_file}"\necho done\n')
        self.addCleanup(self.kill_pid_in, pid_file)
        start = time.monotonic()
        code, out, err = self.run_runner("1", path, timeout=20)
        self.assertEqual(code, 0, out + err)
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual(self.group(out, path)[1], "done\n")

    def kill_pid_in(self, pid_file):
        try:
            os.kill(int(pid_file.read_text(encoding="utf-8")), signal.SIGKILL)
        except (OSError, ValueError):
            pass

    def test_output_without_a_trailing_newline(self):
        path = self.write("test-a.sh", "printf 'no newline'\n")
        code, out, err = self.run_runner("1", path)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.group(out, path)[1], "no newline\n")

    def test_child_shell_that_ends_without_a_result_fails(self):
        # テストを動かす子のシェル（テストの親）が、終了コードを書く前に消えたとき。
        path = self.write("test-a.sh", "kill -9 $PPID\nsleep 1\n")
        code, out, err = self.run_runner("1", path, timeout=20)
        self.assertEqual(code, 1, out + err)
        self.assertRegex(self.group(out, path)[0], rf"^::group::FAIL {re.escape(path)} \(ended without a result, \d+s\)$")
        self.assertIn(f"::error::FAIL {path} (ended without a result)\n", out)


if __name__ == "__main__":
    unittest.main()
