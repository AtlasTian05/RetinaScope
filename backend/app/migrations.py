from pathlib import Path

from alembic import command
from alembic.config import Config


def upgrade_database(settings):
    from backend.app.storage import private_directory

    private_directory(settings.data_dir)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "migrations")
    )
    config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    command.upgrade(config, "head")
