from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DB_USER: str = "root"
    DB_PASSWORD: str = "password1234"
    DB_HOST: str = "localhost"
    DB_PORT: str = "3306"
    DB_NAME: str = "ai_health"

    # Stage 5 로그인: JWT 설정
    # JWT_SECRET_KEY 기본값은 로컬 개발·테스트용입니다. 배포 시 .env에서 반드시 바꿉니다.
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-key-change-me-in-production-0000"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    model_config = {
        "env_file": ".env",
        "extra": "ignore"
    }


settings = Settings()
