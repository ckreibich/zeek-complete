import argparse
import fnmatch
import os
import pathlib
import shlex
import sys

from collections.abc import Iterator
from subprocess import CompletedProcess
from typing import cast

import pytest  # type: ignore

import zeekcomplete as zc


class MockPath(pathlib.Path):
    # This just pretends that any filename with a dot is a regular file:
    def is_dir(self, *, follow_symlinks: bool = True) -> bool:
        return "." not in str(self).rsplit(os.sep, 1)[-1]


def mock_zeekargs_get_zeek_output(
    self: zc.ZeekArgs, *args: str
) -> CompletedProcess[str] | None:
    cproc = CompletedProcess(("zeek", *args), 0)  # type: ignore

    # The followingt are abridged versions of the real output, sufficient for
    # testing the parse. The toplevel --help output needs to list the options
    # that trigger further testing below.

    if args == ("--help",):
        cproc.stdout = """zeek version 9.1.0-dev.702-debug
usage: zeek [options] [file ...]
usage: zeek --test [doctest-options] -- [options] [file ...]
    <file>                          | Zeek script file, or read stdin (-)
    -a|--parse-only                 | exit immediately after parsing scripts
    -b|--bare-mode                  | don't load scripts from the base/ directory
    -f|--filter <filter>            | tcpdump filter
    -i|--iface <interface>          | read from given interface
    -r|--readfile <readfile>        | read from given tpcdump file
    -o|--optimize-funcs=<pat>       | enable script optimization for functions with names fully matching the given pattern
       --no-optimize-funcs=<pat>    | skip script optimization for functions with names fully matching the given pattern
    -B|--debug <dbgstreams>         | Enable debugging output for selected streams ('-B help' for help)
    -I|--print-id <ID name>         | print out given ID
    -O|--optimize <option>          | enable script optimization (use -O help for options)
    --pseudo-realtime[=<speedup>]   | enable pseudo-realtime for performance evaluation (default 1)
    $ZEEKPATH                       | file search path (dir1:dir2:dir3)
"""
    elif args == ("-B", "help"):
        cproc.stdout = """Enable debug output into debug.log with -B <streams>.
<streams> is a case-insensitive, comma-separated list of streams to enable:

  broker
  cluster
  dpd

Every plugin (see -N) also has its own debug stream:

  plugin-<plugin-name>  ( replace '::' in name with '-'; e.g., '-B plugin-Zeek-JavaScript')

Pseudo streams:

  verbose  Increase verbosity.
  all      Enable all streams at maximum verbosity.
"""
    elif args == ("-O", "help"):
        cproc.stdout = """--optimize options when using ZAM:
    ZAM	execute scripts using ZAM and all optimizations
    help	print this list

  primarily for developers:
    dump-uds	dump use-defs to stdout; implies xform

--optimize options when generating C++:
    allow-cond	allow standalone compilation of functions influenced by conditionals
"""
    return cproc


def get_input(
    line: str, typ: zc.CompType = zc.CompType.NORMAL
) -> tuple[list[str], dict[str, str]]:
    """Helper to turn an input line and completion type into the input that the
    real completion script has to work with."""

    line_words: list[str] = shlex.split(line)
    args: list[str] = []

    if line_words:
        args.append(line_words[0])

        if line.endswith(" "):
            args.append("")  # No current word
            args.append(line_words[-1])
        else:
            args.append(line_words[-1])
            if len(line_words) > 1:
                args.append(line_words[-2])

    env = {
        "COMP_TYPE": str(typ.value),
        "COMP_LINE": line,
        "COMP_POINT": str(len(line)),
    }

    return args, env


def assert_output(capsys, stdout: list[str]) -> pytest.CaptureResult[pytest.AnyStr]:  # type: ignore
    __tracebackhide__ = True  # Don't show this function; show the caller.
    captured = capsys.readouterr()
    if stdout:
        assert captured.out == "\n".join(stdout) + "\n"
    else:
        assert captured.out == ""

    return captured


class TestCompletion:
    """Base class for our test cases."""

    @pytest.fixture(autouse=True)
    def setup_patches(self, monkeypatch):  # type: ignore
        monkeypatch.setattr(
            zc.ZeekArgs, "_get_zeek_output", mock_zeekargs_get_zeek_output
        )


class TestLowlevel(TestCompletion):
    """Unit tests for low-level properties."""

    def test_zeekarg_strings(self) -> None:
        zargs = zc.ZeekArgs("zeek")
        zargs.parse_help()
        assert str(zargs.find("-b")) == "-b"
        assert str(zargs.find("--bare-mode")) == "--bare-mode"

        marg: zc.MatchedArg = cast(zc.MatchedArg, zargs.find("-b"))
        assert str(marg.arg) == "-b|--bare-mode"


