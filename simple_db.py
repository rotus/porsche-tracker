#!/usr/bin/env python3
"""
Simple SQLite database module for Porsche Tracker
Uses built-in sqlite3 module instead of SQLAlchemy for better Python 3.13 compatibility
"""

import re
import sqlite3
from contextlib import closing
import json
from datetime import datetime
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class SimpleDB:
    def __init__(self, db_path="porsche_tracker.db"):
        self.db_path = db_path
        self.init_database()
    
    def get_connection(self):
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        return conn
    
    def init_database(self):
        """Initialize database with required tables"""
        conn = self.get_connection()
        try:
            # Create listings table
            conn.execute('''
                CREATE TABLE IF NOT EXISTS listings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cargurus_id TEXT UNIQUE NOT NULL,
                    make TEXT NOT NULL DEFAULT 'Porsche',
                    model TEXT,
                    year INTEGER,
                    trim TEXT,
                    price INTEGER NOT NULL,
                    mileage INTEGER,
                    condition TEXT DEFAULT 'Used',
                    exterior_color TEXT,
                    interior_color TEXT,
                    vin TEXT,
                    transmission TEXT,
                    drivetrain TEXT,
                    fuel_type TEXT,
                    dealer_name TEXT,
                    city TEXT,
                    state TEXT,
                    zip_code TEXT,
                    distance_from_user REAL,
                    url TEXT NOT NULL,
                    image_urls TEXT,
                    description TEXT,
                    first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    is_watched BOOLEAN DEFAULT 0
                )
            ''')
            
            # Create watch criteria table
            conn.execute('''
                CREATE TABLE IF NOT EXISTS watch_criteria (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    make TEXT DEFAULT 'Porsche',
                    models TEXT,  -- JSON array
                    min_year INTEGER,
                    max_year INTEGER,
                    min_price INTEGER,
                    max_price INTEGER,
                    conditions TEXT,  -- JSON array
                    max_mileage INTEGER,
                    max_distance REAL,
                    user_zip_code TEXT,
                    exterior_colors TEXT,  -- JSON array
                    interior_colors TEXT,  -- JSON array
                    transmissions TEXT,  -- JSON array
                    drivetrains TEXT,  -- JSON array
                    email_notifications BOOLEAN DEFAULT 1,
                    sms_notifications BOOLEAN DEFAULT 0,
                    notification_email TEXT,
                    notification_phone TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_checked DATETIME
                )
            ''')
            
            # Create price history table
            conn.execute('''
                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    listing_id INTEGER NOT NULL,
                    price INTEGER NOT NULL,
                    price_change INTEGER,
                    price_change_percentage REAL,
                    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    source TEXT DEFAULT 'cargurus',
                    mileage INTEGER,
                    days_on_market INTEGER,
                    FOREIGN KEY (listing_id) REFERENCES listings (id)
                )
            ''')
            
            # Create VIN data table
            conn.execute('''
                CREATE TABLE IF NOT EXISTS vin_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    listing_id INTEGER NOT NULL UNIQUE,
                    vin TEXT NOT NULL,
                    engine TEXT,
                    engine_size TEXT,
                    engine_cylinders INTEGER,
                    horsepower INTEGER,
                    torque TEXT,
                    plant_country TEXT,
                    plant_city TEXT,
                    plant_company_name TEXT,
                    optional_equipment TEXT,  -- JSON array
                    standard_equipment TEXT,  -- JSON array
                    msrp INTEGER,
                    market_value_estimate INTEGER,
                    market_value_source TEXT,
                    depreciation_rate REAL,
                    accident_history BOOLEAN,
                    service_records_count INTEGER,
                    previous_owners_count INTEGER,
                    title_issues TEXT,  -- JSON array
                    recall_count INTEGER DEFAULT 0,
                    open_recalls TEXT,  -- JSON array
                    completed_recalls TEXT,  -- JSON array
                    data_source TEXT,
                    api_response_raw TEXT,
                    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
                    data_quality_score REAL,
                    confidence_score REAL,
                    FOREIGN KEY (listing_id) REFERENCES listings (id)
                )
            ''')
            
            conn.execute("""
            CREATE TABLE IF NOT EXISTS search_criteria (
                id INTEGER PRIMARY KEY,
                min_year INTEGER,
                max_year INTEGER,
                max_mileage INTEGER,
                max_distance INTEGER DEFAULT 100,
                max_price INTEGER,
                user_zipcode TEXT DEFAULT '94526',
                trim TEXT DEFAULT 'GT3 RS',
                model TEXT DEFAULT '911',
                make TEXT DEFAULT 'Porsche',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """)
            conn.execute("""
                INSERT INTO search_criteria (min_year, max_mileage, max_price)
                SELECT 2015, 50000, 500000 WHERE NOT EXISTS (SELECT 1 FROM search_criteria)
            """)

            # Create indexes for better performance
            conn.execute('CREATE INDEX IF NOT EXISTS idx_listings_cargurus_id ON listings(cargurus_id)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_listings_active ON listings(is_active)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_listings_watched ON listings(is_watched)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_price_history_listing ON price_history(listing_id)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_watch_criteria_active ON watch_criteria(is_active)')
            
            conn.commit()
            logger.info("Database initialized successfully")
            
        except sqlite3.Error as e:
            logger.error(f"Database initialization error: {e}")
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def add_sample_data(self):
        """Add sample watch criteria for testing"""
        conn = self.get_connection()
        try:
            # Check if we already have data
            cursor = conn.execute('SELECT COUNT(*) FROM watch_criteria')
            count = cursor.fetchone()[0]
            
            if count > 0:
                logger.info("Sample data already exists")
                return
            
            # Add sample watch criteria
            sample_criteria = [
                {
                    'name': 'Dream 911',
                    'models': json.dumps(['911']),
                    'min_year': 2018,
                    'max_year': 2024,
                    'max_price': 200000,
                    'max_mileage': 50000,
                    'max_distance': 100.0,
                    'user_zip_code': '90210',
                    'exterior_colors': json.dumps(['Guards Red', 'GT Silver Metallic', 'Black']),
                    'conditions': json.dumps(['Used', 'CPO']),
                    'email_notifications': True,
                    'notification_email': 'user@example.com'
                },
                {
                    'name': 'Cayenne Family Car',
                    'models': json.dumps(['Cayenne']),
                    'min_year': 2019,
                    'max_year': 2024,
                    'max_price': 80000,
                    'max_mileage': 40000,
                    'max_distance': 50.0,
                    'user_zip_code': '90210',
                    'conditions': json.dumps(['Used', 'CPO', 'New']),
                    'email_notifications': True,
                    'notification_email': 'user@example.com'
                }
            ]
            
            for criteria in sample_criteria:
                conn.execute('''
                    INSERT INTO watch_criteria 
                    (name, models, min_year, max_year, max_price, max_mileage, max_distance, 
                     user_zip_code, exterior_colors, conditions, email_notifications, notification_email)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    criteria['name'], criteria['models'], criteria['min_year'], criteria['max_year'],
                    criteria['max_price'], criteria['max_mileage'], criteria['max_distance'],
                    criteria['user_zip_code'], criteria.get('exterior_colors'), criteria['conditions'],
                    criteria['email_notifications'], criteria['notification_email']
                ))
            
            conn.commit()
            logger.info("Sample data added successfully")
            
        except sqlite3.Error as e:
            logger.error(f"Error adding sample data: {e}")
            conn.rollback()
        finally:
            conn.close()
    
    # Listing methods
    # Only source-owned fields may be refreshed. Keep local watch state and identity.
    LISTING_FIELDS = (
        "make", "model", "year", "trim", "price", "mileage", "condition",
        "exterior_color", "interior_color", "vin", "transmission", "drivetrain",
        "fuel_type", "dealer_name", "city", "state", "zip_code",
        "distance_from_user", "url", "image_urls", "description",
    )

    def add_listing(self, listing_data: Dict) -> Optional[int]:
        """Insert a new listing only, returning None for duplicates."""
        try:
            with closing(self.get_connection()) as conn, conn:
                return self._insert_listing(conn, listing_data)
        except sqlite3.Error as exc:
            logger.warning("Could not insert listing: %s", exc)
            return None

    def _insert_listing(self, conn, data):
        fields = ["cargurus_id", *self.LISTING_FIELDS]
        values = {"make": "Porsche", "condition": "Used", **data}
        cursor = conn.execute(
            f"INSERT INTO listings ({', '.join(fields)}) VALUES ({', '.join('?' for _ in fields)})",
            [values.get(field) for field in fields],
        )
        conn.execute(
            "INSERT INTO price_history (listing_id, price) VALUES (?, ?)",
            (cursor.lastrowid, data.get("price")),
        )
        return cursor.lastrowid

    @staticmethod
    def _listing_id_from_url(url):
        match = re.search(
            r"(?:[/#]listing[/_-]|[?&#]listing(?:Id)?=)(\d+)(?=[/?&#]|$)", url or "", re.I
        )
        return match.group(1) if match else None

    def save_listing(self, data: Dict) -> bool:
        """Return True for a new car, False for a refresh. Failed writes raise."""
        if not isinstance(data, dict) or not data.get("cargurus_id"):
            raise ValueError("Missing listing identity")
        identity = str(data["cargurus_id"])
        legacy = re.fullmatch(r"real_cg_(\d+)_\d+", identity)
        if legacy:
            identity = legacy.group(1)
        elif identity.startswith(("selenium_", "scraped_", "real_cg_None_")):
            identity = self._listing_id_from_url(data.get("url"))
            if not identity:
                raise ValueError("No stable listing ID")
        data = dict(data, cargurus_id=identity)
        price = data.get("price")
        if price not in (None, ""):
            if not str(price).isascii() or not str(price).isdigit() or int(price) <= 0:
                raise ValueError("Expected a positive whole-dollar price")
            data = dict(data, price=int(price))
        elif price == "":
            data = dict(data, price=None)
        with closing(self.get_connection()) as conn, conn:
            # Serialize read-modify-write so concurrent refreshes share one baseline.
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT id, price FROM listings WHERE cargurus_id = ?",
                (identity,),
            ).fetchone()
            if existing is None and identity.isascii() and identity.isdigit():
                # Reuse a pre-upgrade row so its watch flag and price history survive.
                conn.create_function("listing_id_from_url", 1, self._listing_id_from_url)
                existing = conn.execute("""
                    SELECT id, price FROM listings
                    WHERE cargurus_id GLOB ? OR (
                        (cargurus_id GLOB 'selenium_*' OR cargurus_id GLOB 'scraped_*'
                         OR cargurus_id GLOB 'real_cg_None_*')
                        AND (url = ? OR listing_id_from_url(url) = ?)
                    )
                    ORDER BY is_watched DESC, id DESC LIMIT 1
                """, (f"real_cg_{identity}_[0-9]*", data.get("url"), identity)).fetchone()
                if existing is not None:
                    conn.execute("UPDATE listings SET cargurus_id = ? WHERE id = ?",
                                 (identity, existing["id"]))
            if existing is None:
                self._insert_listing(conn, data)
                return True
            self._refresh_listing(conn, existing, data)
            return False

    def _refresh_listing(self, conn, existing, data):
        fields = [field for field in self.LISTING_FIELDS if data.get(field) not in (None, "")]
        assignments = [f"{field} = ?" for field in fields]
        assignments.append("last_updated = CURRENT_TIMESTAMP")
        conn.execute(
            f"UPDATE listings SET {', '.join(assignments)} WHERE id = ?",
            [data[field] for field in fields] + [existing["id"]],
        )
        if "price" in fields:
            old_price = existing["price"]
            price = int(data["price"])
            if price != old_price:
                change = price - old_price
                percentage = 100 * change / old_price if old_price else None
                conn.execute(
                    "INSERT INTO price_history (listing_id, price, price_change, price_change_percentage) "
                    "VALUES (?, ?, ?, ?)",
                    (existing["id"], price, change, percentage),
                )

    def get_listing_by_cargurus_id(self, cargurus_id: str) -> Optional[Dict]:
        """Get listing by CarGurus ID"""
        conn = self.get_connection()
        try:
            cursor = conn.execute('SELECT * FROM listings WHERE cargurus_id = ?', (cargurus_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    
    def get_listing_by_id(self, listing_id: int) -> Optional[Dict]:
        """Get listing by ID"""
        conn = self.get_connection()
        try:
            cursor = conn.execute('SELECT * FROM listings WHERE id = ?', (listing_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    
    def get_active_listings(self, limit: int = 100) -> List[Dict]:
        """Get active listings"""
        conn = self.get_connection()
        try:
            cursor = conn.execute('''
                SELECT * FROM listings 
                WHERE is_active = 1 
                ORDER BY first_seen DESC 
                LIMIT ?
            ''', (limit,))
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()
    
    def get_watched_listings(self) -> List[Dict]:
        """Get watched listings"""
        conn = self.get_connection()
        try:
            cursor = conn.execute('''
                SELECT * FROM listings 
                WHERE is_watched = 1 AND is_active = 1 
                ORDER BY last_updated DESC
            ''')
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()
    
    def update_listing_price(self, listing_id: int, new_price: int) -> bool:
        """Update listing price and add to price history"""
        try:
            with closing(self.get_connection()) as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                existing = conn.execute(
                    "SELECT id, price FROM listings WHERE id = ?", (listing_id,)
                ).fetchone()
                if existing is None:
                    return False
                self._refresh_listing(conn, existing, {"price": new_price})
                return True
        except sqlite3.Error as exc:
            logger.error("Error updating listing price: %s", exc)
            return False

    def watch_listing(self, listing_id: int) -> bool:
        """Add listing to watch list"""
        return self._update_watch_status(listing_id, True)
    
    def unwatch_listing(self, listing_id: int) -> bool:
        """Remove listing from watch list"""
        return self._update_watch_status(listing_id, False)
    
    def _update_watch_status(self, listing_id: int, watched: bool) -> bool:
        """Update watch status for a listing"""
        conn = self.get_connection()
        try:
            cursor = conn.execute('''
                UPDATE listings 
                SET is_watched = ?, last_updated = CURRENT_TIMESTAMP 
                WHERE id = ?
            ''', (watched, listing_id))
            
            conn.commit()
            if not cursor.rowcount:
                return False
            action = "watched" if watched else "unwatched"
            logger.info(f"Listing {listing_id} {action}")
            return True
            
        except sqlite3.Error as e:
            logger.error(f"Error updating watch status: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    # Watch criteria methods
    def get_watch_criteria(self, active_only=False) -> List[Dict]:
        query = "SELECT * FROM watch_criteria"
        if active_only:
            query += " WHERE is_active = 1"
        with closing(self.get_connection()) as conn:
            return [dict(row) for row in conn.execute(query + " ORDER BY created_at DESC, id DESC")]

    def get_active_watch_criteria(self) -> List[Dict]:
        return self.get_watch_criteria(active_only=True)

    def toggle_watch_criteria(self, criteria_id):
        with closing(self.get_connection()) as conn, conn:
            cursor = conn.execute(
                "UPDATE watch_criteria SET is_active = NOT is_active WHERE id = ?", (criteria_id,)
            )
            return cursor.rowcount == 1

    def add_watch_criteria(self, criteria_data: Dict) -> Optional[int]:
        """Add new watch criteria"""
        conn = self.get_connection()
        try:
            cursor = conn.execute('''
                INSERT INTO watch_criteria 
                (name, models, min_year, max_year, min_price, max_price, max_mileage, 
                 max_distance, user_zip_code, exterior_colors, conditions, 
                 email_notifications, notification_email)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                criteria_data.get('name'),
                criteria_data.get('models'),
                criteria_data.get('min_year'),
                criteria_data.get('max_year'),
                criteria_data.get('min_price'),
                criteria_data.get('max_price'),
                criteria_data.get('max_mileage'),
                criteria_data.get('max_distance'),
                criteria_data.get('user_zip_code'),
                criteria_data.get('exterior_colors'),
                criteria_data.get('conditions'),
                criteria_data.get('email_notifications', True),
                criteria_data.get('notification_email')
            ))
            
            criteria_id = cursor.lastrowid
            conn.commit()
            logger.info(f"Added new watch criteria: {criteria_id}")
            return criteria_id
            
        except sqlite3.Error as e:
            logger.error(f"Error adding watch criteria: {e}")
            conn.rollback()
            return None
        finally:
            conn.close()
    
    # Price history methods
    def add_price_history(self, listing_id: int, price: int, price_change: int = None) -> bool:
        """Add price history record"""
        conn = self.get_connection()
        try:
            conn.execute('''
                INSERT INTO price_history (listing_id, price, price_change)
                VALUES (?, ?, ?)
            ''', (listing_id, price, price_change))
            
            conn.commit()
            return True
            
        except sqlite3.Error as e:
            logger.error(f"Error adding price history: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def get_price_history(self, listing_id: int) -> List[Dict]:
        """Get price history for a listing"""
        conn = self.get_connection()
        try:
            cursor = conn.execute('''
                SELECT * FROM price_history 
                WHERE listing_id = ? 
                ORDER BY recorded_at DESC, id DESC
            ''', (listing_id,))
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()
    
    # Statistics methods
    def get_dashboard_stats(self) -> Dict:
        """Get dashboard statistics"""
        conn = self.get_connection()
        try:
            stats = {}
            
            # Total active listings
            cursor = conn.execute('SELECT COUNT(*) FROM listings WHERE is_active = 1')
            stats['total_listings'] = cursor.fetchone()[0]
            
            # Watched listings
            cursor = conn.execute('SELECT COUNT(*) FROM listings WHERE is_watched = 1 AND is_active = 1')
            stats['watched_listings'] = cursor.fetchone()[0]
            
            # Active criteria
            cursor = conn.execute('SELECT COUNT(*) FROM watch_criteria WHERE is_active = 1')
            stats['active_criteria'] = cursor.fetchone()[0]
            
            # Recent price changes
            cursor = conn.execute('''
                SELECT COUNT(*) FROM price_history 
                WHERE recorded_at > datetime('now', '-7 days')
                AND price_change != 0
            ''')
            stats['recent_price_changes'] = cursor.fetchone()[0]
            
            return stats
            
        finally:
            conn.close()
    
    def search_listings(self, filters: Dict) -> List[Dict]:
        """Search listings with filters"""
        conn = self.get_connection()
        try:
            where_clauses = ['is_active = 1']
            params = []
            
            if filters.get('model'):
                where_clauses.append('model = ?')
                params.append(filters['model'])
            
            if filters.get('min_year'):
                where_clauses.append('year >= ?')
                params.append(filters['min_year'])
            
            if filters.get('max_year'):
                where_clauses.append('year <= ?')
                params.append(filters['max_year'])
            
            if filters.get('min_price'):
                where_clauses.append('price >= ?')
                params.append(filters['min_price'])
            
            if filters.get('max_price'):
                where_clauses.append('price <= ?')
                params.append(filters['max_price'])
            
            if filters.get('max_mileage'):
                where_clauses.append('mileage <= ?')
                params.append(filters['max_mileage'])
            
            where_sql = ' AND '.join(where_clauses)
            order_by = 'first_seen DESC'
            
            if filters.get('sort') == 'price_low':
                order_by = 'price ASC'
            elif filters.get('sort') == 'price_high':
                order_by = 'price DESC'
            elif filters.get('sort') == 'mileage':
                order_by = 'mileage ASC'
            elif filters.get('sort') == 'year':
                order_by = 'year DESC'
            
            query = f'''
                SELECT * FROM listings 
                WHERE {where_sql} 
                ORDER BY {order_by}
                LIMIT 100
            '''
            
            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
            
        finally:
            conn.close()
    
    GT3RS_FILTER = (
        "is_active = 1 AND make = 'Porsche' AND model = '911' "
        "AND replace(trim, ' ', '') LIKE '%GT3RS%'"
    )

    def get_gt3rs_market_data(self, generation: str = None) -> Dict:
        """Summarize active asking prices, independent of personal search filters."""
        generations = {
            "991.1": "year BETWEEN 2015 AND 2017",
            "991.2": "year BETWEEN 2018 AND 2019",
            "992": "year >= 2022",
        }
        where = self.GT3RS_FILTER + " AND price > 0"
        if generation in generations:
            where += " AND " + generations[generation]
        metrics = """
            COUNT(*) AS count, CAST(AVG(price) AS INTEGER) AS avg_price,
            MIN(price) AS min_price, MAX(price) AS max_price,
            CAST(AVG(mileage) AS INTEGER) AS avg_mileage
        """
        with closing(self.get_connection()) as conn, conn:
            conn.execute("BEGIN")
            totals = conn.execute(
                f"SELECT {metrics}, MIN(year) AS first_year, MAX(year) AS last_year FROM listings WHERE {where}"
            ).fetchone()
            by_generation = {}
            for name, condition in generations.items():
                row = conn.execute(
                    f"SELECT {metrics} FROM listings WHERE {where} AND {condition}"
                ).fetchone()
                if row["count"]:
                    by_generation[name] = dict(row)
            by_year = {
                row["year"]: dict(row) for row in conn.execute(
                    f"SELECT year, {metrics} FROM listings WHERE {where} "
                    "AND year IS NOT NULL GROUP BY year ORDER BY year DESC"
                )
            }
        return {
            "total_listings": totals["count"],
            "overall_avg_price": totals["avg_price"],
            "price_range": {"min": totals["min_price"], "max": totals["max_price"]},
            "year_range": {"min": totals["first_year"], "max": totals["last_year"]},
            "generation_data": by_generation,
            "year_data": by_year,
            "market_premium": None,
            "generated_at": datetime.utcnow().isoformat(),
        }

    def add_gt3rs_sample_data(self):
        """Add sample GT3 RS listings for testing"""
        sample_listings = [
            {
                'cargurus_id': 'gt3rs_991_1_2016',
                'model': '911',
                'year': 2016,
                'trim': 'GT3 RS',
                'price': 285000,
                'mileage': 5200,
                'condition': 'Used',
                'exterior_color': 'Guards Red',
                'interior_color': 'Black Alcantara',
                'dealer_name': 'Porsche Beverly Hills',
                'city': 'Beverly Hills',
                'state': 'CA',
                'url': None,  # Removed broken URL - will be populated by real scraping
                'vin': 'WP0AC2A92GS161234',
                'image_urls': 'https://images.unsplash.com/photo-1544636331-e26879cd4d9b?w=400&h=300&fit=crop&auto=format'  # Working Porsche image
            },
            {
                'cargurus_id': 'gt3rs_991_2_2019_demo',
                'model': '911',
                'year': 2019,
                'trim': 'GT3 RS',
                'price': 320000,
                'mileage': 2800,
                'condition': 'Used',
                'exterior_color': 'Racing Yellow',
                'interior_color': 'Black/Yellow',
                'dealer_name': 'Porsche Manhattan',
                'city': 'New York',
                'state': 'NY',
                'url': None,  # No URL for this demo listing
                'vin': 'WP0AC2A92KS161567',
                'image_urls': 'https://images.unsplash.com/photo-1552519507-da3b142c6e3d?w=400&h=300&fit=crop&auto=format'  # Working yellow Porsche image
            },
            {
                'cargurus_id': 'gt3rs_992_2023',
                'model': '911',
                'year': 2023,
                'trim': 'GT3 RS',
                'price': 380000,
                'mileage': 450,
                'condition': 'Used',
                'exterior_color': 'Shark Blue',
                'interior_color': 'Black/Blue',
                'dealer_name': 'Porsche North Scottsdale',
                'city': 'Scottsdale',
                'state': 'AZ',
                'url': None,  # Removed broken URL - will be populated by real scraping
                'vin': 'WP0AC2A92NS161890',
                'image_urls': 'https://images.unsplash.com/photo-1580273916550-e323be2ae537?w=400&h=300&fit=crop&auto=format'  # Working blue Porsche image
            }
        ]
        
        for listing_data in sample_listings:
            existing = self.get_listing_by_cargurus_id(listing_data['cargurus_id'])
            if not existing:
                self.add_listing(listing_data)
                logger.info(f"Added sample GT3 RS: {listing_data['year']} {listing_data['trim']}")

    SEARCH_FIELDS = ("min_year", "max_year", "max_mileage", "max_distance", "max_price")
    CURRENT_SEARCH = "SELECT * FROM search_criteria ORDER BY updated_at DESC, id DESC LIMIT 1"

    def get_search_criteria(self):
        with closing(self.get_connection()) as conn:
            return dict(conn.execute(self.CURRENT_SEARCH).fetchone())

    def update_search_criteria(self, **changes):
        """Omitted limits stay unchanged. Explicit null removes a limit."""
        with closing(self.get_connection()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            criteria = dict(conn.execute(self.CURRENT_SEARCH).fetchone())
            for field in self.SEARCH_FIELDS:
                if field not in changes:
                    continue
                value = changes[field]
                if value in (None, ""):
                    criteria[field] = None
                elif not str(value).isascii() or not str(value).isdigit() or len(str(value)) > 18:
                    raise ValueError(f"{field} must be a non-negative whole number")
                else:
                    criteria[field] = int(value)
            low, high = criteria["min_year"], criteria["max_year"]
            if low is not None and high is not None and low > high:
                raise ValueError("Minimum year cannot exceed maximum year")
            conn.execute("""
                UPDATE search_criteria SET min_year = :min_year, max_year = :max_year,
                    max_mileage = :max_mileage, max_distance = :max_distance,
                    max_price = :max_price, updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
            """, criteria)
            return True

    def get_filtered_recent_listings(self, limit=10):
        criteria = self.get_search_criteria()
        query = f"""
            SELECT * FROM listings WHERE {self.GT3RS_FILTER}
            AND (:min_year IS NULL OR year >= :min_year)
            AND (:max_year IS NULL OR year <= :max_year)
            AND (:max_mileage IS NULL OR mileage IS NULL OR mileage <= :max_mileage)
            AND (:max_price IS NULL OR price <= :max_price)
            AND (:max_distance IS NULL OR distance_from_user IS NULL OR distance_from_user <= :max_distance)
            ORDER BY first_seen DESC, id DESC LIMIT :limit
        """
        with closing(self.get_connection()) as conn:
            return [dict(row) for row in conn.execute(query, dict(criteria, limit=limit))]


# Global database instance
db = SimpleDB()
