# ROB-06: ESP32 ile Renk Ayırıcı Konveyör Bandı ve Vardiya Raporu

**Kayseri Üniversitesi · Mühendislik ve Tasarım Fakültesi · Bilgisayar Mühendisliği Bölümü**  
**Ders:** Robotik Dersi Dönem Projesi (2026–2027 Güz Yarıyılı)  
**Danışman:** Dr. Öğr. Üyesi Melih ERŞEN  
**Proje Ekibi:**
- **Damla GÜL** *(Proje Yürütücüsü / Grup Sorumlusu)*
- **Ayşe Naz KÖKER** *(Araştırmacı)*

---

## Proje Özeti
Bu proje, konveyör bandı üzerinde taşınan kırmızı, yeşil ve mavi parçaların **TCS34725 I2C renk algılayıcı** ve **USB kamera tabanlı HSV görüntü işleme** yöntemleriyle sınıflandırılarak **SG90 servo yönlendirici** ile ilgili kutulara ayrılmasını, olayların **MQTT (QoS 1)** üzerinden **SQLite** veri tabanına ve **Flutter** mobil vardiya takip uygulamasına aktarılmasını, vardiya sonunda ise grafikli **PDF vardiya raporu** üretilmesini kapsamaktadır.

## Depo Yapısı
- `backend/`: Python tabanlı HSV renk sınıflandırıcı, zamanlama bütçesi hesaplayıcı, 150 parçalık karışıklık matrisi değerlendirici, 200 öğelik çevrimdışı kuyruk simülatörü, SQLite toplayıcı servisi, ReportLab PDF vardiya raporu üreticisi ve `pytest` birim testleri.
- `mobile_app/`: ESP32 ve broker ile MQTT üzerinden haberleşerek canlı renk sayacı, saatlik üretim debisi, duruş süresi ve hat kontrolü sunan Flutter mobil vardiya uygulaması (`rob06_vardiya_app`).
- `mqtt_broker/`: Yerel ağda çalışan Python/amqtt tabanlı Mosquitto/MQTT broker başlatma betikleri.
- `poster/`: A3 dikey baskıya hazır poster (`ROB06_RenkAyirici_Poster.pdf`) ve düzenlenebilir PowerPoint kaynağı (`ROB06_RenkAyirici_Poster.pptx`).

## Hızlı Çalıştırma
### 1. Backend Testleri ve Vardiya Raporu Hattı
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH="."
pytest tests/ -v
python run_offline_pipeline.py
```

### 2. Yerel MQTT Broker
```powershell
python mqtt_broker/start_mqtt_broker.py
```

### 3. Flutter Mobil Vardiya Uygulaması
```powershell
cd mobile_app
flutter pub get
flutter test
flutter run
```
