from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from old_ui_adapter.reports import end


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    kernel: Annotated[str, Field(pattern=r"^http://[^/]+$")]
    transcript_node: str
    chat_node: str
    port: int
    old_repository: Path
    data: Path


def read_settings(file: Path) -> Settings:
    try:
        settings = Settings.model_validate_json(file.read_bytes())
    except (OSError, ValidationError) as error:
        end(f"The settings are wrong: {error}")
    folder = file.resolve().parent
    old_repository = folder / settings.old_repository
    if not (old_repository / "surfaces" / "contract").is_dir():
        end(
            f"The old repository is not in {old_repository}. "
            "Its submodule comes with: git submodule update --init"
        )
    data = folder / settings.data
    return settings.model_copy(update={"old_repository": old_repository, "data": data})
