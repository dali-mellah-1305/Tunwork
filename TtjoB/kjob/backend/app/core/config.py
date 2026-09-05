from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///../data/jobs.db"
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = "ayied.ayied2003@gmail.com"
    SMTP_PASSWORD: str = "ybetmtdpibxecpca"
    RECIPIENTS_STR: str = "abdelkarim.mars@gmail.com,aayed8815@gmail.com"

    @property
    def RECIPIENTS(self) -> List[str]:
        return [r.strip() for r in self.RECIPIENTS_STR.split(",") if r.strip()]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

settings = Settings()
