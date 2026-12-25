import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

# Avoid initializing the user's database when importing the Flask routes.
with patch("sqlite3.connect", return_value=sqlite3.connect(":memory:")):
    import simple_app
    from simple_db import SimpleDB


class TrackerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = SimpleDB(Path(directory.name) / "tracker.db")
        database = patch.object(simple_app, "db", self.db)
        database.start()
        self.addCleanup(database.stop)
        self.client = simple_app.app.test_client()
        self.car = dict(cargurus_id="first", url="https://example.org/1", year=2026,
                        model="911", trim="GT3 RS", price=300000, distance_from_user=70)

    def test_repeat_refresh_preserves_watch_and_history(self):
        self.assertTrue(self.db.save_listing(self.car))
        self.client.post("/api/watch-listing/1")
        update = dict(self.car, price=270000, is_watched=False, url=None)
        with ThreadPoolExecutor(max_workers=3) as pool:
            self.assertEqual(list(pool.map(self.db.save_listing, [update] * 3)), [False] * 3)
        watched = self.client.get("/api/watched-cars").json["watched_cars"]
        self.assertEqual(watched[0]["url"], self.car["url"])
        history = self.db.get_price_history(1)
        self.assertEqual([row["price"] for row in history], [270000, 300000])
        self.assertEqual(history[0]["price_change_percentage"], -10)
        self.assertIn(b"y: [300000, 270000]", self.client.get("/listing/1").data)
        self.assertEqual(self.db.get_dashboard_stats()["recent_price_changes"], 1)
        self.assertTrue(self.client.post("/api/unwatch-listing/1").json["success"])
        self.assertFalse(self.client.post("/api/watch-listing/999").json["success"])

    def test_upgrade_timestamped_identity_without_losing_watched_car(self):
        self.db.add_listing(dict(self.car, cargurus_id="real_cg_123_1000"))
        self.db.watch_listing(1)
        self.assertFalse(self.db.save_listing(dict(self.car, cargurus_id="123", price=290000)))
        self.assertFalse(self.db.save_listing(dict(self.car, cargurus_id="real_cg_123_2000", price=290000)))
        self.assertEqual(self.db.get_watched_listings()[0]["price"], 290000)
        self.assertEqual(self.db.get_gt3rs_market_data()["total_listings"], 1)
        self.assertEqual(len(self.db.get_price_history(1)), 2)

    def test_listing_link_variants_share_one_identity(self):
        original_id = self.db.add_listing(dict(
            self.car, cargurus_id="selenium_10_11", url="https://example.org/listing_123?old=1"
        ))
        self.db.watch_listing(original_id)
        for separator in ("-", "_", "/"):
            url = f"https://example.org/listing{separator}123?ref=search"
            self.db.save_listing(dict(self.car, cargurus_id="scraped_100_99", url=url, price=280000))
        self.assertEqual([car["cargurus_id"] for car in self.db.get_active_listings()], ["123"])
        self.assertEqual(self.db.get_watched_listings()[0]["id"], original_id)
        self.assertEqual(self.db.get_price_history(original_id)[0]["price_change"], -20000)

    def test_history_failure_rolls_back_insert_and_refresh(self):
        self.db.save_listing(self.car)
        with closing(self.db.get_connection()) as conn:
            conn.execute("""CREATE TRIGGER reject_history BEFORE INSERT ON price_history
                            BEGIN SELECT RAISE(ABORT, 'history unavailable'); END""")
        for identity in ("first", "second"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.save_listing(dict(self.car, cargurus_id=identity, price=250000))
        self.assertEqual([car["price"] for car in self.db.get_active_listings()], [300000])

    def test_dashboard_uses_active_asking_prices(self):
        self.assertIn(b"No active GT3 RS", self.client.get("/").data)
        result = simple_app.store_listings([
            self.car, dict(self.car, cargurus_id="second", trim="GT3RS", price=320000),
            dict(self.car, cargurus_id="third", trim="Carrera"), dict(self.car, price="unknown")
        ])
        self.assertEqual(result["failed_listings"], 1)
        self.assertEqual(result["new_listings"], 3)
        self.assertIn(b"$310,000", self.client.get("/").data)
        market = self.client.get("/api/gt3rs-data").json
        self.assertEqual(market["generation_data"]["992"]["count"], 2)
        self.assertEqual(market["year_data"]["2026"]["avg_price"], 310000)

    def test_clear_distance_preserves_other_limits_and_rejects_reversed_years(self):
        self.db.save_listing(self.car)
        url = "/api/update-search-criteria"
        self.assertEqual(self.client.post(url, json={"max_distance": "25"}).status_code, 200)
        self.assertEqual(self.db.get_filtered_recent_listings(), [])
        self.client.post(url, json={"max_distance": None})
        self.assertEqual(len(self.db.get_filtered_recent_listings()), 1)
        self.assertEqual(self.client.post(url, json={"max_year": 2010}).status_code, 400)
        saved = SimpleDB(self.db.db_path).get_search_criteria()
        self.assertIsNone(saved["max_distance"])
        self.assertEqual(saved["min_year"], 2015)
        self.assertIsNone(saved["max_year"])
        self.assertIn(b"Any distance", self.client.get("/search-criteria").data)

    def test_create_pause_and_resume_watch_criteria(self):
        response = self.client.post("/create-criteria", data={"name": "Weekend"}, follow_redirects=True)
        self.assertEqual(response.request.path, "/watch-criteria")
        self.assertIn(b"Weekend", response.data)
        url = "/api/criteria/1/toggle"
        self.assertEqual(self.client.post(url).status_code, 403)
        for expected in (0, 1):
            response = self.client.post(url, headers={"X-Requested-With": "XMLHttpRequest"})
            self.assertTrue(response.json["success"])
            self.assertEqual(len(self.db.get_active_watch_criteria()), expected)
            self.assertIn(b"Weekend", self.client.get("/watch-criteria").data)
