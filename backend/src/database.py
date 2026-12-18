"""
ROB-06 Konveyör Renk Ayırıcı - Veri Tabanı Modülü (SQLite3)
BM 222 Veri Tabanı Yönetim Sistemleri standartlarına uygun ilişkisel şema yönetimi.
"""

import sqlite3
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple


class DatabaseManager:
    """SQLite veritabanı yönetim ve toplulaştırma sorguları sınıfı."""

    def __init__(self, db_path: str = "rob06_conveyor_sorter/data/conveyor.db"):
        self.db_path = db_path
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        """Yeni bir veritabanı bağlantısı döndürür."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self) -> None:
        """Tabloları ve indeksleri oluşturur."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Shifts Tablosu
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS shifts (
                shift_id TEXT PRIMARY KEY,
                operator_name TEXT NOT NULL,
                start_time DATETIME NOT NULL,
                end_time DATETIME,
                target_count INTEGER DEFAULT 200,
                method TEXT CHECK(method IN ('CAMERA', 'TCS34725', 'HYBRID')) NOT NULL,
                lighting_condition TEXT CHECK(lighting_condition IN ('NORMAL', 'DIM', 'BRIGHT')) DEFAULT 'NORMAL',
                status TEXT CHECK(status IN ('ACTIVE', 'COMPLETED', 'ABORTED')) DEFAULT 'ACTIVE'
            );
            """)

            # 2. Pieces Tablosu
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS pieces (
                piece_id INTEGER PRIMARY KEY AUTOINCREMENT,
                shift_id TEXT NOT NULL,
                sequence_no INTEGER NOT NULL,
                detection_timestamp DATETIME NOT NULL,
                method TEXT CHECK(method IN ('CAMERA', 'TCS34725')) NOT NULL,
                detected_color TEXT CHECK(detected_color IN ('RED', 'GREEN', 'BLUE', 'UNKNOWN')) NOT NULL,
                actual_color TEXT CHECK(actual_color IN ('RED', 'GREEN', 'BLUE', 'UNKNOWN')),
                target_bin INTEGER NOT NULL,
                is_misclassified INTEGER GENERATED ALWAYS AS (
                    CASE WHEN actual_color IS NOT NULL AND detected_color != actual_color THEN 1 ELSE 0 END
                ) STORED,
                raw_hsv_h REAL,
                raw_hsv_s REAL,
                raw_hsv_v REAL,
                raw_tcs_r INTEGER,
                raw_tcs_g INTEGER,
                raw_tcs_b INTEGER,
                raw_tcs_c INTEGER,
                calculated_delay_ms REAL,
                actual_delay_ms REAL,
                processing_time_ms REAL,
                sorting_status TEXT CHECK(sorting_status IN ('SORTED', 'MISSED', 'JAMMED')) DEFAULT 'SORTED',
                FOREIGN KEY(shift_id) REFERENCES shifts(shift_id) ON DELETE CASCADE,
                UNIQUE(shift_id, sequence_no)
            );
            """)

            # 3. Downtimes Tablosu
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS downtimes (
                downtime_id INTEGER PRIMARY KEY AUTOINCREMENT,
                shift_id TEXT NOT NULL,
                start_time DATETIME NOT NULL,
                end_time DATETIME,
                duration_seconds REAL,
                reason TEXT NOT NULL,
                FOREIGN KEY(shift_id) REFERENCES shifts(shift_id) ON DELETE CASCADE
            );
            """)

            # 4. System Logs Tablosu
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                level TEXT CHECK(level IN ('INFO', 'WARN', 'ERROR')),
                source TEXT NOT NULL,
                message TEXT NOT NULL
            );
            """)

            # İndeksler
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_pieces_shift_time ON pieces(shift_id, detection_timestamp);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_pieces_color ON pieces(detected_color);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_pieces_misclassified ON pieces(shift_id, is_misclassified);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_downtimes_shift ON downtimes(shift_id);")
            conn.commit()

    def start_shift(self, shift_id: str, operator_name: str, method: str = "CAMERA",
                    lighting_condition: str = "NORMAL", target_count: int = 200,
                    start_time: Optional[datetime] = None) -> None:
        """Yeni bir vardiya başlatır."""
        now = (start_time or datetime.now()).isoformat()
        with self.get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO shifts (shift_id, operator_name, start_time, target_count, method, lighting_condition, status)
                VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE');
            """, (shift_id, operator_name, now, target_count, method, lighting_condition))
            conn.commit()

    def end_shift(self, shift_id: str, end_time: Optional[datetime] = None, status: str = "COMPLETED") -> None:
        """Vardiyayı tamamlar."""
        now = (end_time or datetime.now()).isoformat()
        with self.get_connection() as conn:
            conn.execute("""
                UPDATE shifts SET end_time = ?, status = ? WHERE shift_id = ?;
            """, (now, status, shift_id))
            conn.commit()

    def record_piece(self, shift_id: str, sequence_no: int, method: str,
                     detected_color: str, target_bin: int,
                     actual_color: Optional[str] = None,
                     raw_hsv: Optional[Tuple[float, float, float]] = None,
                     raw_tcs: Optional[Tuple[int, int, int, int]] = None,
                     calculated_delay_ms: float = 0.0,
                     actual_delay_ms: float = 0.0,
                     processing_time_ms: float = 0.0,
                     sorting_status: str = "SORTED",
                     detection_timestamp: Optional[datetime] = None) -> int:
        """Bir parça ayırma olayını kaydeder."""
        ts = (detection_timestamp or datetime.now()).isoformat()
        hsv_h, hsv_s, hsv_v = raw_hsv if raw_hsv else (None, None, None)
        tcs_r, tcs_g, tcs_b, tcs_c = raw_tcs if raw_tcs else (None, None, None, None)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO pieces (
                    shift_id, sequence_no, detection_timestamp, method,
                    detected_color, actual_color, target_bin,
                    raw_hsv_h, raw_hsv_s, raw_hsv_v,
                    raw_tcs_r, raw_tcs_g, raw_tcs_b, raw_tcs_c,
                    calculated_delay_ms, actual_delay_ms, processing_time_ms,
                    sorting_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                shift_id, sequence_no, ts, method,
                detected_color, actual_color, target_bin,
                hsv_h, hsv_s, hsv_v,
                tcs_r, tcs_g, tcs_b, tcs_c,
                calculated_delay_ms, actual_delay_ms, processing_time_ms,
                sorting_status
            ))
            conn.commit()
            return cursor.lastrowid

    def record_downtime(self, shift_id: str, start_time: datetime, end_time: datetime, reason: str) -> None:
        """Bant duruş süresini kaydeder."""
        duration = (end_time - start_time).total_seconds()
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO downtimes (shift_id, start_time, end_time, duration_seconds, reason)
                VALUES (?, ?, ?, ?, ?);
            """, (shift_id, start_time.isoformat(), end_time.isoformat(), duration, reason))
            conn.commit()

    def get_shift_summary(self, shift_id: str) -> Dict[str, Any]:
        """Vardiya üst seviye metriklerini hesaplayan SQL sorgusu."""
        query = """
        SELECT 
            s.shift_id,
            s.operator_name,
            s.method,
            s.lighting_condition,
            s.start_time,
            s.end_time,
            s.target_count,
            COUNT(p.piece_id) AS total_processed,
            SUM(CASE WHEN p.sorting_status = 'SORTED' THEN 1 ELSE 0 END) AS successfully_sorted,
            COALESCE(SUM(p.is_misclassified), 0) AS total_misclassified,
            ROUND(AVG(p.processing_time_ms), 2) AS avg_processing_time_ms,
            ROUND(AVG(p.actual_delay_ms), 2) AS avg_delay_ms
        FROM shifts s
        LEFT JOIN pieces p ON s.shift_id = p.shift_id
        WHERE s.shift_id = ?
        GROUP BY s.shift_id;
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            row = cursor.execute(query, (shift_id,)).fetchone()
            if not row:
                return {}
            data = dict(row)
            tot = data["total_processed"] or 0
            misc = data["total_misclassified"] or 0
            data["accuracy_pct"] = round(100.0 * (tot - misc) / tot, 2) if tot > 0 else 0.0
            return data

    def get_color_distribution(self, shift_id: str) -> List[Dict[str, Any]]:
        """Renk bazlı ayrıştırma dağılımını veren GROUP BY sorgusu."""
        query = """
        SELECT 
            detected_color,
            target_bin,
            COUNT(*) AS piece_count,
            ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM pieces WHERE shift_id = ?), 2) AS ratio_pct,
            ROUND(AVG(processing_time_ms), 2) AS avg_processing_ms
        FROM pieces
        WHERE shift_id = ?
        GROUP BY detected_color, target_bin
        ORDER BY target_bin ASC;
        """
        with self.get_connection() as conn:
            rows = conn.execute(query, (shift_id, shift_id)).fetchall()
            return [dict(r) for r in rows]

    def get_hourly_production_rates(self, shift_id: str) -> List[Dict[str, Any]]:
        """Saatlik üretim debisi ve renk kırılımı."""
        query = """
        SELECT 
            strftime('%Y-%m-%d %H:00:00', detection_timestamp) AS hour_window,
            COUNT(*) AS pieces_per_hour,
            SUM(CASE WHEN detected_color = 'RED' THEN 1 ELSE 0 END) AS red_count,
            SUM(CASE WHEN detected_color = 'GREEN' THEN 1 ELSE 0 END) AS green_count,
            SUM(CASE WHEN detected_color = 'BLUE' THEN 1 ELSE 0 END) AS blue_count
        FROM pieces
        WHERE shift_id = ?
        GROUP BY hour_window
        ORDER BY hour_window ASC;
        """
        with self.get_connection() as conn:
            rows = conn.execute(query, (shift_id,)).fetchall()
            return [dict(r) for r in rows]

    def get_downtime_summary(self, shift_id: str) -> Dict[str, Any]:
        """Duruş süreleri analizi."""
        query = """
        SELECT 
            COUNT(downtime_id) AS stop_count,
            COALESCE(SUM(duration_seconds), 0) AS total_downtime_sec,
            ROUND(COALESCE(SUM(duration_seconds) / 60.0, 0), 2) AS total_downtime_min
        FROM downtimes
        WHERE shift_id = ?;
        """
        detail_query = """
        SELECT start_time, end_time, duration_seconds, reason
        FROM downtimes
        WHERE shift_id = ?
        ORDER BY start_time ASC;
        """
        with self.get_connection() as conn:
            summary = dict(conn.execute(query, (shift_id,)).fetchone() or {})
            details = [dict(r) for r in conn.execute(detail_query, (shift_id,)).fetchall()]
            summary["details"] = details
            return summary

    def get_confusion_matrix_data(self, shift_id: str) -> List[Dict[str, Any]]:
        """Gerçek ve tespit edilen renklerin çapraz eşleşme verisi."""
        query = """
        SELECT 
            actual_color,
            detected_color,
            COUNT(*) AS count
        FROM pieces
        WHERE shift_id = ? AND actual_color IS NOT NULL
        GROUP BY actual_color, detected_color;
        """
        with self.get_connection() as conn:
            rows = conn.execute(query, (shift_id,)).fetchall()
            return [dict(r) for r in rows]
