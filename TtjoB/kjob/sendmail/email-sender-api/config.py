"""
Configuration SMTP pour Gmail
"""
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuration de l'application"""
    
    # Configuration SMTP Gmail
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587  # Port TLS
    SMTP_USER: str = "ayied.ayied2003@gmail.com"
    SMTP_PASSWORD: str = "ybetmtdpibxecpca"  # Mot de passe d'application Gmail
    
    # Configuration de l'API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    DEBUG: bool = True
    
    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 10  # Nombre maximum d'emails par minute
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Instance globale des settings
settings = Settings()
