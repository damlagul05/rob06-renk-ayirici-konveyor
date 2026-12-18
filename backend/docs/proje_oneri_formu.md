# KAYSERİ ÜNİVERSİTESİ
## MÜHENDİSLİK VE TASARIM FAKÜLTESİ - BİLGİSAYAR MÜHENDİSLİĞİ BÖLÜMÜ
### ROBOTİK DERSİ (2026-2027 GÜZ YARIYILI) DÖNEM PROJESİ ÖNERİ FORMU

---

### 1. PROJE KİMLİK BİLGİLERİ

| Parametre | Değer |
| :--- | :--- |
| **Proje Kodu** | ROB-06 |
| **Proje Başlığı** | ESP32 ile Renk Ayırıcı Konveyör Bandı ve Vardiya Raporu |
| **Kulvar / Zorluk** | Ders / 2 / 5 |
| **Donanım Seviyesi** | Düşük (Hazır mini konveyör kiti, ESP32, SG90, TCS34725 / USB Kamera) |
| **İlgili Ders Haftaları** | 9. Hafta (Eyleyiciler & PWM), 14. Hafta (Sistem Entegrasyonu & Raporlama) |
| **Proje Ekibi** | 2-3 Kişilik Öğrenci Grubu |

#### Ekip Üyeleri ve Görev Dağılımı
1. **Öğrenci 1 (Gömülü Yazılım ve Donanım Sorumlusu):**
   - ESP32 çevre birimlerinin (I2C, LEDC PWM, GPIO kesmeleri) programlanması.
   - TCS34725 renk algılayıcı ve SG90 servo motor entegrasyonu.
   - Bant motorunun açık çevrim PWM sürülmesi ve IR kesme algılayıcı debouncing (sekme engelleme).
   - ESP32 tarafı MQTT istemcisi ve çevrimdışı 200 öğelik halka bellek (circular buffer) tasarımı.

2. **Öğrenci 2 (Görüntü İşleme ve Görü Servisi Sorumlusu):**
   - Bilgisayar tarafı Python OpenCV tabanlı renk eşikleme ve nesne takip modülünün geliştirilmesi.
   - RGB - HSV renk uzayı dönüşümleri, gürültü filtreleme ve adaptif/sabit eşik tespiti.
   - Kamera yöntemi gecikme (RTT) ölçümü ve test videoları üzerinden sınıflandırma matrislerinin çıkarılması.
   - Aydınlatma varyasyonları altında (normal ışık, loş ışık, parlak/yönlü ışık) dayanıklılık deneylerinin yürütülmesi.

3. **Öğrenci 3 (Veri Tabanı, Ağ ve Raporlama Sorumlusu):**
   - SQLite ilişkisel veritabanı şemasının tasarlanması, indeksleme ve DDL yazımı.
   - Mosquitto MQTT broker kurulumu, QoS 1 mesajlaşma protokolü ve toplayıcı (collector) arka plan servisinin yazılması.
   - Vardiya sonu analitiği (GROUP BY sorguları, saatlik üretim debisi, OEE, duruş analizleri).
   - ReportLab / Matplotlib ile otomatik PDF vardiya raporu üretecinin hazırlanması.

---

### 2. PROBLEM TANIMI VE KAPSAM

#### 2.1 Problem Tanımı
Endüstriyel otomasyon hatlarında parçaların fiziksel veya optik özelliklerine göre sınıflandırılması ve ayrıştırılması kritik bir kalite kontrol adımıdır. Ancak küçük ve orta ölçekli sistemlerde algılayıcı doğruluğu, aydınlatma dalgalanmaları, aktüatör tepki süreleri ve ağ kopuklukları gibi fiziksel faktörler hatalı sayımlara ve yanlış kutulamalara yol açmaktadır. Bu projede, konveyör üzerinde taşınan Kırmızı, Yeşil ve Mavi renkteki parçaların iki farklı yöntemle (TCS34725 optik renk sensörü ve USB Kamera HSV görüntü işleme) tespit edilip bir servo yönlendirici vasıtasıyla ilgili kutulara ayrılması, üretim verilerinin MQTT ile toplanıp ilişkisel veritabanında saklanması ve vardiya sonunda kapsamlı bir PDF kalite-üretim raporuna dönüştürülmesi hedeflenmektedir.

