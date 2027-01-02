"""The external display mirrors the interview block's active turn states (a surface may not
import a block); this pins the two equal."""
from plugins.interview_round.turns import TURN_ACTIVE_STATES as BLOCK_STATES
from surfaces.external_display.room_source import TURN_ACTIVE_STATES


def test_local_active_turn_states_equal_the_blocks():
    assert TURN_ACTIVE_STATES == BLOCK_STATES
