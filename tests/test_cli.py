import contextlib
import io
import os
from pathlib import Path
import random
import stat
import subprocess
import sys
import unittest
from unittest import mock

from discord_snowflake_check import cli
import hygiene


USAGE = "usage: discord-snowflake-check <file>\n"
HELP = USAGE + "Check one saved Discord snowflake.\n"
ROWS = {
    0: (1420070400000, 0, 0, 0), 1: (1420070400000, 0, 0, 1),
    4095: (1420070400000, 0, 0, 4095), 126976: (1420070400000, 0, 31, 0),
    4063232: (1420070400000, 31, 0, 0), 4194304: (1420070400001, 0, 0, 0),
    4329473: (1420070400001, 1, 1, 1),
    10000000000000000000: (3804256191015, 20, 0, 0),
    18446744073705357312: (5818116911103, 0, 0, 0),
    18446744073709551614: (5818116911103, 31, 31, 4094),
    18446744073709551615: (5818116911103, 31, 31, 4095),
}


def expected(n, fields=None):
    if fields is None:
        fields = ((n >> 22) + 1420070400000, (n >> 17) & 31,
                  (n >> 12) & 31, n & 4095)
    return "snowflake {}\ntimestamp_ms {}\nworker {}\nprocess {}\nincrement {}\n".format(n, *fields)


