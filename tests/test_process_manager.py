from __future__ import annotations

import asyncio
from pathlib import Path

from app.process_manager import ProcessManager


def test_exe_runs_in_the_data_dir_and_creates_it(tmp_path: Path) -> None:
    async def scenario() -> None:
        build_dir = tmp_path / "build"
        build_dir.mkdir()
        (build_dir / "bridge.cmd").write_text("@echo off\necho key> pairing.tlv\n")
        exited = asyncio.Event()
        manager = ProcessManager(build_dir, "bridge.cmd", on_exit=lambda _code: exited.set())
        manager.data_dir = tmp_path / "data"
        await manager.start()
        await asyncio.wait_for(exited.wait(), timeout=5)
        assert (manager.data_dir / "pairing.tlv").is_file()
        assert [path.name for path in build_dir.iterdir()] == ["bridge.cmd"]

    asyncio.run(scenario())
