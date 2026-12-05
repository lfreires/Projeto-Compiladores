"""Configuração centralizada, lida de variáveis de ambiente (nunca de arquivos versionados)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    database_url: str = "postgresql+asyncpg://perimeter:perimeter@localhost:5432/perimeter"

    mqtt_host: str = "localhost"
    mqtt_port: int = 8883
    mqtt_username: str = "backend"
    mqtt_password: str = ""
    mqtt_ca_file: str = ""
    mqtt_topic_root: str = "perimeter/v1"

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "Central Perimetral <alarme@perimeter.local>"
    alert_email_to: str = ""

    # Dispositivo sem nenhuma mensagem há mais que isso é exibido como desatualizado.
    # 2,5 x o período do diag (30 s) tolera a perda de um heartbeat.
    stale_after_s: int = 75
    display_timezone: str = "America/Sao_Paulo"

    # Sessão do painel (D-020): expira após este tempo sem uso. `Secure` só pode ser desligado
    # no ambiente local em HTTP; fora dele o cookie só trafega em HTTPS.
    session_idle_hours: int = 12
    session_cookie_secure: bool = True

    @property
    def alert_recipients(self) -> list[str]:
        return [addr.strip() for addr in self.alert_email_to.split(",") if addr.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
