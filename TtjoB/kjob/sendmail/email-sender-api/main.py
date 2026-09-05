"""
API FastAPI - Service d'envoi d'emails via Gmail SMTP
Documentation interactive: http://localhost:8000/docs
"""
from fastapi import FastAPI, HTTPException, status, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional, List
import os
import sys
import tempfile

# Configuration de l'encodage de la console pour Windows
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from config import settings
from schemas import (
    EmailRequest, 
    EmailResponse, 
    EmailWithAttachmentRequest,
    HealthResponse
)
from email_service import email_service


# ============================================================
# CREATION DE L'APPLICATION FASTAPI
# ============================================================
app = FastAPI(
    title="📧 Email Sender API",
    description="""
    API professionnelle pour envoyer des emails via Gmail SMTP.
    
    ## Fonctionnalités
    
    * **Envoi d'emails simples** - Envoie des emails en texte ou HTML
    * **Envoi avec pièces jointes** - Joindre des fichiers aux emails
    * **Health check** - Vérifier l'état de l'API et la connexion SMTP
    
    ## Configuration
    
    L'API utilise votre compte Gmail (`ayied.ayied2003@gmail.com`) pour envoyer les emails.
    Le mot de passe d'application est déjà configuré dans `config.py`.
    
    ## Utilisation
    
    1. Envoyez une requête POST à `/send-email` avec les détails de l'email
    2. L'API retourne immédiatement le résultat (succès ou erreur)
    """,
    version="1.0.0",
    contact={
        "name": "Support Email API",
        "email": "ayied.ayied2003@gmail.com"
    },
    docs_url="/docs",
    redoc_url="/redoc"
)

# ============================================================
# MIDDLEWARE CORS (pour permettre les requêtes depuis n'importe où)
# ============================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Autorise toutes les origines (à restreindre en production)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# ENDPOINTS
# ============================================================

@app.get("/", tags=["🏠 Accueil"])
async def root():
    """Page d'accueil de l'API"""
    return {
        "message": "Bienvenue sur l'API Email Sender!",
        "documentation": "/docs",
        "endpoints": {
            "health": "GET /health",
            "send_email": "POST /send-email",
            "send_with_attachments": "POST /send-email-with-attachments"
        }
    }


@app.get("/health", response_model=HealthResponse, tags=["❤️ Health Check"])
async def health_check():
    """
    Vérifie l'état de l'API et la connexion SMTP.
    
    Returns:
        HealthResponse: Statut de l'API et configuration SMTP
    """
    smtp_ok = email_service.verify_smtp_connection()
    return HealthResponse(
        status="✅ API en ligne" if smtp_ok else "⚠️ API en ligne mais SMTP non configuré",
        smtp_configured=smtp_ok
    )


@app.post(
    "/send-email",
    response_model=EmailResponse,
    status_code=status.HTTP_200_OK,
    tags=["📨 Envoi d'emails"],
    summary="Envoyer un email simple"
)
async def send_email(email_request: EmailRequest):
    """
    Envoie un email simple (texte ou HTML) à un destinataire.
    
    Args:
        email_request: Les détails de l'email (destinataire, sujet, contenu)
        
    Returns:
        EmailResponse: Résultat de l'opération d'envoi
        
    Example:
        ```json
        {
            "to_email": "destinataire@example.com",
            "subject": "Mon sujet",
            "body": "Contenu de mon email",
            "is_html": false
        }
        ```
    """
    result = email_service.send_email(email_request)
    
    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.message
        )
    
    return result


