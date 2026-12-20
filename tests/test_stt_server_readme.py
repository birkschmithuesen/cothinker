"""The stt_server README names only start commands and files that exist."""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
README = REPO / "stt" / "fundusapps" / "stt_server" / "README.md"


def test_readme_names_no_missing_scripts_or_requirements():
    text = README.read_text(encoding="utf-8")
    for ref in re.findall(r"scripts[/\\]run_stt\.\w+", text):
        assert (REPO / "stt" / ref.replace("\\", "/")).exists(), ref
    assert "requirements/requirements.txt" not in text


def test_readme_requirements_file_exists():
    text = README.read_text(encoding="utf-8")
    assert "requirements-vserver.txt" in text
    assert (REPO / "stt" / "requirements-vserver.txt").is_file()


def test_readme_start_command_is_the_module_entry_point():
    text = README.read_text(encoding="utf-8")
    assert "python -m fundusapps.stt_server" in text
    assert (REPO / "stt" / "fundusapps" / "stt_server" / "__main__.py").is_file()


def test_readme_engines_match_the_backend_subcommands():
    text = README.read_text(encoding="utf-8")
    args_py = (REPO / "stt/fundusapps/stt_server/args.py").read_text(encoding="utf-8")
    for engine in re.findall(r"subparsers\.add_parser\(\s*'([\w-]+)'", args_py):
        assert f"`{engine}`" in text, engine
