import json

import pytest
from click.shell_completion import ShellComplete

from drop.cli import cli


@pytest.fixture
def home(tmp_path, monkeypatch):
    for var in ("DROP_CONFIG", "DROP_TARGET", "DROP_TTL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "conf"))
    return tmp_path


@pytest.fixture
def config(home):
    www = home / "www"
    www.mkdir()
    for ident, expires in (("abc-talk", "2030-01-02T00:00:00+00:00"), ("abd", None), ("has space", None)):
        (www / f".htdrop-{ident}.json").write_text(json.dumps(dict(
            id=ident, target="here", url=f"http://h/{ident}/", files=["a.txt", "b.txt"],
            kind="dir", created="2026-01-01T00:00:00+00:00", expires=expires)))
    (home / "pw").write_text("alice:SECRET\nalan:SECRET\nbob:SECRET\n")
    path = home / "conf" / "drop" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(f"""
default_target = "here"
[target.here]
path = "{www}"
url = "http://h/drop"
htpasswd = "~/pw"
[target.there]
path = "host:www/drop"
url = "http://there/drop"
htpasswd = "pw"
[target.bare]
path = "{home}/none"
url = "http://bare/drop"
""")
    return path


def items(*args, incomplete=""):
    return ShellComplete(cli, {}, "drop", "").get_completions(list(args), incomplete)


def values(*args, incomplete=""):
    return [i.value for i in items(*args, incomplete=incomplete)]


def test_targets(config, monkeypatch):
    for cmd in (["put"], ["ls"], ["rm"], ["extend"], ["gc"], ["setup"],
                ["passwd", "add"], ["passwd", "rm"], ["passwd", "ls"], ["passwd", "prune"]):
        assert values(*cmd, "-t") == ["here", "there", "bare"], cmd
    assert values("rm", "--target", incomplete="t") == ["there"]
    assert values("gc", "-t", "here", "-t") == ["there", "bare"]

    other = config.with_name("other.toml")
    other.write_text('[target.x]\npath = "/x"\nurl = "http://x"\n')
    assert values("-c", str(other), "ls", "-t") == ["x"]
    assert values("-c", str(other) + ".none", "ls", "-t") == []
    monkeypatch.setenv("DROP_CONFIG", str(other))
    assert values("ls", "-t") == ["x"]


def test_ids(config, monkeypatch):
    found = items("rm")
    assert [i.value for i in found] == ["abc-talk", "abd"]
    assert [i.help for i in found] == ["a.txt b.txt until 2030-01-02", "a.txt b.txt until never"]
    assert values("rm", "abd") == ["abc-talk"]
    assert values("extend", incomplete="abd") == ["abd"]
    assert values("extend", "abd") == []
    assert values("rm", "-t", "bare") == []
    assert not (config.parents[2] / "none").exists()
    monkeypatch.setenv("DROP_TARGET", "bare")
    assert values("rm") == []


def test_users(config):
    assert values("passwd", "rm") == ["alice", "alan", "bob"]
    assert values("passwd", "rm", "alan", incomplete="a") == ["alice"]
    assert values("passwd", "add", incomplete="b") == ["bob"]
    assert values("put", "-u", "bob", "-u") == ["alice", "alan"]
    assert values("passwd", "rm", "-t", "bare") == []
    assert "SECRET" not in repr([vars(i) for i in items("passwd", "rm")])


def test_remote_is_not_asked(config, monkeypatch):
    def refuse(*args, **kwds):
        raise AssertionError("ran a command")

    monkeypatch.setattr("subprocess.run", refuse)
    assert values("rm", "-t", "there") == []
    assert values("passwd", "rm", "-t", "there") == []
    assert values("passwd", "ls", "-t", "there", "-r") == []
    assert [i.type for i in items("passwd", "ls", "-r")] == ["dir"]


def test_missing_or_broken_config(home, capfd):
    assert values("ls", "-t") == ["local"]  # the built-in default
    assert values("rm") == values("passwd", "rm") == []
    assert list(home.iterdir()) == []
    path = home / "conf" / "drop" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text("not [valid toml")
    assert values("ls", "-t") == values("rm") == values("passwd", "rm") == values("passwd", "ls", "-r") == []
    assert capfd.readouterr() == ("", "")