@app.post(
    "/send-email-html",
    response_model=EmailResponse,
    status_code=status.HTTP_200_OK,
    tags=["📨 Envoi d'emails"],
    summary="Envoyer un email au format HTML"
)
async def send_html_email(email_request: EmailRequest):
    """
    Envoie un email au format HTML avec mise en forme.
    
    Le champ `body` doit contenir du code HTML valide.
    Mettez `is_html` à `true`.
    
    Args:
        email_request: Les détails de l'email avec contenu HTML
        
    Returns:
        EmailResponse: Résultat de l'opération d'envoi
        
    Example:
        ```json
        {
            "to_email": "destinataire@example.com",
            "subject": "Email stylisé",
            "body": "<h1>Bonjour!</h1><p>Ceci est un <b>email HTML</b>.</p>",
            "is_html": true
        }
        ```
    """
    # Forcer is_html à True pour cet endpoint
    email_request.is_html = True
    result = email_service.send_email(email_request)
    
    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.message
        )
    
    return result


@app.post(
    "/send-email-with-attachments",
    response_model=EmailResponse,
    status_code=status.HTTP_200_OK,
    tags=["📎 Pièces jointes"],
    summary="Envoyer un email avec fichiers joints"
)
async def send_email_with_attachments(
    to_email: str = Form(..., description="Adresse email du destinataire"),
    subject: str = Form(..., description="Sujet de l'email"),
    body: str = Form(..., description="Contenu du message"),
    is_html: bool = Form(False, description="True si le body est au format HTML"),
    files: List[UploadFile] = File(..., description="Fichiers à joindre")
):
    """
    Envoie un email avec des pièces jointes (multipart/form-data).
    
    Utilisez ce endpoint pour envoyer des fichiers avec votre email.
    Supporte plusieurs fichiers simultanément.
    
    Args:
        to_email: Adresse du destinataire
        subject: Sujet de l'email
        body: Contenu du message
        is_html: Format HTML ou texte
        files: Liste des fichiers à joindre
        
    Returns:
        EmailResponse: Résultat de l'opération d'envoi
    """
    # Sauvegarder temporairement les fichiers uploadés
    temp_files = []
    try:
        for file in files:
            if file.filename:
                # Créer un fichier temporaire
                temp_dir = tempfile.gettempdir()
                temp_path = os.path.join(temp_dir, file.filename)
                
                with open(temp_path, "wb") as buffer:
                    content = await file.read()
                    buffer.write(content)
                
                temp_files.append(temp_path)
        
        # Créer la requête avec pièces jointes
        email_data = EmailWithAttachmentRequest(
            to_email=to_email,
            subject=subject,
            body=body,
            is_html=is_html,
            attachments=temp_files
        )
        
        # Envoyer l'email
        result = email_service.send_email_with_attachments(email_data)
        
        if not result.success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.message
            )
        
        return result
        
    finally:
        # Nettoyer les fichiers temporaires
        for temp_path in temp_files:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except Exception:
                pass


@app.post(
    "/send-to-yourself",
    response_model=EmailResponse,
    status_code=status.HTTP_200_OK,
    tags=["📨 Envoi d'emails"],
    summary="S'envoyer un email à soi-même"
)
async def send_to_yourself(subject: str = Form(...), body: str = Form(...), is_html: bool = Form(False)):
    """
    S'envoie un email à soi-même (à ayied.ayied2003@gmail.com).
    
    Args:
        subject: Sujet de l'email
        body: Contenu du message
        is_html: Format HTML ou texte
        
    Returns:
        EmailResponse: Résultat de l'envoi
    """
    email_request = EmailRequest(
        to_email=settings.SMTP_USER,
        subject=subject,
        body=body,
        is_html=is_html
    )
    
    result = email_service.send_email(email_request)
    
    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.message
        )
    
    return result


# ============================================================
# GESTIONNAIRES D'ERREURS
# ============================================================

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Gestionnaire d'erreurs global"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": f"Erreur interne: {str(exc)}"
        }
    )


# ============================================================
# POINT D'ENTREE
# ============================================================

if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("📧 EMAIL SENDER API - FastAPI")
    print("=" * 60)
    print(f"🌐 URL: http://{settings.API_HOST}:{settings.API_PORT}")
    print(f"📚 Documentation: http://{settings.API_HOST}:{settings.API_PORT}/docs")
    print(f"📧 Email configuré: {settings.SMTP_USER}")
    print("=" * 60)
    
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG
    )
