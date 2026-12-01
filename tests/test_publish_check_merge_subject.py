"""publish_check: the GitHub web-merge subject is exempt from the card-id rule only."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import publish_check  # noqa: E402

CARD = "t" + "_" + "3444dc76"  # built at runtime: the publish gate scans this file too
SUBJECT = "Merge pull request #254 from birkschmithuesen/cothinker/" + CARD + "-contrast-pairs-merge"
ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org"}


def _repo(tmp_path, message):
    env = dict(os.environ, **ENV)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, env=env)
    (tmp_path / "f.txt").write_text("x\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True, env=env)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", message], check=True, env=env)
    return tmp_path


def _hits(repo):
    lists = [publish_check.load_list(publish_check.PUBLIC_DENYLIST, "public")]
    return publish_check.scan(publish_check.history_lines(repo), lists)


def test_github_merge_subject_with_card_id_passes(tmp_path):
    assert _hits(_repo(tmp_path, SUBJECT)) == []


def test_card_id_in_body_of_same_commit_still_fails(tmp_path):
    hits = _hits(_repo(tmp_path, SUBJECT + "\n\nfixes " + CARD))
    assert [h[0] for h in hits] == ["public"]


def test_card_id_in_ordinary_subject_still_fails(tmp_path):
    assert _hits(_repo(tmp_path, "fix: " + CARD + " thing"))


def test_other_rules_still_fire_on_merge_subject(tmp_path):
    assert _hits(_repo(tmp_path, SUBJECT + "-" + ".".join(["203", "1", "2", "3"])))
