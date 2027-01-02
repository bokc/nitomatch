"""An analysis compared with a sheet filled in by eye: what is counted, and what is told of it."""

import json
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from nitomatch import measuring
from nitomatch.sports.volleyball import analyse, evaluate


def rally(end, winner="A", serving=None, sure=True, **more):
    return {"type": "rally", "t": end - 6.0, "end_t": end, "winner": winner, "serving": serving, "confident": sure,
            **more}  # fmt: skip


def sheet_of(tmp_path, points, **more):
    path = tmp_path / "sheet.yaml"
    path.write_text(yaml.safe_dump({"analysis": "x", "points": points, **more}), encoding="utf-8")
    return evaluate.load_sheet(path)


@pytest.fixture
def compare(tmp_path):
    def go(points, rallies, duration=1000.0, **more):
        match = {"events": rallies, "match": {"sources": [{"duration_s": duration}]}}
        n, wrong = evaluate.compare(sheet_of(tmp_path, points, **more), match)
        return measuring.rates(evaluate.SPORT, n), [w.split("  ")[-1] for w in wrong]

    return go


def test_a_point_is_found_by_the_rally_that_ends_before_its_score_changes(compare):
    points = [{"score": 100, "winner": "Us"}, {"score": 140, "winner": "Them"}, {"score": 180, "winner": "Us"}]
    got, wrong = compare(points, [rally(95), rally(120, "B"), rally(183)])
    assert got["found"] == [2, 3]
    assert got["winner"] == [2, 3]  # out of all the points
    assert wrong == ["point missed"]


def test_a_point_is_found_by_the_rally_that_ends_near_its_end(compare):
    got, _ = compare([{"end": 100, "winner": "Us"}, {"end": 140, "winner": "Us"}], [rally(97), rally(133)])
    assert got["found"] == [1, 2]


def test_a_score_put_up_late_takes_a_rally_since_the_point_before(compare):
    points = [{"score": 100}, {"score": 160, "late": True}]
    assert compare(points, [rally(95), rally(120)])[0]["found"] == [2, 2]
    points[1].pop("late")
    assert compare(points, [rally(95), rally(120)])[0]["found"] == [1, 2]


def test_the_names_of_the_teams_go_the_way_round_that_fits_the_video(compare):
    points = [{"score": 100 * k, "winner": w} for k, w in enumerate(("Us", "Us", "Them", "Us"), 1)]
    rallies = [rally(100 * k - 3, w) for k, w in enumerate("BBAA", 1)]
    got, wrong = compare(points, rallies)
    assert got["winner"] == [3, 4]
    assert wrong == ["won by Us, given to Them, without a doubt"]


def test_the_letters_may_turn_with_the_teams_at_a_new_set(compare):
    points = [{"score": 100 * k, "winner": "Us"} for k in (1, 2, 3, 4)]
    rallies = [rally(100 * k - 3, w) for k, w in enumerate("AABB", 1)]
    assert compare(points, rallies)[0]["winner"] == [2, 4]
    assert compare(points, rallies, sets=[250])[0]["winner"] == [4, 4]


def test_who_wins_a_point_serves_the_next_but_in_a_new_set(compare):
    points = [{"score": 100 * k, "winner": w} for k, w in enumerate(("Us", "Them", "Them", "Us"), 1)]
    rallies = [rally(97, "A"), rally(197, "B", "A"), rally(297, "B", None), rally(397, "A", "A")]
    got, wrong = compare(points, rallies, complete=True, sets=[350])
    assert got["server"] == [1, 2]
    assert wrong == ["served by Them, given to nobody"]
    assert "server" not in compare(points, rallies)[0]  # a point may be missing from the sheet


def test_a_rally_beside_the_points_is_false_or_a_piece_of_one(compare):
    points = [{"score": 100, "winner": "Us"}]
    rallies = [rally(50), rally(90), rally(98), rally(999), rally(60, ignored=True)]
    got, wrong = compare(points, rallies, complete=True)
    assert got["false"] == [1, 2]  # the one at 50; the last one may be cut by the end of the video
    assert got["cut"] == [1, 1]
    assert wrong == ["not a point", "cut in several rallies"]
    assert not {"false", "cut"} & compare(points, rallies)[0].keys()