class TestArgsCompletion(TestCompletion):
    """Tests for completion of command-line arguments and their parameters."""

    def test_zeek_help_error(self, capsys, monkeypatch):  # type: ignore
        def get_zeek_output(
            self: zc.ZeekArgs, *args: str
        ) -> CompletedProcess[str] | None:
            # Pretend the invocation failed, with Zeek returning non-zero.
            cproc = CompletedProcess(("zeek", *args), 1)  # type: ignore
            cproc.stderr = "Zeek didn't like that"
            return cproc

        monkeypatch.setattr(zc.ZeekArgs, "_get_zeek_output", get_zeek_output)

        args, env = get_input("zeek -b")
        assert zc.complete(args, env, zc.CompAttempt.ARGS) == 1

    def test_shortarg(self, capsys):  # type: ignore
        args, env = get_input("zeek -b")
        assert zc.complete(args, env, zc.CompAttempt.ARGS) == 0
        assert_output(capsys, ["-b"])

    def test_shortargs(self, capsys):  # type: ignore
        args, env = get_input("zeek -")
        assert zc.complete(args, env, zc.CompAttempt.ARGS) == 0
        assert_output(capsys, ["-a", "-b", "-f", "-i", "-r", "-o", "-B", "-I", "-O"])

    def test_longarg(self, capsys):  # type: ignore
        args, env = get_input("zeek --p")
        assert zc.complete(args, env, zc.CompAttempt.ARGS) == 0
        assert_output(capsys, ["--parse-only", "--print-id", "--pseudo-realtime"])

    def test_longargs(self, capsys):  # type: ignore
        args, env = get_input("zeek --")
        assert zc.complete(args, env, zc.CompAttempt.ARGS) == 0
        assert_output(
            capsys,
            [
                # Note that the shell handles ordering for us in normal use.
                "--parse-only",
                "--bare-mode",
                "--filter",
                "--iface",
                "--readfile",
                "--optimize-funcs",
                "--no-optimize-funcs",
                "--debug",
                "--print-id",
                "--optimize",
                "--pseudo-realtime",
            ],
        )

    def test_iface(self, capsys, monkeypatch):  # type: ignore
        ifaces = ["dummy0", "lo", "eth0"]
        monkeypatch.setattr(zc.ZeekArgs, "_get_sys_interfaces", lambda _: ifaces)

        args, env = get_input("zeek -i ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ifaces)

        args, env = get_input("zeek -i e")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["eth0"])

        args, env = get_input("zeek -i x")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, [])

        args, env = get_input("zeek --iface ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ifaces)

    def test_debugstream(self, capsys):  # type: ignore
        args, env = get_input("zeek -B d")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["dpd"])

        args, env = get_input("zeek --debug h")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["help"])

    def test_debugstreams(self, capsys):  # type: ignore
        streams = ["all", "broker", "cluster", "dpd", "help", "verbose"]
        args, env = get_input("zeek -B ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, streams)

        args, env = get_input("zeek --debug ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, streams)

        args, env = get_input("zeek --debug cluster,")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(
            capsys,
            [
                "cluster,all",
                "cluster,broker",
                "cluster,dpd",
                "cluster,help",
                "cluster,verbose",
            ],
        )

    def test_files(self, capsys, monkeypatch):  # type: ignore
        """Tests for arguments that need a filename as additional parameter."""

        def mock_pathglob(self: pathlib.Path, pattern: str) -> Iterator[pathlib.Path]:
            for f in files:
                if fnmatch.fnmatch(f, os.path.join(self, pattern)):
                    yield MockPath(f)

        monkeypatch.setattr(pathlib.Path, "glob", mock_pathglob)

        files = ["./foo.zeek", "./foo.pcap", "./foo"]

        args, env = get_input("zeek -r ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["foo.zeek ", "foo.pcap ", "foo/"])

        args, env = get_input("zeek -r f")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["foo.zeek ", "foo.pcap ", "foo/"])

        args, env = get_input("zeek -r x")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, [])

        files = ["./x", "./x/foo", "./foo/bar.pcap"]
        args, env = get_input("zeek -r foo/")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["foo/bar.pcap "])

        files = ["/usr", "/bin"]
        args, env = get_input("zeek -r /")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["/usr/", "/bin/"])

        files = ["/usr/bin", "/usr/local"]
        args, env = get_input("zeek -r /usr/")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["/usr/bin/", "/usr/local/"])

    def test_optimizations(self, capsys):  # type: ignore
        args, env = get_input("zeek -O ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["ZAM", "allow-cond", "dump-uds", "help"])

    def test_optimization(self, capsys):  # type: ignore
        args, env = get_input("zeek -O h")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["help"])

    def test_globals(self, capsys, monkeypatch):  # type: ignore
        def get_zeek_output(
            self: zc.ZeekGlobalsCompleter, *args: str
        ) -> CompletedProcess[str] | None:
            cproc = CompletedProcess(("zeek", *args), 0)  # type: ignore
            cproc.stdout = """{"name":"files_tag_set","type":"files_tag_set"}
{"name":"MQTT::SubUnsub","type":"MQTT::SubUnsub"}
{"name":"table_pattern_matcher_stats","type":"function(tbl:any) : MatcherStats"}
{"name":"NetControl::create_debug_error","type":"function(name:string) : NetControl::PluginState"}
"""
            return cproc

        monkeypatch.setattr(
            zc.ZeekGlobalsCompleter, "_get_zeek_output", get_zeek_output
        )

        args, env = get_input("zeek -I ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(
            capsys,
            [
                "files_tag_set",
                "MQTT::SubUnsub",
                "table_pattern_matcher_stats",
                "NetControl::create_debug_error",
            ],
        )

        # Now introduce an exception in argparser.parse_known_args. We just
        # verify that processing continues, even though there are no results to
        # complete.

        def mock_parse_known_args(self, words):  # type: ignore
            raise argparse.ArgumentError(None, "You've been tested!")

        monkeypatch.setattr(
            argparse.ArgumentParser, "parse_known_args", mock_parse_known_args
        )

        args, env = get_input("zeek -I ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, [])

    def test_optimize_funcs(self, capsys, monkeypatch):  # type: ignore
        def get_zeek_output(
            self: zc.ZeekGlobalsCompleter, *args: str
        ) -> CompletedProcess[str] | None:
            cproc = CompletedProcess(("zeek", *args), 0)  # type: ignore
            cproc.stdout = """{"name":"Cluster::__listen_websocket","type":"function(options:Cluster::WebSocketServerOptions) : bool"}
{"name":"Analyzer::kind","type":"function(atype:AllAnalyzers::Tag) : string"}
"""
            return cproc

        monkeypatch.setattr(
            zc.ZeekGlobalsCompleter, "_get_zeek_output", get_zeek_output
        )

        args, env = get_input("zeek -o ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["Cluster::__listen_websocket", "Analyzer::kind"])

        args, env = get_input("zeek -o Cluster::")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["Cluster::__listen_websocket"])

        args, env = get_input("zeek --no-optimize-funcs ")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["Cluster::__listen_websocket", "Analyzer::kind"])

        args, env = get_input("zeek --no-optimize-funcs Cluster::")
        assert zc.complete(args, env, zc.CompAttempt.PARAMS) == 0
        assert_output(capsys, ["Cluster::__listen_websocket"])


