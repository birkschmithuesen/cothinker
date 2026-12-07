from __future__ import annotations

from shared.surface import ViewIntent
from surfaces.contract import models
from surfaces.contract.generate_spec import generate_openapi
from surfaces.external_display.layout import default_layout
from surfaces.external_display.render import WallState


def _vi(id_, kind, payload):
    return ViewIntent(id=id_, block="x", kind=kind, audience="room", payload=payload)


def test_wall_models_are_in_the_openapi_components():
    schemas = generate_openapi()["components"]["schemas"]
    for name in ("WallStateSnapshot", "WallGroup", "WallTheme", "WallPoster", "FeedbackWall",
                 "FeedbackWallTerm", "FeedbackWallLink", "FeedbackWallPoster", "WallThemeContrast"):
        assert name in schemas, name


def test_every_field_has_a_description_and_an_example():
    for model in (models.WallTheme, models.WallThemeContrast, models.WallPoster, models.FeedbackWall,
                  models.FeedbackWallTerm, models.FeedbackWallLink, models.FeedbackWallPoster):
        for name, field in model.model_fields.items():
            assert field.description, f"{model.__name__}.{name}"
            assert field.examples, f"{model.__name__}.{name}"


def test_a_real_work_and_feedback_snapshot_validate():
    wall = WallState(default_layout())
    work = [_vi("terms:01", "artefact", {"terms": [{"term": "lantern", "persons": ["P1"]}]}),
            _vi("table:01", "status", {"sort": True}),
            _vi("themes:01", "graph", {"themes": [{"id": "t", "name": "L", "term_ids": ["lantern"]}],
                                       "contrasts": []}),
            _vi("poster:01", "artefact", {"artefact": "p.png", "title": "T"})]
    snap = models.WallStateSnapshot.model_validate(wall.update(work, now_ms=1))
    assert snap.groups[0].themes[0].name == "L" and snap.groups[0].poster.title == "T"
    feedback = work[:1] + [_vi("table:01", "status", {"feedback": True}),
                           _vi("feedback:01", "status", {"keywords": ["lantern"]}), work[3]]
    snap = models.WallStateSnapshot.model_validate(wall.update(feedback, now_ms=2))
    assert snap.feedback_wall.active is True and snap.feedback_wall.posters[0].table == "01"
