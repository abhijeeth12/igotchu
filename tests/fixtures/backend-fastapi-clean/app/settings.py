from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    sentry_dsn: str = ""
    partner_api_url: str


settings = Settings()
