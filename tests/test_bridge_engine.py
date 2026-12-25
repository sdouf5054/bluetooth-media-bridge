from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

from app.bridge_engine import EXIT_DONGLE_OPEN_FAILED, BridgeEngine, ConnectionState, DongleOpenError


class FakeBridge:
    """Stands in for bt_bridge.exe: replaces ProcessManager and serves the IPC port."""

    def __init__(self, engine: BridgeEngine, listen: bool = True) -> None:
        self.data_dir = Path(".")
        self.running = False
        self.launches = 0
        self.commands: list[dict] = []
        self._engine = engine
        self._listen = listen
        self._server: asyncio.Server | None = None
        self._writers: list[asyncio.StreamWriter] = []

    async def start(self) -> None:
        self.running = True
        self.launches += 1
        if self._listen:
            self._server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
            self._engine._ipc._port = self._server.sockets[0].getsockname()[1]

    async def stop(self, timeout: float = 5.0) -> None:
        self.running = False
        self._close()

    def crash(self, code: int = 1) -> None:
        self.running = False
        self._close()
        self._engine._handle_process_exit(code)

    def send(self, **event: object) -> None:
        for writer in self._writers:
            writer.write((json.dumps(event) + "\n").encode("utf-8"))

    def _close(self) -> None:
        if self._server:
            self._server.close()
            self._server = None
        for writer in self._writers:
            writer.close()
        self._writers.clear()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._writers.append(writer)
        try:
            while line := await reader.readline():
                self.commands.append(json.loads(line))
        except OSError:
            pass


