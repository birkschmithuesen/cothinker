"""A subscriber that connects after the replay started still receives every
intent of the scenario, in order and without duplicates (fixture mode)."""
from __future__ import annotations

import asyncio

from surfaces.contract.fixtures import load_scenario
from surfaces.contract.player import ScenarioPlayer


def _player() -> tuple[ScenarioPlayer, list]:
    frames = load_scenario("meeting")
    for frame in frames:
        frame.delay_s = 0.0
    intents = [intent for frame in frames for intent in frame.view_intents]
    return ScenarioPlayer(frames, frames[0].snapshot), intents


def _drain(queue: asyncio.Queue) -> list:
    out = []
    while not queue.empty():
        out.append(queue.get_nowait())
    return out


def test_subscriber_connecting_after_run_finished_gets_every_intent():
    async def scenario():
        player, intents = _player()
        await player.run()
        return _drain(player.subscribe()), intents

    got, intents = asyncio.run(scenario())
    assert intents and got == intents


def test_subscriber_connecting_part_way_gets_earlier_and_later_intents_once():
    async def scenario():
        player, intents = _player()
        frames = player._frames
        # Publish the first frame, connect, then publish the rest.
        for intent in frames[0].view_intents:
            await player._publish(intent)
        queue = player.subscribe()
        for frame in frames[1:]:
            for intent in frame.view_intents:
                await player._publish(intent)
        return _drain(queue), intents

    got, intents = asyncio.run(scenario())
    assert got == intents


def test_early_subscriber_is_not_given_a_replay():
    async def scenario():
        player, intents = _player()
        queue = player.subscribe()
        await player.run()
        return _drain(queue), intents

    got, intents = asyncio.run(scenario())
    assert got == intents
