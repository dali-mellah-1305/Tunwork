"""
Schémas Pydantic pour la validation des données
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


class EmailRequest(BaseModel):
    """Schéma pour l'envoi d'un email simple"""
    to_email: EmailStr = Field(..., description="Adresse email du destinataire")
    subject: str = Field(..., min_length=1, max_length=200, description="Sujet de l'email")
    body: str = Field(..., min_length=1, description="Contenu du message (texte ou HTML)")
    is_html: bool = Field(default=False, description="True si le body est au format HTML")
    
    class Config:
        json_schema_extra = {
            "example": {
                "to_email": "destinataire@example.com",
                "subject": "Test d'envoi d'email",
                "body": "Bonjour, ceci est un test d'envoi d'email via FastAPI!",
                "is_html": False
            }
        }


class EmailWithAttachmentRequest(EmailRequest):
    """Schéma pour l'envoi d'un email avec pièces jointes"""
    attachments: Optional[List[str]] = Field(
        default=None, 
        description="Liste des chemins de fichiers à joindre"
    )


class EmailResponse(BaseModel):
    """Schéma de réponse après envoi d'email"""
    success: bool = Field(..., description="True si l'email a été envoyé avec succès")
    message: str = Field(..., description="Message de confirmation ou d'erreur")
    timestamp: datetime = Field(default_factory=datetime.now, description="Date et heure de l'envoi")
    to_email: str = Field(..., description="Adresse du destinataire")
    subject: str = Field(..., description="Sujet de l'email envoyé")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Email envoyé avec succès à destinataire@example.com",
                "timestamp": "2026-05-24T10:30:00",
                "to_email": "destinataire@example.com",
                "subject": "Test d'envoi d'email"
            }
        }


class HealthResponse(BaseModel):
    """Schéma pour le health check"""
    status: str = Field(..., description="Statut de l'API")
    timestamp: datetime = Field(default_factory=datetime.now)
    smtp_configured: bool = Field(..., description="True si la configuration SMTP est valide")