@pytest.fixture(autouse=True)
def short_delays(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(BridgeEngine, "IPC_CONNECT_DELAY", 0.05)
    monkeypatch.setattr(BridgeEngine, "SHUTDOWN_GRACE_PERIOD", 0.1)


def make(listen: bool = True, **kwargs: object) -> tuple[BridgeEngine, FakeBridge, list[str]]:
    engine = BridgeEngine(enable_smtc=False, **kwargs)
    engine._ipc._port = 1  # nothing listens here, so connecting is refused
    bridge = FakeBridge(engine, listen)
    engine._process = bridge
    states: list[str] = []
    engine.on("state_changed", lambda state: states.append(state.name))
    return engine, bridge, states


def run(scenario) -> None:
    asyncio.run(asyncio.wait_for(scenario, timeout=15))


async def until(condition) -> None:
    while not condition():
        await asyncio.sleep(0.01)


async def start_ready(engine: BridgeEngine, bridge: FakeBridge) -> None:
    await engine.start()
    await until(lambda: bridge._writers)
    bridge.send(type="ready", addr="00:00:00:00:00:00")
    await until(lambda: engine.state.connection is ConnectionState.READY)


def test_start_and_stop_report_every_state() -> None:
    async def scenario() -> None:
        engine, bridge, states = make()
        await start_ready(engine, bridge)
        await engine.stop()
        assert states == ["INITIALIZING", "READY", "IDLE"]
        assert {"cmd": "shutdown"} in bridge.commands
        assert not bridge.running

    run(scenario())


def test_crash_reports_idle_and_stops_reconnecting() -> None:
    async def scenario() -> None:
        engine, bridge, states = make()
        await start_ready(engine, bridge)
        bridge.crash()
        assert states[-1] == "IDLE"
        await asyncio.sleep(0.2)
        assert engine._ipc._reconnect_task is None

        await start_ready(engine, bridge)
        assert bridge.launches == 2
        await engine.stop()

    run(scenario())


def test_exe_exiting_during_startup_fails_immediately(tmp_path: Path) -> None:
    async def scenario() -> None:
        engine = BridgeEngine(enable_smtc=False)
        engine._ipc._port = 1
        states: list[str] = []
        engine.on("state_changed", lambda state: states.append(state.name))
        # The Python interpreter rejects "--codec" and exits, like an exe with a missing DLL.
        engine._process.exe_path = Path(sys.executable)
        engine._process.data_dir = tmp_path
        with pytest.raises(ConnectionError, match="exited during startup"):
            await asyncio.wait_for(engine.start(), timeout=5)
        assert states == ["INITIALIZING", "IDLE"]

    run(scenario())


def test_dongle_open_failure_names_the_driver() -> None:
    async def scenario() -> None:
        engine, bridge, states = make(listen=False)
        starting = asyncio.create_task(engine.start())
        await until(lambda: bridge.running)
        bridge.crash(EXIT_DONGLE_OPEN_FAILED)
        with pytest.raises(DongleOpenError, match="WinUSB driver"):
            await starting
        assert states == ["INITIALIZING", "IDLE"]

    run(scenario())


def test_missing_exe_returns_to_idle(tmp_path: Path) -> None:
    async def scenario() -> None:
        engine = BridgeEngine(build_dir=tmp_path, enable_smtc=False)
        with pytest.raises(FileNotFoundError):
            await engine.start()
        assert engine.state.connection is ConnectionState.IDLE

    run(scenario())


def test_stop_interrupts_startup() -> None:
    async def scenario() -> None:
        engine, bridge, states = make(listen=False)
        starting = asyncio.create_task(engine.start())
        await until(lambda: bridge.running)
        await asyncio.wait_for(engine.stop(), timeout=2)
        await asyncio.wait_for(starting, timeout=2)
        assert not bridge.running
        assert states == ["INITIALIZING", "IDLE"]

    run(scenario())


def test_second_start_is_ignored() -> None:
    async def scenario() -> None:
        engine, bridge, _ = make()
        await asyncio.gather(engine.start(), engine.start())
        assert bridge.launches == 1
        await engine.stop()

    run(scenario())


def test_repeated_stop_does_not_kill_the_next_start() -> None:
    async def scenario() -> None:
        engine, bridge, _ = make()
        await start_ready(engine, bridge)
        first = asyncio.create_task(engine.stop())
        await asyncio.sleep(0.05)
        second = asyncio.create_task(engine.stop())
        await first
        await start_ready(engine, bridge)
        await second
        await asyncio.sleep(0.2)
        assert bridge.running
        assert engine.state.connection is ConnectionState.READY
        await engine.stop()

    run(scenario())


def test_cover_art_is_read_from_the_data_dir(tmp_path: Path) -> None:
    async def scenario() -> None:
        engine, bridge, _ = make()
        bridge.data_dir = tmp_path
        (tmp_path / "cover.jpg").write_bytes(b"jpeg")
        await start_ready(engine, bridge)
        bridge.send(type="cover_art", path="cover.jpg", size=4)
        await until(lambda: engine.state.cover_art_path)
        assert engine.state.cover_art_path == tmp_path / "cover.jpg"
        await engine.stop()

    run(scenario())


def test_repeated_ready_keeps_the_connected_state() -> None:
    async def scenario() -> None:
        engine, bridge, states = make()
        await start_ready(engine, bridge)
        bridge.send(type="a2dp_connected", addr="11:11:11:11:11:11")
        bridge.send(type="ready", addr="00:00:00:00:00:00")
        bridge.send(type="stream_started")
        await until(lambda: engine.state.connection is ConnectionState.STREAMING)
        assert states == ["INITIALIZING", "READY", "CONNECTED", "STREAMING"]
        await engine.stop()

    run(scenario())


def test_auto_reconnect_change_reaches_running_bridge() -> None:
    async def scenario() -> None:
        engine, bridge, _ = make(auto_reconnect=True)
        await start_ready(engine, bridge)
        await engine.set_auto_reconnect(False)
        await until(lambda: len(bridge.commands) == 2)
        assert [command["enabled"] for command in bridge.commands] == [True, False]
        await engine.stop()

        bridge.commands.clear()
        await start_ready(engine, bridge)
        await until(lambda: bridge.commands)
        assert bridge.commands[0] == {"cmd": "set_auto_reconnect", "enabled": False}
        await engine.stop()

    run(scenario())
