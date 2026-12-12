from tools.parity import accept, scenario

SCEN = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                       "surfaces": ["phone", "wall"], "steps": [
                           {"id": "a", "do": "checkpoint", "expect": {"phone": ["M-phone-panel-board"],
                                                                     "wall": ["M-wall-empty"]}}]})


def rows(phone_rows, wall=True, status="ok"):
    out = [{"kind": "step", "scenario": "s", "step": "a", "status": status},
           {"kind": "view", "scenario": "s", "step": "a", "surface": "phone", "variant": "seat1", "rows": phone_rows}]
    if wall:
        out.append({"kind": "view", "scenario": "s", "step": "a", "surface": "wall", "variant": "full",
                    "rows": ["M-wall-empty"]})
    return out


def test_conform_ok():
    assert accept.conform(rows(["M-phone-panel-board"]), [SCEN], surfaces=None) == []


def test_not_reached_no_view_step_not_ok():
    assert [f["why"] for f in accept.conform(rows([]), [SCEN], surfaces=None)] == ["not-reached"]
    assert [f["why"] for f in accept.conform(rows(["M-phone-panel-board"], wall=False), [SCEN], surfaces=None)] == ["no-view"]
    assert {f["why"] for f in accept.conform(rows(["M-phone-panel-board"], status="failed"), [SCEN], surfaces=None)} == {"step-not-ok"}


def test_surface_filter():
    assert accept.conform(rows([], wall=True), [SCEN], surfaces={"wall"}) == []


def test_chain_profiles():
    c = accept.chains()
    assert set(c) == {"381", "382", "383", "358", "359"}
    assert c["383"]["surfaces"] == ["phone", "tdesk", "odesk"] and c["358"]["target"] == "port-production"
