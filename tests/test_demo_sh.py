import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SH = str(ROOT / "demo" / "demo.sh")


def _run(*args):
    return subprocess.run(["bash", SH, *args], capture_output=True, text=True)


def test_syntax():
    assert subprocess.run(["bash", "-n", SH]).returncode == 0


def test_help_exits_zero():
    r = _run("--help")
    assert r.returncode == 0 and "usage" in r.stdout


def test_unknown_command_exits_two():
    assert _run("frobnicate").returncode == 2
    assert _run().returncode == 2
    assert _run("start", "--bogus").returncode == 2


def test_units_have_required_directives():
    units = sorted((ROOT / "demo" / "systemd").glob("cothinker-demo-*.service"))
    # "-fixtures.service" sorts before ".service" ('-' < '.'), so the
    # longer stem comes first among the two contract units.
    assert [u.stem for u in units] == [
        "cothinker-demo-" + n
        for n in ("chrome", "consumer", "contract-fixtures", "contract",
                   "operator", "session", "stage", "stt", "tap")]
    # contract-fixtures and operator run forever (the design partner's
    # fixture scenario, and the operator console surviving `stop`),
    # unlike every other unit, which only restarts on failure.
    restart_want = {
        "cothinker-demo-contract-fixtures": "Restart=always",
        "cothinker-demo-operator": "Restart=always",
    }
    for u in units:
        text = u.read_text()
        for needle in ("RestartSec=3", "KillMode=control-group"):
            assert needle in text, (u.name, needle)
        assert restart_want.get(u.stem, "Restart=on-failure") in text, u.name
        # the consumer flushes the protocol on SIGTERM and needs longer
        want = "TimeoutStopSec=90" if u.stem.endswith("consumer") else "TimeoutStopSec=15"
        assert want in text, (u.name, want)
        assert not re.search(r"/home/\w+/", text), u.name


def test_stt_and_tap_share_run_env_and_consumer_has_lane_commands():
    d = ROOT / "demo" / "systemd"
    stt = (d / "cothinker-demo-stt.service").read_text()
    tap = (d / "cothinker-demo-tap.service").read_text()
    assert "run.env" in stt and "run.env" in tap
    assert "--per-track-sidecar ${DEMO_SIDECAR}" in stt
    assert "--record-time" in tap and "DEMO_RUN_TS" in tap
    cons = (d / "cothinker-demo-consumer.service").read_text()
    assert "--lane-call-worker-command" in cons
    # The coach lane has no CLI flag of its own (gateway/consumer.py reads
    # its worker command from the mirroring-coach block's config, not a
    # flag -- see tests/test_demo_unit_flags.py); it must not be passed one.
    assert "--lane-coach-worker-command" not in cons


def test_start_keeps_run_env_while_stt_runs():
    text = (ROOT / "demo" / "demo.sh").read_text()
    assert 'unit_active stt && [ -s "$RUN_DIR/run.env" ]' in text


def test_demo_units_default_has_contract_after_consumer_without_fixtures():
    text = (ROOT / "demo" / "demo.sh").read_text()
    m = re.search(r'DEMO_UNITS=\$\{DEMO_UNITS:-"([^"]+)"\}', text)
    assert m, "DEMO_UNITS default not found"
    units = m.group(1).split()
    assert units.index("contract") > units.index("consumer")
    assert "contract-fixtures" not in units


def _demo_sh_snippet(*patterns):
    """The lines of demo.sh matching each multiline regex, joined."""
    text = (ROOT / "demo" / "demo.sh").read_text()
    out = []
    for pat in patterns:
        m = re.search(pat, text, re.M | re.S)
        assert m, "not found in demo.sh: " + pat
        out.append(m.group(0))
    return "\n".join(out) + "\n"


