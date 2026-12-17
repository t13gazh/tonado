"""Application settings loaded from environment / .env file."""

from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Paths. Exactly two places, and the reason for each one:
    #   /opt/tonado        the program and its configuration, including the
    #                      database and the .setup-complete marker that the
    #                      systemd units look for by absolute path
    #   ~/tonado/media     the music, because it is what grows and what the
    #                      service user owns
    # Both install paths set these through the environment (TONADO_DB_PATH,
    # TONADO_MEDIA_DIR); the defaults here are what a development machine uses.
    # They used to disagree: a third root, data_dir, existed and was never read
    # by anything, which is how the database ended up in two different places
    # depending on how a box had been installed. tests/test_paths_single_place.py
    # keeps the three files that name these paths in agreement.
    media_dir: Path = Path.home() / "tonado" / "media"
    db_path: Path = Path("/opt/tonado/config/tonado.db")

    # MPD
    mpd_host: str = "localhost"
    mpd_port: int = 6600

    # Hardware mode: "auto", "mock", "pi"
    hardware_mode: str = "auto"

    # Card behavior
    card_rescan_cooldown: float = 2.0
    card_remove_pauses: bool = False

    # Gyro
    gyro_enabled: bool = True
    gyro_sensitivity: str = "normal"  # "gentle", "normal", "wild"

    # Server
    host: str = "0.0.0.0"
    port: int = 8080

    model_config = {"env_prefix": "TONADO_", "env_file": ".env"}
