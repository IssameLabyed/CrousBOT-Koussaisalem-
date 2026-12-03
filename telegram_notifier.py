import logging
from typing import Dict, Any, List, Tuple
import httpx
from .config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, PROXY_URL, School, IDF_CROUS_ACADEMIES
from .crous_client import extract_listing_price

logger = logging.getLogger("crous_bot.telegram")


class TelegramNotifier:
    def __init__(self, token: str = TELEGRAM_BOT_TOKEN, chat_id: str = TELEGRAM_CHAT_ID, proxy_url: str = PROXY_URL):
        self.token = token
        self.chat_id = chat_id
        self.proxy_url = proxy_url
        self.api_url = f"https://api.telegram.org/bot{self.token}"

    def is_configured(self) -> bool:
        return bool(self.token and self.chat_id)

    async def send_message(
        self,
        text: str,
        reply_markup: Dict[str, Any] = None
    ) -> bool:
        """Sends an HTML formatted message via Telegram Bot API."""
        if not self.is_configured():
            logger.warning("Telegram Bot Token or Chat ID not set. Skipping message.")
            return False

        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": False
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup

        url = f"{self.api_url}/sendMessage"
        try:
            async with httpx.AsyncClient(proxy=self.proxy_url, timeout=10.0) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    return True
                else:
                    logger.error(f"Telegram API error {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
        return False

    async def send_listing_alert(
        self,
        item: Dict[str, Any],
        school_evals: List[Tuple[School, float, int, str]],
        tool_id: str = "48"
    ) -> bool:
        """
        Sends an alert for a matching housing listing with commute details for all matching schools.
        """
        residence = item.get("residence") or {}
        res_name = residence.get("label", "Résidence CROUS")
        address = residence.get("address", "Île-de-France")
        item_title = item.get("label", "Chambre / Studio")
        item_id = item.get("id", "")
        price = extract_listing_price(item)
        price_str = f"{price:.2f} € / mois" if price else "Loyer à consulter"
        area = item.get("area")
        area_str = f" • {area} m²" if area else ""

        # Direct deep-link
        listing_url = f"https://trouverunlogement.lescrous.fr/tools/{tool_id}/accommodations/{item_id}"

        entity_name = ((residence.get("entity") or {}).get("name") or "").strip()
        academy_label = IDF_CROUS_ACADEMIES.get(
            entity_name.lower(),
            f"CROUS {entity_name}" if entity_name else "",
        )
        academy_line = f"🏛️ <b>Académie :</b> {academy_label}\n" if academy_label else ""

        # Coordinates for Google Maps
        loc = residence.get("location") or {}
        lat = loc.get("lat")
        lon = loc.get("lon")
        maps_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lon}" if lat and lon else "https://maps.google.com"

        # Build school commute summary lines
        school_lines = []
        for school, dist, transit_min, summary in school_evals:
            school_lines.append(
                f"• <b>{school.name} :</b> ~{transit_min} min ({summary}) | 📍 {dist} km"
            )
        schools_block = "\n".join(school_lines) if school_lines else "• Alerte sans filtre d'école (Mode Ville / France entière)"

        message = (
            f"🚨 <b>NOUVEAU LOGEMENT CROUS DÉTECTÉ !</b>\n\n"
            f"🏠 <b>Résidence :</b> {res_name}\n"
            f"🛏️ <b>Logement :</b> {item_title}{area_str}\n"
            f"💰 <b>Loyer :</b> {price_str}\n"
            f"📍 <b>Adresse :</b> {address}\n"
            f"{academy_line}\n"
            f"🎓 <b>Trajet vers vos écoles :</b>\n"
            f"{schools_block}\n\n"
            f"⚡ <i>Cliquez immédiatement ci-dessous pour réserver avant qu'il ne parte !</i>"
        )

        inline_keyboard = {
            "inline_keyboard": [
                [
                    {"text": "🔗 Réserver sur CROUS", "url": listing_url},
                    {"text": "📍 Google Maps", "url": maps_url}
                ]
            ]
        }

        return await self.send_message(message, reply_markup=inline_keyboard)

    async def send_test_message(self) -> bool:
        """Sends a verification test message to ensure Telegram delivery works."""
        test_text = (
            "✅ <b>CROUS Notifier Bot connecté avec succès !</b>\n\n"
            "Le bot surveille activement la plateforme CROUS pour <b>Paris / Île-de-France (60 km autour de 42 Paris + Priorité Cergy)</b>.\n"
            "Fréquence de vérification : toutes les <b>10 à 15 secondes</b>."
        )
        buttons = {
            "inline_keyboard": [
                [
                    {"text": "🌐 Tester le site CROUS", "url": "https://trouverunlogement.lescrous.fr"},
                    {"text": "📍 42 Paris", "url": "https://maps.google.com/?q=48.8967,2.3184"}
                ]
            ]
        }
        return await self.send_message(test_text, reply_markup=buttons)

    async def get_updates(self, offset: int = 0, timeout: int = 5) -> List[Dict[str, Any]]:
        """Long-polls Telegram for incoming messages."""
        if not self.is_configured():
            return []
        url = f"{self.api_url}/getUpdates"
        params = {"offset": offset, "timeout": timeout}
        try:
            async with httpx.AsyncClient(proxy=self.proxy_url, timeout=timeout + 5) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    return data.get("result", [])
        except Exception:
            pass
        return []

    async def send_sample_listing(self, tool_id: str = "48") -> bool:
        """Sends a realistic mock listing alert to test layout and buttons."""
        sample_item = {
            "id": "sample-42",
            "label": "Studio T1 - 18 m²",
            "price": 415.0,
            "area": 18,
            "residence": {
                "label": "Résidence Pajol",
                "address": "20 rue Pajol, 75018 Paris",
                "location": {"lat": 48.8872, "lon": 2.3615}
            }
        }
        school_evals = [
            (School("42_paris", "42 Paris", "", 48.8967, 2.3184, 30.0, 45, ["14", "13", "C", "T3b"]), 3.4, 18, "Direct via Ligne 14 / T3b")
        ]
        return await self.send_listing_alert(sample_item, school_evals, tool_id=tool_id)

