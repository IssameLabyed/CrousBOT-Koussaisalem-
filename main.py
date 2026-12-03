import asyncio
import logging
import random
import signal
import sys
from typing import List

from .config import (
    POLL_INTERVAL_MIN,
    POLL_INTERVAL_MAX,
    MAX_PRICE,
    CROUS_BOUNDS,
    CITY_PRESETS,
    load_schools,
    save_schools,
    School
)
from .database import (
    init_db,
    is_listing_seen,
    save_listing,
    get_cached_transit,
    cache_transit,
    get_stats
)
from .crous_client import CrousClient, extract_listing_price
from .geo_transit import evaluate_residence_for_school
from .telegram_notifier import TelegramNotifier

logger = logging.getLogger("crous_bot.main")


class CrousMonitor:
    def __init__(self):
        self.client = CrousClient()
        self.notifier = TelegramNotifier()
        self.schools: List[School] = []
        self.is_running = False
        self.check_count = 0
        self.telegram_offset = 0
        self.start_time = None
        self.active_bounds = CROUS_BOUNDS
        self.active_city = "paris"
        self.active_city_name = "Paris & Île-de-France"

    async def start(self):
        import time
        self.is_running = True
        self.start_time = time.time()
        init_db()
        self.schools = load_schools()
        logger.info(f"Loaded {len(self.schools)} target school(s): {[s.name for s in self.schools]}")

        # Resolve active CROUS tool ID (e.g. 48)
        tool_id = await self.client.resolve_active_tool_id()
        logger.info(f"Active CROUS Tool ID: {tool_id}")

        # Send Telegram startup alert
        if self.notifier.is_configured():
            schools_summary = ", ".join([f"{s.name} (max {s.max_distance_km}km / {s.max_transit_minutes}min)" for s in self.schools])
            await self.notifier.send_message(
                f"🚀 <b>CROUS Notifier Bot démarré avec succès sur le VPS !</b>\n\n"
                f"🎯 <b>Cibles configurées :</b> {schools_summary}\n"
                f"⏱️ <b>Intervalle de scan :</b> {POLL_INTERVAL_MIN:.0f} à {POLL_INTERVAL_MAX:.0f} secondes\n"
                f"📡 <b>Zone :</b> Île-de-France (Paris, Créteil, Versailles — max 60 km + Priorité Cergy)\n\n"
                f"💡 <i>Tapez /help dans ce chat pour voir les commandes disponibles.</i>"
            )

        logger.info(f"Starting monitoring loop ({POLL_INTERVAL_MIN}s - {POLL_INTERVAL_MAX}s) and Telegram listener...")
        await asyncio.gather(
            self._run_loop(),
            self._telegram_listener_loop()
        )

    async def _telegram_listener_loop(self):
        """Listens for user commands sent to the Telegram bot."""
        logger.info("Telegram command listener started.")
        while self.is_running:
            try:
                updates = await self.notifier.get_updates(offset=self.telegram_offset, timeout=5)
                for update in updates:
                    self.telegram_offset = update["update_id"] + 1
                    message = update.get("message") or {}
                    chat = message.get("chat") or {}
                    chat_id = str(chat.get("id", ""))
                    
                    # Only accept commands from configured chat ID
                    if chat_id != str(self.notifier.chat_id):
                        continue

                    text = (message.get("text") or "").strip().lower()
                    if not text:
                        continue

                    if text in ("/start", "/help"):
                        help_msg = (
                            "🤖 <b>CROUS Housing Bot - Menu</b>\n\n"
                            "Voici ce que vous pouvez faire directement ici :\n\n"
                            "🏙️ <b>Gestion de la Ville :</b>\n"
                            "• <b>/cities</b> - Voir la liste des villes supportées\n"
                            "• <b>/city [nom]</b> - Changer de ville (ex: <code>/city lyon</code> ou <code>/city all</code>)\n\n"
                            "🎓 <b>Écoles & Filtres :</b>\n"
                            "• <b>/schools</b> - Voir vos écoles sous surveillance\n"
                            "• <b>/distance [km]</b> - Modifier la distance max (ex: <code>/distance 40</code>)\n"
                            "• <b>/transit [min]</b> - Modifier le temps de trajet max (ex: <code>/transit 50</code>)\n"
                            "• <b>/addschool [Nom] [Lat] [Lon]</b> - Ajouter une école n'importe où\n\n"
                            "🔍 <b>Contrôle & Tests :</b>\n"
                            "• <b>/status</b> - État du bot, uptime et scans\n"
                            "• <b>/check</b> - Forcer un scan immédiat maintenant\n"
                            "• <b>/test</b> - Tester une alerte (bouton de réservation et maps)\n"
                        )
                        await self.notifier.send_message(help_msg)

                    elif text == "/cities":
                        city_list = [f"• <code>/city {k}</code> - {v['name']}" for k, v in CITY_PRESETS.items()]
                        msg = "🏙️ <b>Villes disponibles :</b>\n\n" + "\n".join(city_list) + "\n\n💡 <i>Tapez par exemple <code>/city lyon</code> ou <code>/city all</code> (France entière) pour basculer instantanément.</i>"
                        await self.notifier.send_message(msg)

                    elif text.startswith("/city"):
                        parts = text.split()
                        if len(parts) >= 2:
                            target_city = parts[1].lower().strip()
                            if target_city in CITY_PRESETS:
                                preset = CITY_PRESETS[target_city]
                                self.active_city = target_city
                                self.active_city_name = preset["name"]
                                self.active_bounds = preset["bounds"]

                                # Update schools if preset defines a default school
                                if preset.get("school"):
                                    new_school = School(**preset["school"])
                                    self.schools = [new_school]
                                    save_schools(self.schools)

                                await self.notifier.send_message(
                                    f"🏙️ <b>Ville active modifiée : {self.active_city_name}</b>\n\n"
                                    f"🎯 <b>Écoles surveillées :</b> {[s.name for s in self.schools]}\n"
                                    f"📡 <b>Zone de scan :</b> {self.active_city_name}\n"
                                    f"🔄 Le bot surveille désormais cette ville toutes les 10-15s !"
                                )
                            else:
                                await self.notifier.send_message(
                                    f"⚠️ Ville inconnue. Tapez <code>/cities</code> pour voir les villes supportées (ex: <code>/city lyon</code>, <code>/city lille</code>, <code>/city all</code>)."
                                )
                        else:
                            await self.notifier.send_message(
                                f"🏙️ <b>Ville actuellement surveillée :</b> {self.active_city_name}\n"
                                f"Pour changer, tapez par exemple : <code>/city lyon</code> ou <code>/cities</code>."
                            )

                    elif text.startswith("/addschool"):
                        # Format: /addschool "Nom de l'école" lat lon [distance_km] [transit_min]
                        import shlex
                        try:
                            args = shlex.split(text)
                            if len(args) >= 4:
                                s_name = args[1]
                                s_lat = float(args[2])
                                s_lon = float(args[3])
                                s_dist = float(args[4]) if len(args) >= 5 else 30.0
                                s_trans = int(args[5]) if len(args) >= 6 else 45
                                s_id = f"custom_{len(self.schools) + 1}"

                                new_s = School(
                                    id=s_id,
                                    name=s_name,
                                    address=s_name,
                                    lat=s_lat,
                                    lon=s_lon,
                                    max_distance_km=s_dist,
                                    max_transit_minutes=s_trans
                                )
                                self.schools.append(new_s)
                                save_schools(self.schools)
                                await self.notifier.send_message(
                                    f"✅ <b>Nouvelle école ajoutée : {s_name}</b>\n"
                                    f"📍 ({s_lat}, {s_lon}) | Max: {s_dist}km / {s_trans}min\n"
                                    f"🎓 Total sous surveillance : {len(self.schools)} école(s)."
                                )
                            else:
                                await self.notifier.send_message(
                                    "⚠️ Utilisation : <code>/addschool \"Nom École\" Latitude Longitude [DistanceMaxKm] [TransitMaxMin]</code>\n"
                                    "Exemple : <code>/addschool \"42 Lyon\" 45.7485 4.8272 25 45</code>"
                                )
                        except Exception as ex:
                            await self.notifier.send_message(f"⚠️ Erreur : {ex}")

                    elif text.startswith(("/distance", "/setdistance")):
                        parts = text.split()
                        if len(parts) >= 2:
                            try:
                                new_dist = float(parts[1])
                                for s in self.schools:
                                    s.max_distance_km = new_dist
                                save_schools(self.schools)
                                await self.notifier.send_message(
                                    f"✅ <b>Distance maximale mise à jour : {new_dist} km</b> pour vos écoles !"
                                )
                            except ValueError:
                                await self.notifier.send_message("⚠️ Format invalide. Exemple : <code>/distance 40</code>")
                        else:
                            curr = self.schools[0].max_distance_km if self.schools else 30.0
                            await self.notifier.send_message(
                                f"📏 Distance maximale actuelle : <b>{curr} km</b>.\n"
                                f"Pour la modifier, tapez par exemple : <code>/distance 45</code>"
                            )

                    elif text.startswith(("/transit", "/settransit")):
                        parts = text.split()
                        if len(parts) >= 2:
                            try:
                                new_transit = int(parts[1])
                                for s in self.schools:
                                    s.max_transit_minutes = new_transit
                                save_schools(self.schools)
                                await self.notifier.send_message(
                                    f"✅ <b>Temps de trajet maximum mis à jour : {new_transit} min</b> pour vos écoles !"
                                )
                            except ValueError:
                                await self.notifier.send_message("⚠️ Format invalide. Exemple : <code>/transit 60</code>")
                        else:
                            curr = self.schools[0].max_transit_minutes if self.schools else 45
                            await self.notifier.send_message(
                                f"🚇 Temps de trajet maximal actuel : <b>{curr} min</b>.\n"
                                f"Pour le modifier, tapez par exemple : <code>/transit 50</code>"
                            )

                    elif text == "/status":
                        import time
                        stats = get_stats()
                        uptime_sec = int(time.time() - (self.start_time or time.time()))
                        hours = uptime_sec // 3600
                        minutes = (uptime_sec % 3600) // 60
                        seconds = uptime_sec % 60
                        uptime_str = f"{hours}h {minutes}m {seconds}s"

                        status_msg = (
                            f"📊 <b>État du Bot en Direct :</b>\n\n"
                            f"🟢 <b>Statut :</b> En ligne et actif 24/7\n"
                            f"⏱️ <b>Uptime VPS :</b> {uptime_str}\n"
                            f"🔄 <b>Fréquence :</b> Toutes les {POLL_INTERVAL_MIN:.0f}-{POLL_INTERVAL_MAX:.0f}s\n"
                            f"🔍 <b>Scans effectués :</b> {self.check_count}\n"
                            f"📦 <b>Annonces en base :</b> {stats.get('total_listings_seen', 0)}\n"
                            f"🛠️ <b>Outil CROUS actif :</b> Tool #{self.client.tool_id}\n"
                        )
                        await self.notifier.send_message(status_msg)

                    elif text == "/schools":
                        lines = ["🎓 <b>Écoles configurées sous surveillance :</b>\n"]
                        for i, s in enumerate(self.schools, 1):
                            lines.append(
                                f"{i}. <b>{s.name}</b>\n"
                                f"   📍 {s.address}\n"
                                f"   📏 Max distance : {s.max_distance_km} km\n"
                                f"   🚇 Max trajet : {s.max_transit_minutes} min\n"
                                f"   ⚡ Lignes directes : {', '.join(s.direct_metro_lines) if s.direct_metro_lines else 'Toutes'}\n"
                            )
                        await self.notifier.send_message("\n".join(lines))

                    elif text == "/test":
                        await self.notifier.send_sample_listing(tool_id=self.client.tool_id)

                    elif text == "/check":
                        await self.notifier.send_message(f"🔎 <i>Scan CROUS en cours pour {self.active_city_name}...</i>")
                        items = await self.client.fetch_available_listings(bounds=self.active_bounds)
                        reply = f"✅ Scan terminé : <b>{len(items)}</b> logement(s) disponible(s) actuellement dans la zone ({self.active_city_name})."
                        await self.notifier.send_message(reply)

            except Exception as e:
                logger.error(f"Error in telegram listener: {e}")
                await asyncio.sleep(2.0)
            await asyncio.sleep(1.0)

    async def _run_loop(self):
        while self.is_running:
            self.check_count += 1
            try:
                await self._check_listings()
            except Exception as e:
                if str(e) == "RATE_LIMITED":
                    logger.warning("Cooling down for 45s due to rate-limit signal...")
                    await asyncio.sleep(45.0)
                else:
                    logger.error(f"Unexpected error in monitor loop: {e}", exc_info=True)

            # Jittered sleep between POLL_INTERVAL_MIN and POLL_INTERVAL_MAX
            sleep_duration = random.uniform(POLL_INTERVAL_MIN, POLL_INTERVAL_MAX)
            await asyncio.sleep(sleep_duration)

    async def _check_listings(self):
        items = await self.client.fetch_available_listings(bounds=self.active_bounds)
        if self.check_count % 30 == 0:
            logger.info(f"[Check #{self.check_count}] Active scan completed for {self.active_city_name}. Found {len(items)} listing(s) in zone.")

        for item in items:
            item_id = str(item.get("id", ""))
            if not item_id:
                continue

            # Check if already processed
            if is_listing_seen(item_id):
                continue

            # Price filter check
            price = extract_listing_price(item)
            if MAX_PRICE and price and price > MAX_PRICE:
                continue

            residence = item.get("residence") or {}
            res_id = str(residence.get("id") or residence.get("code") or item_id)
            title = item.get("label", "Logement CROUS")
            url = f"https://trouverunlogement.lescrous.fr/tools/{self.client.tool_id}/accommodations/{item_id}"

            # Evaluate against each configured school
            matching_evals = []
            for school in self.schools:
                cached = get_cached_transit(res_id, school.id)
                is_match, dist, transit_min, summary = await evaluate_residence_for_school(
                    residence, school, cached_transit=cached
                )
                # Cache transit evaluation (skip caching >max_distance sentinel 999)
                if (not cached or cached[0] == 999) and transit_min != 999:
                    cache_transit(res_id, school.id, dist, transit_min, summary)

                if is_match:
                    matching_evals.append((school, dist, transit_min, summary))

            # If it matches any configured schools OR if nationwide mode (/city all) is active
            is_valid_match = bool(matching_evals) or (self.active_city == "all") or (not self.schools)

            if is_valid_match:
                logger.info(
                    f"🎉 NEW MATCHING LISTING FOUND! ID: {item_id} | {residence.get('label')} | {title} | {price} €"
                )
                save_listing(item_id, res_id, title, price, url)
                await self.notifier.send_listing_alert(item, matching_evals, tool_id=self.client.tool_id)
            else:
                # Mark as seen so we don't re-evaluate non-matching listings
                save_listing(item_id, res_id, title, price, url)

    async def stop(self):
        logger.info("Stopping CROUS monitor...")
        self.is_running = False
        await self.client.close()
        logger.info("Monitor stopped cleanly.")


async def main():
    monitor = CrousMonitor()

    def handle_signal():
        asyncio.create_task(monitor.stop())

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, handle_signal)
        except NotImplementedError:
            # Signal handlers not implemented on Windows event loop
            pass

    try:
        await monitor.start()
    except asyncio.CancelledError:
        pass


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Exiting...")