#### 2.2 Kapsam İçi (Yapılacaklar)
- Mini konveyör bandının sabit hızda (açık çevrim PWM) sürülmesi.
- IR kesme sensörüyle parçanın geçiş anının tespiti ve yazılımsal debounce ile çift sayımın engellenmesi.
- Kamera tabanlı HSV eşikleme ve TCS34725 I2C okuma yöntemlerinin paralel incelenmesi; her iki yöntemin en az 150 parça üzerinden karışıklık matrislerinin (confusion matrix) çıkarılması.
- Bant hızı ($v$), algılama-ayırma mesafesi ($d$), servo reaksiyon süresi ($t_{servo}$) ve kamera RTT gecikmesinden oluşan hassas zamanlama bütçesinin formüle edilmesi.
- MQTT protokolü ile QoS 1 seviyesinde güvenilir olay bildirimi ve ESP32 üzerinde bağlantı kopması durumunda 200 olay kapasiteli yerel FIFO kuyruğu.
- SQLite üzerinde normalleştirilmiş olay, vardiya ve duruş tabloları.
- Vardiya sonunda otomatik çalışan, üretim grafikleri içeren profesyonel PDF rapor üretici servis.

#### 2.3 Kapsam Dışı (Yapılmayacaklar)
- Mekanik konveyör imalatı yapılmayacak, hazır mini konveyör kiti kullanılacaktır.
- ESP32 mikrodenetleyicisi üzerinde gömülü görüntü işleme (TinyML/CNN) yapılmayacaktır; kamera görüntüleri yer bilgisayarında işlenecektir.
- Konveyör bandı için PID tabanlı kapalı çevrim hız denetimi zorunlu tutulmamış olup, açık çevrim sabit doluluk oranı kullanılacaktır.
- Karmaşık endüstriyel PLC veya SCADA yazılımları yerine açık kaynaklı hafif mimari (Python, MQTT, SQLite) benimsenecektir.

---

### 3. SİSTEM MİMARİSİ VE ÇALIŞMA PRENSİBİ

Sistem 3 temel katmandan meydana gelir:

```
+---------------------------------------------------------------------------------+
|                                 FİZİKSEL HAT KATMANI                            |
|  [Bant Motoru + Sürücü] ----> [IR Kesme Sensörü] ----> [TCS34725 / USB Kamera]  |
|                                       |                          |              |
|                                       v                          v              |
|                                   [ESP32 MCU] <-----------> [SG90 Servo Dil]    |
+---------------------------------------|-----------------------------------------+
                                        | Wi-Fi / MQTT (QoS 1)
                                        v
+---------------------------------------------------------------------------------+
|                                 YER SERVİSİ KATMANI                             |
|  [Mosquitto MQTT Broker] <---> [Python Collector Service] <---> [Görü Servisi]  |
|                                       |                          (Kamera Modu)  |
|                                       v                                         |
|                             [SQLite 3 Veri Tabanı]                              |
|                         (shifts, pieces, downtimes)                             |
+---------------------------------------|-----------------------------------------+
                                        v
+---------------------------------------------------------------------------------+
|                                RAPORLAMA KATMANI                                |
|        [Report Generator (SQL Toplulaştırma + Matplotlib + ReportLab)]          |
|                                       v                                         |
|                             [Vardiya Raporu (PDF)]                              |
+---------------------------------------------------------------------------------+
```

#### İşlem Akışı:
1. Parça banda bırakılır ve sabit hızda ilerler.
2. IR kesme sensörü parça başlangıcını tespit eder; ESP32'de harici kesme (interrupt) tetiklenir ve `piece_id` atanır.
3. **Yöntem A (TCS34725):** ESP32, I2C üzerinden RGB okuması yapar ve renk kararı verir.
   **Yöntem B (Kamera):** ESP32, MQTT üzerinden yer bilgisayarına tetik gönderir; USB kamera karesi HSV filtresinden geçirilerek renk belirlenir ve MQTT ile ESP32'ye yanıt verilir.
4. Zamanlama Bütçesi Formülü:
   $$t_{tetikleme} = \frac{d}{v} - t_{servo} - t_{kamera\_rtt}$$
   hesaplanan gecikme süresi sonunda SG90 servo motoru 35° açı yaparak parçayı ilgili kutuya iter.
5. İşlem bilgisi MQTT `conveyor/rob06/event/piece_sorted` konusuna QoS 1 ile iletilir. Bağlantı kesilirse ESP32 RAM'indeki dairesel kuyrukta saklanır.
6. Yer servisindeki Toplayıcı, olayları SQLite veritabanına yazar.
7. Vardiya tamamlandığında rapor üreteci tetiklenerek analitik PDF raporunu oluşturur.

---

### 4. KULLANILACAK DONANIM VE YAZILIM LİSTESİ

#### Donanım Bileşenleri:
- 1x Hazır Mini Konveyör Bant Kiti (30-60 cm uzunluk, DC motorlu)
- 1x ESP32 NodeMCU Geliştirme Kartı
- 1x L298N / TB6612FNG Motor Sürücü Modülü
- 1x SG90 / MG90S Mikro Servo Motor ve Yönlendirici Dil Aparatı
- 1x TCS34725 I2C Renk Algılayıcı Modülü (Dahili LED aydınlatmalı)
- 1x USB Kamera (HD 720p / 1080p, sabit odaklı ve sabit pozlamalı)
- 1x IR Sayısal Kesme Sensörü (Debounce filtreli)
- 1x Bağımsız 5V 2A Harici Güç Kaynağı (Ortak toprak hattı mimarisi)

