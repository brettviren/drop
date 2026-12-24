from click.testing import CliRunner

from drop.cli import cli


def test_completions_command(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "conf"))
    # A broken config must not stop completions from being generated.
    bad = tmp_path / "bad.toml"
    bad.write_text("not [valid toml")

    def run(*args):
        return CliRunner().invoke(cli, list(args))

    res = run("-c", str(bad), "completions", "-s", "bash")
    assert res.exit_code == 0, res.output
    assert "_DROP_COMPLETE=bash_complete" in res.output

    out = tmp_path / "x" / "_drop"
    assert run("completions", "-s", "zsh", "-o", str(out)).exit_code == 0
    assert out.read_text().startswith("#compdef drop")
    res = run("completions", "-s", "zsh", "-o", str(out))
    assert res.exit_code != 0 and "--force" in res.output
    assert run("completions", "-s", "zsh", "-o", str(out), "-f").exit_code == 0

    res = run("completions", "-s", "fish", "-i")
    path = tmp_path / "conf" / "fish" / "completions" / "drop.fish"
    assert res.exit_code == 0 and res.output.strip() == str(path)
    assert "fish_complete" in path.read_text()
    assert run("completions", "-s", "fish", "-i").exit_code != 0

    res = run("completions", "-s", "bash", "-i")
    assert res.output.strip() == str(tmp_path / "data" / "bash-completion" / "completions" / "drop")
    assert run("completions", "-s", "zsh", "-i").exit_code != 0
    assert run("completions", "-s", "bash", "-i", "-o", str(out)).exit_code != 0
