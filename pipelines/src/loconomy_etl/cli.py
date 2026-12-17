from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from .load import stage
from .run import build, dump
from .typed import load_typed

app = typer.Typer(add_completion=False, no_args_is_help=True, pretty_exceptions_show_locals=False)


@app.callback()
def cli() -> None:
    """M01 source normalization, validation and internal EDA."""


@app.command("build")
def build_command(
    index: Annotated[Path, typer.Option(exists=True, dir_okay=False)],
    raw: Annotated[Path, typer.Option(exists=True, file_okay=False)],
    destination: Annotated[Path, typer.Option()],
    as_of: Annotated[str, typer.Option(help="ISO 8601 datetime with explicit time zone.")],
    track: Annotated[str, typer.Option(help="A (assumptions for research) or B (verified only).")],
    mapping: Annotated[Path | None, typer.Option(exists=True, dir_okay=False)] = None,
) -> None:
    result = build(index, raw, destination, as_of=datetime.fromisoformat(as_of), track=track, mapping=mapping)
    typer.echo(dump({"dataset_version": result["version"], "manifest": result["manifest"]}))


@app.command("stage")
def stage_command(manifest: Annotated[Path, typer.Option(exists=True, dir_okay=False)]) -> None:
    """Validate a sealed run in the dedicated local PostGIS staging database."""
    typer.echo(dump(stage(manifest)))


@app.command("load-typed")
def load_typed_command(
    manifest: Annotated[Path, typer.Option(exists=True, dir_okay=False)],
    identities: Annotated[Path | None, typer.Option(exists=True, dir_okay=False)] = None,
) -> None:
    """Load typed source facts and proven, internal Mart rows without publishing."""
    typer.echo(dump(load_typed(manifest, identities)))


if __name__ == "__main__":
    app()