#### Yazılım Bileşenleri:
- **Gömülü:** PlatformIO / Arduino IDE, ESP32 Arduino Core, Wire.h, ESP32Servo / LEDC, PubSubClient.
- **Görüntü İşleme & Yer Servisi:** Python 3.11+, OpenCV (cv2), NumPy.
- **Haberleşme & Mesajlaşma:** Eclipse Mosquitto MQTT Broker, `paho-mqtt` kütüphanesi (QoS 1).
- **Veri Tabanı:** SQLite 3 (İlişkisel şema, B-Tree indeksler).
- **Raporlama & Görselleştirme:** ReportLab, Matplotlib.
- **Birim ve Entegrasyon Testleri:** pytest.

---

### 5. DÖNEM İÇİ ÇALIŞMA PLANI (YOL HARİTASI)

| Hafta | Planlanan Çalışma | Çıktı / Milestonelar |
| :---: | :--- | :--- |
| **1 - 3** | **Donanımsız Hazırlık Katmanı:** Renk sınıflandırma algoritmasının test videoları/görselleri üzerinde HSV eşiklerinin tespiti, SQLite şeması ve DDL'nin oluşturulması, MQTT konu şemasının yazılması, test simülatörünün ve PDF rapor şablonunun oluşturulması. | Proje Öneri Formu, çalışan HSV sınıflandırıcı prototipi, DB şeması |
| **4** | **Gömülü Birim Kurulumu:** Donanım temini sonrası ESP32 seri iletişim, servo PWM kontrolü ve TCS34725 I2C haberleşme testleri. Harici 5V güç dağıtımı. | ESP32 çevre birim sürücüleri |
| **5 - 6** | **Zamanlama Bütçesi ve Kalibrasyon:** Bant hızı ($v$), mesafe ($d$) ve servo gecikmesi ($t_{servo}$) ölçümleri. Tetikleme gecikme fonksiyonunun donanımda doğrulanması. | Doğrulanmış zamanlama bütçesi tablosu |
| **7 - 9** | **TCS34725 ile Uçtan Uca Ayırma:** TCS34725 ile 150 parça testi, eşik dağılımlarının çıkarılması, ilk karışıklık matrisi. | **Ara Demo Sunumu ve Ön Rapor** |
| **10 - 12** | **Kamera Yöntemi ve Ağ Dayanıklılığı:** USB kamera ve MQTT çift yönlü entegrasyonu, RTT gecikme ölçümü, 30 sn MQTT kesinti testi ve offline kuyruk doğrulaması. | Karşılaştırmalı matrisler, offline kuyruk testi |
| **13 - 14** | **Vardiya Koşusu, PDF Raporu ve Final:** 200 parçalık kesintisiz vardiya testi, nihai PDF vardiya raporu, 3 dakikalık video kaydı ve final proje raporu. | **Final Teslimi ve Proje Savunması** |

---

### 6. BAŞARI ÖLÇÜTLERİ VE RİSK YÖNETİMİ

#### Başarı Kriterleri:
- [x] 200 parçalık vardiyada en az %95 doğru ayırma başarımı.
- [x] Hem TCS34725 hem Kamera için en az 150 parça üzerinden çıkarılmış Karışıklık Matrisleri.
- [x] Zamanlama bütçesi optimal gecikme sapmasının 50 ms altında kalması.
- [x] Parça sayımında hata payının %1'i (200 parçada maksimum 2 parça) geçmemesi.
- [x] 30 saniyelik ağ kesintisinde sıfır veri kaybı (ESP32 yerel bellek tamponu).
- [x] Tamamen SQL GROUP BY sorgularına dayalı otomatik PDF vardiya raporu.

#### Risk Analizi ve Alınan Önlemler:
1. **Servo Ani Akım Çekişi (Brownout / Reset Riski):** SG90 kalkışta 500mA çektiğinden ESP32 5V pininden beslenmeyecek, harici regüle 5V besleme kullanılacak ve GND hatları birleştirilecektir.
2. **Kamera Otomatik Pozlama ve Beyaz Dengesi Kayması:** Ortam ışığı değişiminde eşiklerin bozulmaması için kameranın Otomatik Beyaz Dengesi (AWB) ve Otomatik Pozlaması (Exposure) yazılımsal olarak kapatılıp sabitlenecektir.
3. **Sensör Çift Tetiklemesi (Debounce Sorunu):** IR kesme sensörünün kenar titreşimleri için bant hızına bağlı olarak 250 ms'lik yazılımsal ölü zaman (dead-time) filtresi uygulanacaktır.