class CLITest(unittest.TestCase):
    def run_cli(self, args, data=b"0", lstat_error=None, open_error=None, read_error=None, mode=stat.S_IFREG):
        output, errors = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["command"] + args), \
             mock.patch.object(cli.os, "lstat", side_effect=lstat_error, return_value=mock.Mock(st_mode=mode)) as ls, \
             mock.patch.object(cli.os, "open", side_effect=open_error, return_value=7) as op, \
             mock.patch.object(cli.os, "read", side_effect=read_error, return_value=data) as rd, \
             mock.patch.object(cli.os, "close") as close, \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = cli.main()
        return (status, output.getvalue(), errors.getvalue()), (ls, op, rd, close)

    def assert_data(self, data, code):
        result, calls = self.run_cli(["input"], data)
        self.assertEqual(result, (1, "error " + code + "\n", ""))
        calls[2].assert_called_once_with(7, 65)
        calls[3].assert_called_once_with(7)

    def assert_pass(self, n, newline=True):
        result, _ = self.run_cli(["input"], str(n).encode() + (b"\n" if newline else b""))
        self.assertEqual(result, (0, expected(n, ROWS.get(n)), ""))

    def test_filename_dash_is_read(self):
        result, calls = self.run_cli(["-"])
        self.assertEqual(result, (0, expected(0, ROWS[0]), ""))
        calls[1].assert_called_once_with("-", os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))

    def test_permission_unreadable(self):
        self.assertEqual(self.run_cli(["x"], open_error=PermissionError())[0], (1, "error unreadable\n", ""))

    def test_read_oserror_unreadable(self):
        self.assertEqual(self.run_cli(["x"], read_error=OSError())[0], (1, "error unreadable\n", ""))

    def test_read_isadir_unreadable(self):
        self.assertEqual(self.run_cli(["x"], read_error=IsADirectoryError())[0], (1, "error unreadable\n", ""))

    def test_symlink_not_followed(self):
        result, calls = self.run_cli(["x"], mode=stat.S_IFLNK)
        self.assertEqual(result, (1, "error symlink\n", ""))
        calls[1].assert_not_called()

    def test_close_after_read_error(self):
        result, calls = self.run_cli(["x"], read_error=OSError())
        self.assertEqual(result, (1, "error unreadable\n", ""))
        calls[3].assert_called_once_with(7)

    def test_leading_zero_and_nondigit_bad_char(self):
        for data in (b"01A", b"01A\n"):
            self.assert_data(data, "bad-char")

    def test_fuzz_random_uint64(self):
        rng = random.Random(3608)
        for i in range(300):
            n = rng.randrange(2**64)
            self.assert_pass(n, bool(i % 2))
            token = str(n).encode()
            position = rng.randrange(len(token))
            damaged = token[:position] + bytes([rng.choice(b" +-_.\rA")]) + token[position + 1:]
            result, _ = self.run_cli(["input"], damaged)
            self.assertEqual(result, (1, "error bad-char\n", ""))
            self.assertNotIn(token.decode(), result[1] + result[2])

    def subprocess(self, module, *args, env=None):
        return subprocess.run([sys.executable, "-B", "-m", module, *args], capture_output=True, text=True, env=env)

    def test_clean_sample(self):
        p = self.subprocess("discord_snowflake_check", "samples/clean.txt")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, expected(4194304, ROWS[4194304]), ""))

    def test_failing_sample(self):
        p = self.subprocess("discord_snowflake_check", "samples/failing.txt")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (1, "error bad-shape\n", ""))

    def test_module_discord_snowflake_check(self):
        self.test_clean_sample()

    def test_module_discord_snowflake_check_cli(self):
        p = self.subprocess("discord_snowflake_check.cli", "samples/clean.txt")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, expected(4194304, ROWS[4194304]), ""))

    def test_columns_do_not_wrap_help(self):
        for columns in ("40", "120"):
            p = self.subprocess("discord_snowflake_check", "--help", env={"COLUMNS": columns})
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, HELP, ""))

    def test_help_is_two_lines(self):
        self.assertEqual(self.run_cli(["--help"])[0], (0, HELP, ""))
        self.assertEqual(len(HELP.splitlines()), 2)

    def test_no_argparse(self):
        self.assertNotIn("argparse", Path("discord_snowflake_check/cli.py").read_text())

    def test_pyproject_metadata(self):
        text = Path("pyproject.toml").read_text()
        for item in ('setuptools>=77', 'setuptools.build_meta', 'version = "0.1.0"',
                     'requires-python = ">=3.9"', 'license = "MIT"', 'dependencies = []',
                     'discord_snowflake_check.cli:main', 'packages = ["discord_snowflake_check"]'):
            self.assertIn(item, text)

    def test_readme_opens_with_problem(self):
        self.assertEqual(Path("README.md").read_text().splitlines()[0], "Check one saved Discord snowflake and report its four fields.")

    def test_samples_are_lf_only(self):
        self.assertEqual(Path("samples/clean.txt").read_bytes(), b"4194304\n")
        self.assertEqual(Path("samples/failing.txt").read_bytes(), b"01\n")

    def test_hygiene_real_tree(self):
        self.assertTrue(hygiene.check_tree("."))

    def test_hygiene_reject_git_symlink(self):
        self.assertEqual(hygiene.classify(".git", stat.S_IFLNK, True), "error")

    def test_hygiene_reject_pycache_and_nul(self):
        self.assertEqual(hygiene.classify("__pycache__", stat.S_IFDIR), "error")
        self.assertEqual(hygiene.classify("file", stat.S_IFREG, data=b"a\0b"), "error")

    def test_hygiene_skip_git_directory(self):
        self.assertEqual(hygiene.classify(".git", stat.S_IFDIR, True), "skip")
        with mock.patch.object(hygiene.os, "scandir") as scan:
            entry = mock.Mock(name="entry")
            entry.name = ".git"
            entry.stat.return_value.st_mode = stat.S_IFDIR
            scan.return_value.__enter__.return_value = [entry]
            self.assertTrue(hygiene.check_tree("."))
            scan.assert_called_once_with(".")

    def test_hygiene_reject_non_utf8(self):
        self.assertEqual(hygiene.classify("file", stat.S_IFREG, data=b"\xff"), "error")


def usage_test(args, answer=(2, "", USAGE)):
    def test(self):
        result, calls = self.run_cli(args)
        self.assertEqual(result, answer)
        calls[0].assert_not_called()
        calls[1].assert_not_called()
    return test


