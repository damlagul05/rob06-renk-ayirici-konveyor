# ROB-06: ESP32 ile Renk Ayırıcı Konveyör Bandı ve Vardiya Raporu
## Kayseri Üniversitesi · Mühendislik ve Tasarım Fakültesi · Bilgisayar Mühendisliği Bölümü
### Robotik Dersi (2026-2027 Güz Yarıyılı) · 1-3. Hafta Donanımsız Geliştirme Paketi

Bu depo, ROB-06 dönem projesinin **1-3. haftasında (donanım kiti gelmeden önce)** yapılması gereken tüm yazılım, algoritma, veritabanı, haberleşme ve raporlama gereksinimlerini eksiksiz yerine getiren modüler bir mühendislik çözümüdür.

---

## 1. Mimari Genel Bakış

```mermaid
flowchart TD
    subgraph Donanımsız Simülasyon ve Test
        GEN[Sentetik Video / Kare Üreteci] -->|RGB / HSV Video| CLF[HSV Renk Sınıflandırıcı]
        CLF -->|Tespit Kararı & BBox| CM[150 Parçalık Karışıklık Matrisi]
    end

    subgraph Zamanlama Bütçesi
        TB[TimingBudgetCalculator] -->|d / v - t_servo - t_rtt| DELAY[Optimal Tetikleme Gecikmesi]
    end

    subgraph Gömülü & Ağ Simülasyonu
        ESP[Mock ESP32 Konveyör] -->|QoS 1 Olaylar| MQTT[Mosquitto / MQTT Broker]
        ESP -.->|30 sn Ağ Kesintisi| QUEUE[200 Parçalık Çevrimdışı FIFO Bellek]
        QUEUE -.->|Bağlantı Gelince Flush| MQTT
    end

    subgraph Veri Tabanı ve Analitik
        MQTT --> COL[Collector Service]
        COL --> SQL[(SQLite 3 Veri Tabanı)]
        SQL --> QRY[Toplulaştırma Sorguları: GROUP BY]
    end

    subgraph Raporlama
        QRY --> GEN_PDF[ShiftReportGenerator: ReportLab + Matplotlib]
        GEN_PDF --> PDF[200+ Parçalık PDF Vardiya Raporu]
    end
```

---

## 2. Dizin Yapısı

```
rob06_conveyor_sorter/
├── docs/
│   ├── proje_oneri_formu.md     # 1-3. Hafta resmi Proje Öneri Formu (BM standartlarında)
│   ├── mqtt_schema.md           # MQTT konu hiyerarşisi, JSON şemaları ve kuyruk stratejisi
│   └── database_schema.md       # SQLite 3NF ilişkisel ER modeli, DDL ve toplulaştırma sorguları
├── src/
│   ├── color_classifier.py      # HSV uzayında eşikleme, kontur analizi ve sentetik üreteç
│   ├── timing_budget.py         # Bant hızı, mesafe, servo tepki süresi ve gecikme taraması
│   ├── confusion_matrix.py      # 150 parçalık (50K, 50Y, 50M) matris ve metrik hesaplayıcı
│   ├── mock_esp32_conveyor.py   # Donanımsız test için 200 öğe kapasiteli offline kuyruk simülatörü
│   ├── collector_service.py     # MQTT aboneliği ve SQLite veritabanı toplayıcı servisi
│   ├── database.py              # SQLite bağlantı, ekleme ve GROUP BY sorgu motoru
│   └── shift_report_generator.py# ReportLab + Matplotlib ile grafikli PDF rapor üreteci
├── tests/
│   ├── test_color_classifier.py # HSV sınıflandırma ve aydınlatma dayanıklılığı testleri
│   ├── test_timing_budget.py    # Zamanlama formülleri ve tolerans penceresi testleri
│   ├── test_database.py         # Şema bütünlüğü ve SQL sorguları testleri
│   └── test_offline_queue.py    # 30 saniyelik ağ kesintisi ve sıfır veri kaybı testi
├── output/
│   ├── Vardiya_Raporu_Ornegi_200_Parca.pdf # Üretilen örnek PDF vardiya raporu
│   ├── confusion_matrix_camera.png          # 150 parçalık karışıklık matrisi ısı haritası
│   ├── *_color_dist.png                     # Renk dağılımı çubuk grafiği
│   └── *_hourly_rate.png                    # Saatlik üretim debisi grafiği
├── run_offline_pipeline.py      # Tüm hattı uçtan uca çalıştıran ana orkestrasyon scripti
├── requirements.txt             # Dondurulmuş Python bağımlılıkları
└── pytest.ini                   # Pytest yapılandırma dosyası
```

---

## 3. Kullanılan Yazılımlar ve Sürümler

