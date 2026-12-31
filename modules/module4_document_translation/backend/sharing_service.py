"""Document sharing service with multiple delivery methods."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir, settings


class SharingService:
    """Share translated documents via email, WhatsApp, links, and QR codes."""

    def __init__(self):
        self.share_dir = get_module_output_dir("module4_document_translation") / "shares"
        self.share_dir.mkdir(parents=True, exist_ok=True)
        self.qr_dir = self.share_dir / "qr_codes"
        self.qr_dir.mkdir(parents=True, exist_ok=True)

    def create_share(
        self,
        document_id: str,
        method: str,
        recipient: Optional[str] = None,
        expires_in_hours: int = 72,
        language_code: str = "en-IN",
        include_original: bool = False,
        file_paths: list = None,
        base_url_override: Optional[str] = None,
    ) -> dict:
        """
        Create a shareable link for translated document.
        
        Args:
            document_id: Document ID
            method: Sharing method (email, whatsapp, link, qr)
            recipient: Email or phone number (for email/whatsapp)
            expires_in_hours: Link expiry time in hours
            language_code: Language for share message
            include_original: Include original document
            file_paths: List of file paths to share
            
        Returns:
            dict with share_code, share_url, qr_code_url, etc.
        """
        # Generate unique share code
        share_code = self._generate_share_code(document_id)
        
        # Calculate expiry
        expires_at = datetime.now(timezone.utc) + timedelta(hours=expires_in_hours)
        
        # Create share metadata
        share_data = {
            "share_code": share_code,
            "document_id": document_id,
            "method": method,
            "recipient": recipient,
            "language_code": language_code,
            "include_original": include_original,
            "file_paths": file_paths or [],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": expires_at.isoformat(),
            "access_count": 0,
            "status": "active",
        }
        
        # Save share metadata
        share_metadata_path = self.share_dir / f"{share_code}.json"
        share_metadata_path.write_text(json.dumps(share_data, indent=2))
        
        # Generate share URL pointing to the live FastAPI share endpoint
        base_url = (
            (base_url_override or "").rstrip("/")
            or settings.base_url.rstrip("/")
            or "https://ai-based-mutilingual-speech-assista-three.vercel.app"
        )
        share_url = f"{base_url}/api/document/shared/{share_code}"
        
        result = {
            "success": True,
            "share_code": share_code,
            "share_url": share_url,
            "qr_code_url": None,
            "method": method,
            "expires_at": expires_at.isoformat(),
            "message": self._get_share_message(method, language_code),
        }
        
        # Generate QR code if requested
        if method in ["qr", "link"]:
            qr_path = self._generate_qr_code(share_url, share_code)
            if qr_path:
                result["qr_code_url"] = f"/api/document/qr/{share_code}.png"
        
        # Send via email if method is email
        if method == "email" and recipient:
            self._send_email(recipient, share_url, language_code, document_id)
        
        # Generate WhatsApp link if method is whatsapp
        if method == "whatsapp":
            whatsapp_message = self._get_whatsapp_message(share_url, language_code)
            if recipient:
                # Format: https://wa.me/[phone]?text=[message]
                phone = recipient.replace("+", "").replace(" ", "")
                result["whatsapp_url"] = f"https://wa.me/{phone}?text={quote(whatsapp_message)}"
            else:
                # Generic WhatsApp share
                result["whatsapp_url"] = f"https://wa.me/?text={quote(whatsapp_message)}"
        
        return result

    def get_share_info(self, share_code: str, increment_access: bool = False) -> Optional[dict]:
        """
        Get share information and validate expiry.
        
        Args:
            share_code: Share code
            increment_access: Whether to increment access count
            
        Returns:
            Share metadata or None if expired/not found
        """
        share_metadata_path = self.share_dir / f"{share_code}.json"
        
        if not share_metadata_path.exists():
            return None
        
        try:
            share_data = json.loads(share_metadata_path.read_text())
            
            # Check expiry
            expires_at = datetime.fromisoformat(share_data["expires_at"])
            if datetime.now(timezone.utc) > expires_at:
                share_data["status"] = "expired"
                return share_data
            
            # Increment access count
            if increment_access:
                share_data["access_count"] = share_data.get("access_count", 0) + 1
                share_data["last_accessed"] = datetime.now(timezone.utc).isoformat()
                share_metadata_path.write_text(json.dumps(share_data, indent=2))
            
            return share_data
            
        except Exception as e:
            print(f"Error reading share info: {e}")
            return None

    def _generate_share_code(self, document_id: str) -> str:
        """Generate unique share code."""
        random_part = uuid.uuid4().hex[:8]
        hash_part = hashlib.md5(f"{document_id}{random_part}".encode()).hexdigest()[:8]
        return f"{random_part}{hash_part}"

    def _generate_qr_code(self, url: str, share_code: str) -> Optional[Path]:
        """Generate QR code for sharing URL."""
        try:
            import qrcode
            
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(url)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            
            qr_path = self.qr_dir / f"{share_code}.png"
            img.save(str(qr_path))
            
            return qr_path
            
        except ImportError:
            print("QR code library not installed. Install with: pip install qrcode[pil]")
            return None
        except Exception as e:
            print(f"QR code generation error: {e}")
            return None

    def _get_share_message(self, method: str, language_code: str) -> str:
        """Get localized share message."""
        messages = {
            "en-IN": "Your translated document is ready! Click the link to view and download.",
            "hi-IN": "आपका अनुवादित दस्तावेज़ तैयार है! देखने और डाउनलोड करने के लिए लिंक पर क्लिक करें।",
            "ta-IN": "உங்கள் மொழிபெயர்க்கப்பட்ட ஆவணம் தயார்! பார்க்க மற்றும் பதிவிறக்க இணைப்பை கிளிக் செய்யவும்.",
            "es": "¡Tu documento traducido está listo! Haz clic en el enlace para ver y descargar.",
            "fr": "Votre document traduit est prêt! Cliquez sur le lien pour le voir et le télécharger.",
        }
        return messages.get(language_code, messages["en-IN"])

    def _get_whatsapp_message(self, share_url: str, language_code: str) -> str:
        """Get WhatsApp message with share link."""
        intro = self._get_share_message("whatsapp", language_code)
        return f"{intro}\n\n{share_url}"

    def _send_email(self, recipient: str, share_url: str, language_code: str, document_id: str):
        """Send email with share link (placeholder - implement with SMTP/SendGrid)."""
        # TODO: Implement email sending
        # This would integrate with SMTP or email service like SendGrid, AWS SES, etc.
        print(f"Email would be sent to {recipient} with link: {share_url}")
        # For now, just log the email that would be sent
        pass

    def revoke_share(self, share_code: str) -> bool:
        """Revoke/delete a share link."""
        share_metadata_path = self.share_dir / f"{share_code}.json"
        
        if not share_metadata_path.exists():
            return False
        
        try:
            share_data = json.loads(share_metadata_path.read_text())
            share_data["status"] = "revoked"
            share_data["revoked_at"] = datetime.now(timezone.utc).isoformat()
            share_metadata_path.write_text(json.dumps(share_data, indent=2))
            return True
        except Exception:
            return False


# Global sharing service instance
sharing_service = SharingService()