def _bash(script, **env):
    r = subprocess.run(["bash", "-c", script],
                       env={"PATH": os.environ["PATH"], **env},
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_port_re_matches_contract_but_not_contract_fixtures():
    script = _demo_sh_snippet(r"^DEMO_PORTS=.*?$", r"^port_re\(\) \{.*?^\}$")
    port_re = _bash(script + 'port_re "$DEMO_PORTS"\n')
    assert re.search(port_re, ":8092")
    assert not re.search(port_re, ":8093")


def test_run_dir_follows_the_unit_prefix():
    script = _demo_sh_snippet(r"^DEMO_UNIT_PREFIX=.*?$", r"^RUN_DIR=.*?$")
    script += 'echo "$RUN_DIR"\n'
    assert _bash(script, XDG_RUNTIME_DIR="/rt").strip() == "/rt/cothinker-demo"
    assert _bash(script, XDG_RUNTIME_DIR="/rt",
                 DEMO_UNIT_PREFIX="cothinker-generic").strip() == "/rt/cothinker-generic"


def test_start_all_never_guesses_the_newest_session_folder():
    """issue #161: the consumer creates its run's folder only after it
    starts, so resolving "the newest folder under sessions/" before any
    unit starts can pick a prepared future folder or an older one instead
    -- the contract unit then finds no stage state and crash-loops into a
    502. demo.sh must not do this guess at all; the contract follows the
    consumer's own pointer file instead (gateway/consumer.py,
    surfaces/contract --live-pointer)."""
    text = (ROOT / "demo" / "demo.sh").read_text()
    assert "-printf '%T@" not in text
    assert "sort -rn" not in text
    assert "DEMO_SESSION_POINTER" in text


def test_contract_service_follows_the_consumers_session_pointer():
    text = (ROOT / "demo" / "systemd" / "cothinker-demo-contract.service").read_text()
    assert "--live-pointer ${DEMO_SESSION_POINTER}" in text
    assert "DEMO_SESSION_DIR" not in text


def test_consumer_service_points_at_the_same_pointer_file_contract_env_names():
    demo_sh = (ROOT / "demo" / "demo.sh").read_text()
    m = re.search(r"printf 'DEMO_SESSION_POINTER=%s\\n' \"([^\"]+)\"", demo_sh)
    assert m, "demo.sh does not write DEMO_SESSION_POINTER into contract.env"
    run_dir_pointer = m.group(1)
    assert run_dir_pointer == "$RUN_DIR/session.path"

    consumer = (ROOT / "demo" / "systemd" / "cothinker-demo-consumer.service").read_text()
    assert "COTHINKER_SESSION_POINTER=%t/cothinker-demo/session.path" in consumer


def test_start_writes_the_acceptance_start_marker(tmp_path):
    """The marker line (the go/no-go gate reads `at`) runs and yields an integer."""
    import json
    text = (ROOT / "demo" / "demo.sh").read_text()
    m = re.search(r'echo "demo up in \$\{SECONDS\}s"\n((?:  .*\n)+?)\}', text)
    assert m, "demo.sh start_all does not write the acceptance start marker after 'demo up'"
    script = f'DEMO_HOME={tmp_path}\nf() {{\n{m.group(1)}}}\nf\n'
    assert subprocess.run(["bash", "-c", script], capture_output=True, text=True).returncode == 0
    data = json.loads((tmp_path / "acceptance" / "last-start.json").read_text())
    assert isinstance(data["at"], int) and data["at"] > 0


def _fake_command(bin_dir, name, body):
    p = bin_dir / name
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(0o755)


def test_status_follows_unit_prefix_and_ports_from_demo_env(tmp_path):
    """A second instance needs only its own demo.env: units, the STT probe
    and the listener list follow it, with no patched copy of demo.sh."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.log"
    _fake_command(bin_dir, "systemctl",
                  'echo "systemctl $*" >>"%s"\necho inactive\nexit 3\n' % log)
    _fake_command(bin_dir, "curl", 'echo "curl $*" >>"%s"\nexit 7\n' % log)
    _fake_command(bin_dir, "ss",
                  "printf 'LISTEN 0 128 127.0.0.1:7051 0.0.0.0:*\\n"
                  "LISTEN 0 128 127.0.0.1:8092 0.0.0.0:*\\n'\n")
    demo_env = tmp_path / "demo.env"
    env_text = (
        "DEMO_HOME=%s\nJITSI_DIR=%s\nDEMO_UNITS=\"stt contract\"\n"
        "DEMO_UNIT_PREFIX=cothinker-generic\nDEMO_PORTS=\"7051 7092\"\n"  # pragma: allowlist secret
        "DEMO_STT_PORT=7051\n" % (tmp_path, tmp_path))
    demo_env.write_text(env_text)
    r = subprocess.run(
        ["bash", SH, "status"], capture_output=True, text=True, timeout=30,
        env={"PATH": "%s:%s" % (bin_dir, os.environ["PATH"]),
             "HOME": str(tmp_path), "DEMO_ENV": str(demo_env),
             "XDG_RUNTIME_DIR": str(tmp_path / "run")})
    assert r.returncode == 0, r.stderr
    calls = log.read_text()
    assert "is-active cothinker-generic-stt.service" in calls
    assert "is-active cothinker-generic-contract.service" in calls
    assert "cothinker-demo-" not in calls
    assert "http://127.0.0.1:7051/status" in calls
    listening = r.stdout.split("listening:", 1)[1]
    assert "127.0.0.1:7051" in listening
    assert "8092" not in listening


def _status_env(tmp_path, run_ts_now=None):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    _fake_command(bin_dir, "systemctl", "echo inactive\nexit 3\n")
    _fake_command(bin_dir, "curl", "exit 7\n")
    _fake_command(bin_dir, "ss", "exit 0\n")
    demo_env = tmp_path / "demo.env"
    demo_env.write_text("DEMO_HOME=%s\nJITSI_DIR=%s\nDEMO_UNITS=\"stt\"\nDEMO_KIT=%s\n" % (tmp_path, tmp_path, ROOT))
    return {"PATH": "%s:%s" % (bin_dir, os.environ["PATH"]), "HOME": str(tmp_path),
            "DEMO_ENV": str(demo_env), "XDG_RUNTIME_DIR": str(tmp_path / "run")}


def test_status_lists_the_connected_screens(tmp_path):
    """ADR 0037 rule 4: the kit status shows which screens are connected."""
    import json
    import time
    env = _status_env(tmp_path)
    session = tmp_path / "session"
    (session / "screens").mkdir(parents=True)
    now = time.time()
    (session / "screens" / "connected.json").write_text(json.dumps({
        "ttl_s": 45.0, "screens": [
            {"name": "1", "width": 1920, "height": 1080, "orientation": "landscape",
             "last_seen": now - 5},
            {"name": "old", "width": 800, "height": 600, "orientation": "landscape",
             "last_seen": now - 500}]}))
    run = tmp_path / "run" / "cothinker-demo"
    run.mkdir(parents=True)
    (run / "session.path").write_text(str(session) + "\n")
    r = subprocess.run(["bash", SH, "status"], capture_output=True, text=True,
                       timeout=30, env=env)
    assert r.returncode == 0, r.stderr
    assert "screens: 1 (1920x1080 landscape)" in r.stdout
    assert "old" not in r.stdout


def test_status_says_no_screens_connected_without_a_session(tmp_path):
    env = _status_env(tmp_path)
    r = subprocess.run(["bash", SH, "status"], capture_output=True, text=True,
                       timeout=30, env=env)
    assert r.returncode == 0, r.stderr
    assert "screens: none connected" in r.stdout