def test_a_winner_nobody_knows_is_not_judged(compare):
    got, wrong = compare([{"score": 100}], [rally(98)], complete=True)
    assert got == {"found": [1, 1], "false": [0, 1], "cut": [0, 1]}
    assert wrong == []


def test_a_mistake_the_app_asks_to_check_is_not_one_it_hides(compare):
    points = [{"score": 100 * k, "winner": "Us"} for k in (1, 2, 3, 4)]
    rallies = [rally(97), rally(197, sure=False), rally(297), rally(397, "B", sure=False)]
    got, _ = compare(points, rallies)
    assert got["unwarned"] == [0, 2]
    assert got["doubted"] == [1, 3]


@pytest.mark.parametrize(
    "points",
    [
        [{"winner": "Us"}],
        [{"score": 10, "end": 12}],
        [{"score": "1:30"}],
        [{"end": 10, "late": True}],
        [{"score": 10, "winer": "Us"}],
        [{"score": 10, "winner": 3}],
        [{"score": 10 * k, "winner": w} for k, w in enumerate(("Us", "us", "Them"))],
    ],
)
def test_a_typing_error_in_the_sheet_is_told(tmp_path, points):
    with pytest.raises(ValueError):
        sheet_of(tmp_path, points)


def test_the_ball_is_moved_by_a_little_and_always_the_same_way():
    found = {"meta": {"width": 1280}, "b_box": np.full((500, 4), 100.0), "d_xy": np.full((500, 2), 50.0)}
    lab = {"ball": np.c_[np.full((500, 2), 70.0), np.ones(500)], "app": None}
    moved, ball = evaluate._mover(1)(found, lab)
    again, _ = evaluate._mover(1)(found, lab)
    other, _ = evaluate._mover(2)(found, lab)
    assert np.array_equal(moved["b_box"], again["b_box"]) and not np.array_equal(moved["b_box"], other["b_box"])
    assert np.allclose(moved["b_box"][:, 2:] - moved["b_box"][:, :2], 0)  # a box keeps its size
    assert 0.3 < (ball["ball"][:, :2] - 70).std() < 0.5
    assert (ball["ball"][:, 2] == 1).all()
    assert (lab["ball"][:, :2] == 70).all() and (found["d_xy"] == 50).all()  # those kept are left as they are


def test_reading_again_leaves_the_corrections_out_and_writes_nothing(tmp_path, monkeypatch, capsys):
    (tmp_path / analyse.DETECTIONS).write_bytes(b"")
    (tmp_path / "review.json").write_text(json.dumps({"corrections": [{"t": 1, "set": {"winner": "B"}}]}))
    before = sorted(p.name for p in tmp_path.iterdir())

    def read(folder, say, move):
        print("the tracker says something")
        analyse._CACHE["detections"] = (0.0, {})
        found = {"meta": {"fps": 60.0, "stride": 2}, "frame": np.arange(300)}
        return SimpleNamespace(info={}, found=found, events=[rally(7.0, id=1)])

    monkeypatch.setattr(analyse, "read", read)
    got = evaluate.reread(tmp_path)
    assert got["events"][0]["winner"] == "A"
    assert got["match"]["sources"] == [{"duration_s": 10.0}]
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert capsys.readouterr().out == ""
    assert not analyse._CACHE


def test_an_analysis_that_cannot_be_read_again_says_why(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="no detections"):
        evaluate.reread(tmp_path)
    (tmp_path / analyse.DETECTIONS).write_bytes(b"")
    monkeypatch.setattr(analyse, "read", lambda *_: None)
    with pytest.raises(ValueError, match="no court"):
        evaluate.reread(tmp_path)


def test_the_code_that_finds_the_ball_has_a_mark():
    assert evaluate.detection_code() == evaluate.detection_code() != ""