class TestZeekPathCompletion(TestCompletion):
    """Tests for completion of scripts in local directory tree and ZEEKPATH."""

    def test_local_scripts(self, capsys, monkeypatch):  # type: ignore
        """Tests for scripts local to the current directory."""

        def mock_pathglob(self: pathlib.Path, pattern: str) -> Iterator[pathlib.Path]:
            for f in files:
                if fnmatch.fnmatch(f, os.path.join(self, pattern)):
                    yield MockPath(f)

        monkeypatch.setattr(pathlib.Path, "glob", mock_pathglob)

        # Completion for a script, out of the local directory.
        files = ["./local.zeek", "./local.txt"]
        args, env = get_input("zeek local")
        assert zc.complete(args, env, zc.CompAttempt.SCRIPTS) == 0
        assert_output(capsys, ["local.zeek "])

        # Same, in a local subdirectory.
        files = ["./foo", "./foo/test.pcap", "./foo/test.zeek"]
        args, env = get_input("zeek foo/test")
        assert zc.complete(args, env, zc.CompAttempt.SCRIPTS) == 0
        assert_output(capsys, ["foo/test.zeek "])

        files = ["dir1/foo.zeek", "dir2/policy/bar.zeek"]

        args, env = get_input("zeek foo")
        assert zc.complete(args, env, zc.CompAttempt.SCRIPTS) == 0
        assert_output(capsys, ["foo.zeek "])

        args, env = get_input("zeek policy/b")
        assert zc.complete(args, env, zc.CompAttempt.SCRIPTS) == 0
        assert_output(capsys, ["policy/bar.zeek "])

    def test_zeekpath_scripts(self, capsys, monkeypatch):  # type: ignore

        def mock_pathglob(self: pathlib.Path, pattern: str) -> Iterator[pathlib.Path]:
            for f in files:
                if fnmatch.fnmatch(f, os.path.join(self, pattern)):
                    yield MockPath(f)

        monkeypatch.setattr(pathlib.Path, "glob", mock_pathglob)

        files = ["dir1/foo.zeek", "dir2/policy/bar.zeek"]

        args, env = get_input("zeek foo")
        assert zc.complete(args, env, zc.CompAttempt.SCRIPTS) == 0
        assert_output(capsys, ["foo.zeek "])

        args, env = get_input("zeek policy/b")
        assert zc.complete(args, env, zc.CompAttempt.SCRIPTS) == 0
        assert_output(capsys, ["policy/bar.zeek "])

        args, env = get_input("zeek nope/nada")
        assert zc.complete(args, env, zc.CompAttempt.SCRIPTS) == 0
        assert_output(capsys, [])


