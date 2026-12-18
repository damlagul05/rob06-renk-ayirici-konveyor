# ROB-06 Konveyör Renk Ayırıcı - Veri Tabanı Şeması ve Sorgu Tasarımı

Bu doküman, BM 222 Veri Tabanı Yönetim Sistemleri dersi kazanımlarına uygun olarak tasarlanmış SQLite ilişkisel veritabanı şemasını, DDL komutlarını, indeksleme stratejisini ve vardiya raporunu üreten SQL toplulaştırma (aggregation) sorgularını açıklar.

---

## 1. Varlık-İlişki (ER) Modeli ve Tablo Yapısı

Veritabanı ilişkisel mimaride 3NF (Üçüncü Normal Form) seviyesinde tasarlanmıştır:
- `shifts`: Vardiya tanımları, operatör, kullanılan ayırma yöntemi ve aydınlatma koşulu.
- `pieces`: Her bir parça geçişinin detaylı kaydı (sensör ham değerleri, tespit edilen ve gerçek renkler, zamanlama bütçesi değerleri).
- `downtimes`: Vardiya esnasındaki bant duruşları, süreleri ve gerekçeleri.
- `system_logs`: Ağ kesintileri ve sistem ikaz kayıtları.

```
+--------------------------------+          +--------------------------------------+
|             shifts             |          |                pieces                |
+--------------------------------+          +--------------------------------------+
| PK shift_id           TEXT     |<----+    | PK piece_id             INTEGER (AI) |
|    operator_name      TEXT     |     |    | FK shift_id             TEXT         |
|    start_time         DATETIME |     |    |    sequence_no          INTEGER      |
|    end_time           DATETIME |     |    |    detection_timestamp  DATETIME     |
|    target_count       INTEGER  |     +---<|    method               TEXT         |
|    method             TEXT     |     |    |    detected_color       TEXT         |
|    lighting_condition TEXT     |     |    |    actual_color         TEXT         |
|    status             TEXT     |     |    |    target_bin           INTEGER      |
+--------------------------------+     |    |    is_misclassified     BOOLEAN      |
                                       |    |    raw_hsv_h            REAL         |
+--------------------------------+     |    |    raw_hsv_s            REAL         |
|           downtimes            |     |    |    raw_hsv_v            REAL         |
+--------------------------------+     |    |    raw_tcs_r            INTEGER      |
| PK downtime_id        INTEGER  |     |    |    raw_tcs_g            INTEGER      |
| FK shift_id           TEXT     |-----+    |    raw_tcs_b            INTEGER      |
|    start_time         DATETIME |          |    raw_tcs_c            INTEGER      |
|    end_time           DATETIME |          |    calculated_delay_ms  REAL         |
|    duration_seconds   REAL     |          |    actual_delay_ms      REAL         |
|    reason             TEXT     |          |    processing_time_ms   REAL         |
+--------------------------------+          |    sorting_status       TEXT         |
                                            +--------------------------------------+
```

---

## 2. DDL (Data Definition Language) ve İndeksler

```sql
-- 1. Vardiyalar Tablosu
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

-- 2. Parça Olay Kayıtları Tablosu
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

-- 3. Duruş Süreleri Tablosu
CREATE TABLE IF NOT EXISTS downtimes (
    downtime_id INTEGER PRIMARY KEY AUTOINCREMENT,
    shift_id TEXT NOT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME,
    duration_seconds REAL,
    reason TEXT NOT NULL,
    FOREIGN KEY(shift_id) REFERENCES shifts(shift_id) ON DELETE CASCADE
);

-- 4. Sistem Logları
CREATE TABLE IF NOT EXISTS system_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    level TEXT CHECK(level IN ('INFO', 'WARN', 'ERROR')),
    source TEXT NOT NULL,
    message TEXT NOT NULL
);

-- İndeksler (Sorgu Performansı İçin)
CREATE INDEX IF NOT EXISTS idx_pieces_shift_time ON pieces(shift_id, detection_timestamp);
CREATE INDEX IF NOT EXISTS idx_pieces_color ON pieces(detected_color);
CREATE INDEX IF NOT EXISTS idx_pieces_misclassified ON pieces(shift_id, is_misclassified);
CREATE INDEX IF NOT EXISTS idx_downtimes_shift ON downtimes(shift_id);
```

---

## 3. Vardiya Raporu Toplulaştırma Sorguları (Aggregation Queries)

### 3.1. Genel Vardiya Özeti ve Sayım Doğruluğu
```sql
SELECT 
    s.shift_id,
    s.operator_name,
    s.method,
    s.lighting_condition,
    s.start_time,
    s.end_time,
    COUNT(p.piece_id) AS total_processed,
    SUM(CASE WHEN p.sorting_status = 'SORTED' THEN 1 ELSE 0 END) AS successfully_sorted,
    SUM(p.is_misclassified) AS total_misclassified,
    ROUND(100.0 * (COUNT(p.piece_id) - SUM(p.is_misclassified)) / COUNT(p.piece_id), 2) AS accuracy_percentage
FROM shifts s
LEFT JOIN pieces p ON s.shift_id = p.shift_id
WHERE s.shift_id = :shift_id
GROUP BY s.shift_id;
```

### 3.2. Renk Dağılımı ve Kutu Yönlendirme İstatistiği
```sql
SELECT 
    detected_color,
    target_bin,
    COUNT(*) AS piece_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM pieces WHERE shift_id = :shift_id), 2) AS ratio_percentage,
    ROUND(AVG(processing_time_ms), 2) AS avg_processing_ms,
    ROUND(AVG(actual_delay_ms), 2) AS avg_delay_ms
FROM pieces
WHERE shift_id = :shift_id
GROUP BY detected_color, target_bin
ORDER BY target_bin ASC;
```

### 3.3. Saatlik Üretim Hızı (Hourly Production Rate)
```sql
SELECT 
    strftime('%Y-%m-%d %H:00:00', detection_timestamp) AS hour_window,
    COUNT(*) AS pieces_per_hour,
    SUM(CASE WHEN detected_color = 'RED' THEN 1 ELSE 0 END) AS red_count,
    SUM(CASE WHEN detected_color = 'GREEN' THEN 1 ELSE 0 END) AS green_count,
    SUM(CASE WHEN detected_color = 'BLUE' THEN 1 ELSE 0 END) AS blue_count
FROM pieces
WHERE shift_id = :shift_id
GROUP BY hour_window
ORDER BY hour_window ASC;
```

### 3.4. Duruş Süresi ve Net Çalışma Analizi
```sql
SELECT 
    COUNT(downtime_id) AS stop_count,
    COALESCE(SUM(duration_seconds), 0) AS total_downtime_sec,
    ROUND(COALESCE(SUM(duration_seconds) / 60.0, 0), 2) AS total_downtime_min,
    GROUP_CONCAT(reason || ' (' || ROUND(duration_seconds, 1) || 's)', '; ') AS downtime_breakdown
FROM downtimes
WHERE shift_id = :shift_id;
```