for name, args in {
    "test_no_args_usage": [], "test_two_paths_usage": ["a", "b"],
    "test_unknown_flag_usage": ["--unknown"], "test_help_with_extra_is_usage": ["--help", "x"],
    "test_usage_hides_newline": ["bad\npath"], "test_usage_hides_cr": ["bad\rpath"],
    "test_dash_flag_not_opened": ["-x"],
}.items():
    setattr(CLITest, name, usage_test(args))
for name, arg in (("test_help_short", "-h"), ("test_help_long", "--help")):
    setattr(CLITest, name, usage_test([arg], (0, HELP, "")))


def path_test(path):
    def test(self):
        p = self.subprocess("discord_snowflake_check", path)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (1, "error unreadable\n", ""))
    return test


for name, path in (("test_missing_path_unreadable", "missing-path"),
                   ("test_directory_unreadable", "samples"), ("test_empty_path_unreadable", "")):
    setattr(CLITest, name, path_test(path))


def data_test(data, code):
    def test(self):
        self.assert_data(data, code)
    return test


for name, data, code in (
    ("test_sixty_five_bytes_too_large", b"x" * 65, "too-large"),
    ("test_sixty_five_nines_too_large", b"9" * 65, "too-large"),
    ("test_sixty_four_nines_too_big", b"9" * 64, "too-big"),
    ("test_sixty_four_zeros_bad_shape", b"0" * 64, "bad-shape"),
    ("test_sixty_five_zeros_too_large", b"0" * 65, "too-large"),
    ("test_sixty_four_digits_and_lf_too_large", b"1" * 64 + b"\n", "too-large"),
    ("test_empty_bad_shape", b"", "bad-shape"), ("test_lone_lf_bad_shape", b"\n", "bad-shape"),
    ("test_leading_zero_bad_shape", b"01\n", "bad-shape"), ("test_double_zero_bad_shape", b"00", "bad-shape"),
    ("test_leading_space_bad_char", b" 1", "bad-char"), ("test_trailing_space_bad_char", b"1 ", "bad-char"),
    ("test_plus_bad_char", b"+1", "bad-char"), ("test_minus_bad_char", b"-1", "bad-char"),
    ("test_underscore_bad_char", b"1_0", "bad-char"), ("test_dot_bad_char", b"1.0", "bad-char"),
    ("test_crlf_bad_char", b"1\r\n", "bad-char"), ("test_two_lf_bad_char", b"1\n\n", "bad-char"),
    ("test_fullwidth_digit_bad_char", "１".encode(), "bad-char"),
    ("test_marker_not_echoed", b"NOTTHIS", "bad-char"), ("test_letter_bad_char", b"A", "bad-char"),
    ("test_two_to_the_64_too_big", b"18446744073709551616", "too-big"),
    ("test_twenty_nines_too_big", b"9" * 20, "too-big"),
    ("test_twenty_one_digits_too_big", b"1" + b"0" * 20, "too-big"),
):
    setattr(CLITest, name, data_test(data, code))


def pass_test(n, newline=True):
    def test(self):
        self.assert_pass(n, newline)
    return test


for name, n, newline in (
    ("test_zero_passes", 0, True), ("test_zero_no_lf_passes", 0, False),
    ("test_one_passes", 1, True), ("test_one_millisecond_passes", 4194304, True),
    ("test_one_millisecond_no_lf_passes", 4194304, False),
    ("test_max_uint64_passes", 18446744073709551615, True),
    ("test_max_minus_one_passes", 18446744073709551614, True),
    ("test_ten_to_the_19_passes", 10000000000000000000, True),
    ("test_worker_max_passes", 4063232, True), ("test_process_max_passes", 126976, True),
    ("test_increment_max_passes", 4095, True), ("test_mixed_bits_passes", 4329473, True),
    ("test_generation_line_epoch", 0, True), ("test_generation_line_one_ms", 4194304, True),
    ("test_generation_line_max_timestamp", 18446744073705357312, True),
):
    setattr(CLITest, name, pass_test(n, newline))
