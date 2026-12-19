# `zeek-complete`: Tab completion for Zeek.

![Completion demo!](demo/zeek-complete.svg)

This is a tab-completion setup for [Zeek](https://github.com/zeek/zeek), for the Bash shell. It simplifies common command-line tasks when working with Zeek, including expansion of:

* command-line arguments in their short and long form,
* parameters to those arguments, including network interfaces, debug streams, and optimizations,
* Zeek scripts passed from local directories,
* Zeek scripts located in your `$ZEEKPATH`,
* global variables in Zeek for printing or redefs.

Since many of those outputs depend on your setup and exact arguments passed to
Zeek, completion relies on invocations of Zeek and parsing its output. This
means two things:

* Zeek needs to be in your `$PATH`.
* This isn't spectacularly fast, particularly for bulky debug builds. However,
  your system's I/O caching is quite good at absorbing this on repeat
  invocations, and several optimizations remain that we just haven't
  implemented yet.

Other shells are currently unsupported, but contributions are very welcome. The
bulk of the completion logic is written in Python, so already conceptually
independent of the actual shell.

## Installation

This requires Python 3.10+, Bash (d'oh), and a Bash completion environment. For
best results, use at least Bash 4 with `bash-completion` 2.12. The setup
consists of two parts, a `zeek` shell script that sets up the completion, and
`zeek-complete`, a Python script that actually produces the completions.

### On Debian and Ubuntu

Install the Bash completion package:

```console
sudo apt install bash-completion
```

This puts a commented-out block in `/etc/bash.bashrc` that you need to
uncomment. Do so manually, or in scripting via something like this:

```bash
BASHRC="/etc/bash.bashrc"

if grep -q '^# enable bash completion' $BASHRC; then
    sed -i '/^# enable bash completion/,/^#fi/ { /^# enable bash completion/! s/^#// }' $BASHRC
    sed -i '/^# enable bash completion/ { s/enable/enabled/ }' $BASHRC
fi
```

### On Fedora and Redhats

Just install the Bash completion package.

```console
sudo dnf install bash-completion
```

### On macOS

Given Apple's old default Bash, we recommend Homebrew for both a newer Bash and
bash-completion. It offers two versions of completion, so pick the newer one:

```console
brew install bash bash-completion@2
```

### Verify that basic completion is working

At this point, when you drop into a new interactive shell, completion should be
active for many commands, depending on the completions included by default. Make
sure this works before trying to add the Zeek one.

### Add the Zeek completion

To add the completion, do two things:

* Put the `zeek-complete` script into your `$PATH`. It's self-contained and has
  no external dependencies. You can also use `pip` and friends, if you prefer
  that, though it barely makes sense here. Just make sure the destination is in
  your `$PATH`.

* Load the `zeek` script included in this repo to tell Bash about the
  completion. You can do this by putting the script in one of the standard paths
  for completions on your system, often:

  - `/etc/bash_completion.d`
  - `/usr/local/etc/bash_completion.d`
  - `/usr/share/bash-completion/completions`

  If you prefer a user-local setup, source it (via `source` or `.`) from
  `~/.bash_completion` or your other user shell bootstrap files.

## Docker image

The `topic/christian/docker` branch features a
[Dockerfile](https://github.com/ckreibich/zeek-complete/blob/topic/christian/docker/Dockerfile)
that adds completion to Zeek's standard Docker image.

## Environment variables

A few environment variables control the behavior. Set these to a non-empty value
to activate:

| Variable | Effect |
| --- | --- |
| `ZEEK_COMPLETE_DISABLE`    | Suppresses completion altogether, in case it gets in the way (let us know!). |
| `ZEEK_COMPLETE_EXCEPTIONS` | Prints tracebacks for unexpected completion errors. |
| `ZEEK_COMPLETE_DEBUG`      | Writes out activity about completion attempts and errors. |

Since any output triggers at completion time, this will look a bit messy. It's
meant as a development aide.

## Known deficiencies

- Older Bash completion setups can mishandle `::` and `=` in the names names of
  scoped globals and redef assignments, since the shell treats those as word
  separators by default.  This is fiddly stuff!
- Global and function completion starts Zeek in a temporary directory and loads
  scripts already on the command line. Scripts that depend on the original
  working directory can fail to load.
- Debug stream completion for `-B`/`--debug` currently omits plugin streams.

## Testing

To run the testsuite, use a virtualenv, install the package with its `dev`
dependency group, and run `pytest`:

```console
$ virtualenv .venv
$ . .venv/bin/activate
$ pip install -e . --group dev
$ pytest
============================ test session starts ============================
platform linux -- Python 3.15.2, pytest-9.2.0, pluggy-1.7.0
rootdir: /home/christian/devel/zeek/zeek-complete
configfile: pyproject.toml
plugins: cov-7.1.0
collected 21 items

testing/test_zeekcomplete.py .....................                    [100%]

============================== tests coverage ===============================
______________ coverage: platform linux, python 3.15.2-final-0 ______________

Name            Stmts   Miss  Cover
-----------------------------------
zeek-complete     466     57    88%
-----------------------------------
TOTAL             466     57    88%
============================ 21 passed in 0.08s ============================
```
