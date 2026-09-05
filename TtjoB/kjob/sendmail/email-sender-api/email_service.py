"""
Service d'envoi d'emails via SMTP Gmail
"""
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from typing import Optional, List

from config import settings
from schemas import EmailRequest, EmailResponse, EmailWithAttachmentRequest


class EmailService:
    """Service pour envoyer des emails via Gmail SMTP"""
    
    def __init__(self):
        self.smtp_host = settings.SMTP_HOST
        self.smtp_port = settings.SMTP_PORT
        self.smtp_user = settings.SMTP_USER
        self.smtp_password = settings.SMTP_PASSWORD
        
    def _create_server(self) -> smtplib.SMTP:
        """Crée une connexion SMTP sécurisée"""
        context = ssl.create_default_context()
        server = smtplib.SMTP(self.smtp_host, self.smtp_port)
        server.starttls(context=context)
        server.login(self.smtp_user, self.smtp_password)
        return server
    
    def _build_message(
        self, 
        to_email: str, 
        subject: str, 
        body: str, 
        is_html: bool = False,
        attachments: Optional[List[str]] = None
    ) -> MIMEMultipart:
        """Construit le message MIME"""
        message = MIMEMultipart("alternative")
        message["From"] = self.smtp_user
        message["To"] = to_email
        message["Subject"] = subject
        
        # Ajouter le corps du message
        content_type = "html" if is_html else "plain"
        message.attach(MIMEText(body, content_type, "utf-8"))
        
        # Ajouter les pièces jointes si présentes
        if attachments:
            for file_path in attachments:
                self._attach_file(message, file_path)
                
        return message
    
    def _attach_file(self, message: MIMEMultipart, file_path: str):
        """Attache un fichier au message"""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Fichier non trouvé: {file_path}")
            
        with open(path, "rb") as attachment:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(attachment.read())
            
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename= {path.name}",
        )
        message.attach(part)
    
    def send_email(self, email_data: EmailRequest) -> EmailResponse:
        """
        Envoie un email simple (texte ou HTML)
        
        Args:
            email_data: Données de l'email à envoyer
            
        Returns:
            EmailResponse: Résultat de l'envoi
        """
        try:
            # Créer le serveur SMTP et envoyer
            with self._create_server() as server:
                message = self._build_message(
                    to_email=email_data.to_email,
                    subject=email_data.subject,
                    body=email_data.body,
                    is_html=email_data.is_html
                )
                server.sendmail(
                    from_addr=self.smtp_user,
                    to_addrs=[email_data.to_email],
                    msg=message.as_string()
                )
            
            return EmailResponse(
                success=True,
                message=f"✅ Email envoyé avec succès à {email_data.to_email}",
                to_email=email_data.to_email,
                subject=email_data.subject
            )
            
        except smtplib.SMTPAuthenticationError:
            return EmailResponse(
                success=False,
                message="❌ Erreur d'authentification SMTP. Vérifiez vos identifiants Gmail.",
                to_email=email_data.to_email,
                subject=email_data.subject
            )
        except smtplib.SMTPRecipientsRefused:
            return EmailResponse(
                success=False,
                message=f"❌ Adresse email destinataire refusée: {email_data.to_email}",
                to_email=email_data.to_email,
                subject=email_data.subject
            )
        except Exception as e:
            return EmailResponse(
                success=False,
                message=f"❌ Erreur lors de l'envoi: {str(e)}",
                to_email=email_data.to_email,
                subject=email_data.subject
            )
    
    def send_email_with_attachments(
        self, 
        email_data: EmailWithAttachmentRequest
    ) -> EmailResponse:
        """
        Envoie un email avec pièces jointes
        
        Args:
            email_data: Données de l'email avec pièces jointes
            
        Returns:
            EmailResponse: Résultat de l'envoi
        """
        try:
            with self._create_server() as server:
                message = self._build_message(
                    to_email=email_data.to_email,
                    subject=email_data.subject,
                    body=email_data.body,
                    is_html=email_data.is_html,
                    attachments=email_data.attachments
                )
                server.sendmail(
                    from_addr=self.smtp_user,
                    to_addrs=[email_data.to_email],
                    msg=message.as_string()
                )
            
            return EmailResponse(
                success=True,
                message=f"✅ Email avec pièces jointes envoyé avec succès à {email_data.to_email}",
                to_email=email_data.to_email,
                subject=email_data.subject
            )
            
        except FileNotFoundError as e:
            return EmailResponse(
                success=False,
                message=f"❌ Fichier non trouvé: {str(e)}",
                to_email=email_data.to_email,
                subject=email_data.subject
            )
        except Exception as e:
            return EmailResponse(
                success=False,
                message=f"❌ Erreur lors de l'envoi: {str(e)}",
                to_email=email_data.to_email,
                subject=email_data.subject
            )
    
    def verify_smtp_connection(self) -> bool:
        """Vérifie que la connexion SMTP fonctionne"""
        try:
            with self._create_server() as server:
                return True
        except Exception:
            return False


# Instance globale du service
email_service = EmailService()
