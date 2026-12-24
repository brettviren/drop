"""What the shell can complete from the config and from local targets.

Each completer is the ``shell_complete`` of a parameter in drop.cli.  They run
while a command line is being typed, so whatever goes wrong they say nothing,
and nothing is asked of a target that needs ssh.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from functools import wraps

import click
from click.core import ParameterSource
from click.shell_completion import CompletionItem

from . import drops, passwd
from .config import Config, Target, load


def config(ctx: click.Context) -> Config:
    root = ctx.find_root()  # click does not run the group itself to complete
    path = root.params.get("config_path")
    if path is None and root.get_parameter_source("config_path") is ParameterSource.COMMANDLINE:
        raise FileNotFoundError("the --config given is no file")
    return load(path)


def local(ctx: click.Context) -> Target:
    """The target the command is for, if it can be read without ssh."""
    target = config(ctx).get(ctx.params.get("target"))
    if target.host:
        raise ValueError(f"target {target.name} is remote")
    return target


def completer(find: Callable[[click.Context], Iterable[tuple[str, str | None]]]):
    """Make a ``shell_complete`` of a function that finds values, each with a help text."""

    @wraps(find)
    def shell_complete(ctx: click.Context, param: click.Parameter, incomplete: str) -> list[CompletionItem]:
        try:
            found = dict(find(ctx))
        except Exception:  # a traceback would garble the command line being typed
            return []
        given = ctx.params.get(param.name) or () if param.nargs == -1 or param.multiple else ()
        # bash splits a value at whitespace
        return [CompletionItem(v, help=h and " ".join(h.split())) for v, h in found.items()
                if v.startswith(incomplete) and v not in given and v.split() == [v]]

    return shell_complete


@completer
def complete_target(ctx):
    """Configured targets."""
    return [(t.name, t.url) for t in config(ctx).targets.values()]


@completer
def complete_id(ctx):
    """Drops in a local target."""
    return [(e.id, f"{' '.join(e.files)} until {(e.expires or 'never')[:10]}")
            for e in sorted(drops.entries(local(ctx)), key=lambda e: e.created)]


@completer
def complete_user(ctx):
    """Users in the htpasswd of a local target."""
    return [(user, None) for user in passwd.users(local(ctx))]


def complete_root(ctx, param, incomplete):
    """A directory where the target is, so only if that is here."""
    try:
        local(ctx)
    except Exception:
        return []
    return [CompletionItem(incomplete, type="dir")]