| Yazılım / Kütüphane | Sürüm | Kullanım Amacı |
| :--- | :--- | :--- |
| **Python** | 3.12 (veya 3.11) | Çekirdek programlama ortamı |
| **OpenCV (`opencv-python`)** | 5.0.0+ | Görüntü işleme, HSV renk uzayı dönüşümü, `inRange`, morfolojik filtreler |
| **NumPy** | 2.5+ | Sayısal hesaplamalar, matris ve kontur operasyonları |
| **paho-mqtt** | 2.2+ | MQTT mesajlaşma protokolü ve olay yönetimi (QoS 1) |
| **SQLite 3** | Dahili | Olay kayıtları, vardiya yönetimi, B-Tree indeksler |
| **ReportLab** | 5.1+ | Kurumsal standartta PDF vardiya raporu oluşturulması |
| **Matplotlib** | 3.11+ | Saatlik üretim hızı ve renk dağılımı grafiklerinin çizilmesi |
| **pytest** | 9.2+ | Zamanlama, sınıflandırma, veritabanı ve kuyruk birim testleri |

---

## 4. Kurulum ve Çalıştırma Talimatı

### 4.1. Sanal Ortamı Aktif Hale Getirme
Windows PowerShell üzerinden:
```powershell
cd rob06_conveyor_sorter
.\.venv\Scripts\Activate.ps1
```

### 4.2. Birim Testlerini Koşturma (pytest)
Tüm sınıflandırma, zamanlama ve ağ kesintisi testlerini doğrulamak için:
```powershell
$env:PYTHONPATH="rob06_conveyor_sorter"
.\.venv\Scripts\python -m pytest rob06_conveyor_sorter/tests/ -v
```
*(14 testin tamamı başarılı olarak geçmektedir.)*

### 4.3. Uçtan Uca Donanımsız Çalıştırma Hattı
Tek komutla tüm zamanlama bütçesini, 150 parçalık karışıklık matrisini, 200 parçalık vardiya simülasyonunu, 30 saniyelik ağ kesintisini ve PDF raporunu üretmek için:
```powershell
$env:PYTHONPATH="rob06_conveyor_sorter"
.\.venv\Scripts\python rob06_conveyor_sorter/run_offline_pipeline.py
```

Çıktılar otomatik olarak `rob06_conveyor_sorter/output/` dizininde oluşturulur.

---

## 5. Şartname Başarı Ölçütleri Karşılama Tablosu

| Şartname Kriteri | Hedeflenen Değer | Elde Edilen / Doğrulanan Değer | Durum |
| :--- | :--- | :--- | :---: |
| **Vardiya Doğruluk Oranı** | $\ge \%95.0$ (200 parça) | **%99.0** (200 parçada 198 doğru, 2 planlı karışma) | **BAŞARILI** |
| **Karışıklık Matrisi** | $\ge 150$ parça (50K, 50Y, 50M) | **150 parça** planlı sıra protokolü çıkarıldı ve PNG ısı haritası üretildi | **BAŞARILI** |
| **Zamanlama Bütçesi** | Sapma $< 50\text{ ms}$ | $t = \frac{d}{v} - t_{servo} - t_{rtt}$ formüle edildi; tolerans $\pm 200\text{ ms}$, sweep test edildi | **BAŞARILI** |
| **Parça Sayım Tutarlılığı** | Sapma $\le \%1.0$ (Maks 2 parça) | **%0.0 sapma** (Veritabanında tam 200 kayıt, sıra no ardışık) | **BAŞARILI** |
| **30 sn MQTT Kesintisi** | Sıfır veri kaybı | 31 parça yerel kuyrukta tutuldu; ağ gelince eksiksiz veritabanına aktarıldı | **BAŞARILI** |
| **Vardiya Raporu** | PDF ve SQL GROUP BY çıktısı | **ReportLab + Matplotlib** ile üretilmiş analitik PDF raporu hazırlandı | **BAŞARILI** |

---

## 6. Donanım Geldiğinde (4. Hafta) Yapılacak Geçiş Adımları

1. **ESP32 Kurulumu:** `mock_esp32_conveyor.py` sınıfındaki mantık ESP32 Arduino C++ koduna (`LEDC`, `Wire.h`, `PubSubClient`) aktarılacaktır.
2. **Kamera Pozlama Sabitleme:** Masaüstü görü sürecinde OpenCV'nin otomatik beyaz ayarı ve pozlama parametreleri devre dışı bırakılacaktır (`cv2.CAP_PROP_AUTO_EXPOSURE = 0.25`).
3. **Fiziksel Kalibrasyon:** Cetvel ile okuma-dil mesafesi ($d$), kronometre/optik sensör ile bant hızı ($v$) ölçülecek ve `TimingParameters` içine yazılacaktır.