class TestRedefCompletion(TestCompletion):
    """Tests for completion of globals redefined at the command line."""

    def test_redefs(self, capsys, monkeypatch):  # type: ignore
        def get_zeek_output(
            self: zc.ZeekGlobalsCompleter, *args: str
        ) -> CompletedProcess[str] | None:
            cproc = CompletedProcess(("zeek", *args), 0)  # type: ignore
            cproc.stdout = """{"type":"count","name":"Log::max_log_record_size","value":"67108864"}
{"type":"set[Notice::Type]","name":"Notice::emailed_types"}
{"type":"string","name":"Notice::reply_to","value":""}"""
            return cproc

        monkeypatch.setattr(
            zc.ZeekGlobalsCompleter, "_get_zeek_output", get_zeek_output
        )

        args, env = get_input("zeek Log::")
        assert zc.complete(args, env) == 0
        assert_output(capsys, ["Log::max_log_record_size=67108864"])

        args, env = get_input("zeek Log::", zc.CompType.SUCCESSIVE)
        assert zc.complete(args, env) == 0
        assert_output(capsys, ["Log::max_log_record_size=<count: 67108864>"])

        args, env = get_input("zeek Not")
        assert zc.complete(args, env) == 0
        assert_output(capsys, ["Notice::emailed_types=", 'Notice::reply_to=""'])

    def test_invalid_zeek_ouput(self, capsys, monkeypatch):  # type: ignore
        """This has some invalid JSON in one of the output lines, that should be
        skipped. It's visible on stderr when the ZEEK_COMPLETE_EXCEPTIONS env
        var is set."""

        def get_zeek_output(
            self: zc.ZeekGlobalsCompleter, *args: str
        ) -> CompletedProcess[str] | None:
            cproc = CompletedProcess(("zeek", *args), 0)  # type: ignore
            cproc.stdout = """{"not": "valid"}
{"type":"count","name":"Log::max_log_record_size","value":"67108864"}
"""
            return cproc

        monkeypatch.setattr(
            zc.ZeekGlobalsCompleter, "_get_zeek_output", get_zeek_output
        )

        os.environ["ZEEK_COMPLETE_EXCEPTIONS"] = "1"
        args, env = get_input("zeek Log::")
        assert zc.complete(args, env) == 0
        cap = assert_output(capsys, ["Log::max_log_record_size=67108864"])
        assert (
            "zeek-complete failed unexpectedly when parsing Zeek's globals" in cap.err
        )


class TestLogger(TestCompletion):
    """Smoke tests to ensure the debug output logger can be enabled."""

    def test_logger(self, capsys):  # type: ignore
        # Enable the logger ...
        zc.LOG.enable()

        try:
            args, env = get_input("zeek -b")
            assert zc.complete(args, env, zc.CompAttempt.ARGS) == 0
            cap = assert_output(capsys, ["-b"])
            assert "context: cmd" in cap.err
        finally:
            zc.LOG.disable()


class TestToplevel(TestCompletion):
    """Tests invocation of the toplevel main()."""

    def test_main(self, capsys, monkeypatch):  # type: ignore
        args, env = get_input("zeek -b")

        monkeypatch.setattr(sys, "argv", ["zeek-complete"] + args)
        for key, val in env.items():
            monkeypatch.setenv(key, val)

        assert zc.main() == 0
        assert_output(capsys, ["-b"])

    def test_main_exception(self, capsys, monkeypatch):  # type: ignore
        args, env = get_input("zeek -b")

        monkeypatch.setattr(sys, "argv", ["zeek-complete"] + args)
        for key, val in env.items():
            monkeypatch.setenv(key, val)

        def mock_complete(*args):  # type: ignore
            raise Exception("You've been tested!")

        monkeypatch.setattr(zc, "complete", mock_complete)
        assert zc.main() == 1

        cap = assert_output(capsys, [])
        assert "zeek-complete failed unexpectedly:" in cap.err
