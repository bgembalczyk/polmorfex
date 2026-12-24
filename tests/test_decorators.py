"""Tests for the atomic stage decorator classes."""

from dataclasses import dataclass
from pathlib import Path

from polmorfex.core.io import atomic_stage


@dataclass(frozen=True)
class DemoOptions:
    """Options of the demo stage."""

    output_dir: Path


def build(options: DemoOptions | None) -> Path:
    """Write a marker file into the pending directory."""
    assert options is not None
    marker = options.output_dir / "result.txt"
    marker.write_text("done\n", encoding="utf-8")
    return marker


def named_build(options: DemoOptions | None) -> Path:
    """Write the named demo marker."""
    assert options is not None
    return options.output_dir / "named.txt"


def test_stage_accepts_every_option_form(tmp_path: Path) -> None:
    """Stage runs bare, with ``None``, positionally and by keyword."""

    def factory() -> DemoOptions:
        return DemoOptions(tmp_path / "out")

    stage = atomic_stage(factory)(build)
    assert stage() == tmp_path / "out" / "result.txt"
    assert stage(None) == tmp_path / "out" / "result.txt"
    positional = tmp_path / "positional"
    assert stage(DemoOptions(positional)) == positional / "result.txt"
    keyword = tmp_path / "keyword"
    assert stage(options=DemoOptions(keyword)) == keyword / "result.txt"
    for output in (tmp_path / "out", positional, keyword):
        assert (output / "result.txt").is_file()


def test_stage_adopts_build_name_and_doc() -> None:
    """The stage reports ``__name__`` and ``__doc__`` of its build."""
    stage = atomic_stage(lambda: DemoOptions(Path("out")))(named_build)
    assert vars(stage)["__name__"] == "named_build"
    assert vars(stage)["__doc__"] == named_build.__doc__
    assert stage.build is named_build


def test_stage_preserve_keeps_previous_files(tmp_path: Path) -> None:
    """With ``preserve``, files of the previous generation survive."""
    output = tmp_path / "out"

    def factory() -> DemoOptions:
        return DemoOptions(output)

    kept = atomic_stage(factory, preserve=lambda opts: True)(build)
    kept()
    (output / "kept.txt").write_text("old\n", encoding="utf-8")
    kept()
    assert (output / "result.txt").is_file()
    assert (output / "kept.txt").is_file()

    fresh = atomic_stage(factory)(build)
    fresh()
    assert (output / "result.txt").is_file()
    assert not (output / "kept.txt").exists()
