from surfaces.feedback_recorder.tokens import table_token, token_ok
from surfaces.inscribe_workshop.links import table_token as phone_token


def test_table_token_equals_the_phone_token():
    assert table_token("s3cret", "04") == phone_token("s3cret", "04")


def test_room_token_or_own_table_token_only():
    t = table_token("s", "01")
    assert token_ok("room", "01", "room", "s")
    assert token_ok(t, "01", "room", "s")
    assert not token_ok(t, "02", "room", "s")
    assert not token_ok("", "01", "room", "s")
    assert not token_ok(t, "01", "room", "")
