# ROB-06 Konveyör Renk Ayırıcı - MQTT Konu ve Mesaj Şeması

Bu doküman, ESP32 mikrodenetleyicisi ile Yer Bilgisayarı (Collector Service & Vision Service) arasındaki MQTT haberleşme standardını, konu (topic) hiyerarşisini, QoS seviyelerini ve bağlantı kesintisi yönetimini tanımlar.

---

## 1. Genel Kurallar ve Parametreler

- **Broker:** Mosquitto (Yer Bilgisayarında `localhost:1883` veya yerel ağ IP'si)
- **Protokol:** MQTT v3.1.1 / v5.0
- **Veri Formatı:** JSON (UTF-8)
- **QoS Politikası:**
  - Parça sayımını ve veritabanı tutarlılığını etkileyen olaylar için **QoS 1 (At least once)** zorunludur.
  - Periyodik durum/kalp atışı (heartbeat) için **QoS 0** yeterlidir.
- **Kök Konu Dizini:** `conveyor/rob06/`

---

## 2. Konu Hiyerarşisi

```
conveyor/rob06/
├── telemetry/
│   └── heartbeat             [ESP32 -> Broker, QoS 0]
├── trigger/
│   └── beam_break            [ESP32 -> Broker, QoS 1] (Kamera modu için)
├── color/
│   └── decision              [Görü Servisi -> ESP32, QoS 1] (Kamera modu kararı)
├── servo/
│   └── action                [ESP32 -> Broker, QoS 1] (Fiziksel dil hareketi)
├── event/
│   └── piece_sorted          [ESP32 -> Broker, QoS 1] (Tamamlanan ayırma kaydı)
└── system/
    └── downtime              [ESP32/Yer -> Broker, QoS 1] (Hat duruş ve kalkışları)
```

---

## 3. Konular ve Mesaj Yükü (Payload) Detayları

### 3.1. `conveyor/rob06/telemetry/heartbeat`
ESP32'nin hatta canlı olduğunu, bant durumunu ve sensör sağlığını periyodik (ör. her 5 saniyede bir) bildirdiği telemetri kanalıdır.

- **Yön:** ESP32 -> Yer Servisi
- **QoS:** 0
- **Örnek Payload:**
```json
{
  "device_id": "esp32_sorter_01",
  "uptime_ms": 1425000,
  "belt_running": true,
  "belt_pwm_duty": 180,
  "wifi_rssi": -58,
  "free_heap_bytes": 194560,
  "pending_queue_size": 0,
  "timestamp": 1730811600.123
}
```

---

### 3.2. `conveyor/rob06/trigger/beam_break`
IR kesme sensörü bandın giriş noktasında bir parçanın ön ucunu saptadığında üretilir. Kamera tabanlı modda yer bilgisayarına anlık kare yakalama tetiği sağlar.

- **Yön:** ESP32 -> Yer Servisi
- **QoS:** 1
- **Örnek Payload:**
```json
{
  "sequence_no": 104,
  "sensor_id": "ir_entry_beam",
  "detection_time_ms": 1425120,
  "debounce_cleared": true,
  "timestamp": 1730811605.450
}
```

---

### 3.3. `conveyor/rob06/color/decision`
Kamera tabanlı görüntü işleme servisi, yakalanan video karesinde HSV eşiklemesi yaparak parçanın rengini ve yönlendirileceği kutuyu belirledikten sonra ESP32'ye geri yanıt döner.

- **Yön:** Yer Görü Servisi -> ESP32
- **QoS:** 1
- **Örnek Payload:**
```json
{
  "sequence_no": 104,
  "detected_color": "RED",
  "target_bin": 1,
  "confidence": 0.98,
  "hsv_mean": [176.4, 210.2, 195.8],
  "processing_duration_ms": 42.5,
  "timestamp": 1730811605.510
}
```

---

### 3.4. `conveyor/rob06/event/piece_sorted`
Parça renk algılama noktasından geçip hesaplanan gecikme süresi sonunda servo dil tarafından başarıyla yönlendirildiğinde yayınlanır. Veritabanındaki `pieces` tablosuna yazılacak nihai kayıttır.

- **Yön:** ESP32 -> Yer Servisi (Collector Service)
- **QoS:** 1
- **Örnek Payload:**
```json
{
  "shift_id": "SHIFT_20261105_01",
  "sequence_no": 104,
  "method": "CAMERA",
  "detected_color": "RED",
  "target_bin": 1,
  "color_raw": {
    "hsv": [176.4, 210.2, 195.8],
    "rgb_tcs": null
  },
  "delay_calculated_ms": 680,
  "actual_delay_ms": 682,
  "servo_angle_deg": 35,
  "status": "SORTED_SUCCESS",
  "timestamp": 1730811606.132
}
```

---

### 3.5. `conveyor/rob06/system/downtime`
Bant durduğunda (motor durduruldu, arıza oluştu, buton basıldı veya bakım modu) üretilen durum mesajıdır.

- **Yön:** ESP32 / Operatör Paneli -> Broker
- **QoS:** 1
- **Örnek Payload:**
```json
{
  "shift_id": "SHIFT_20261105_01",
  "event_type": "STOP",
  "reason": "OPERATOR_PAUSE",
  "timestamp": 1730812000.000
}
```

---

## 4. Bağlantı Kesintisi ve Yerel Kuyruk (Offline Queue) Mekanizması

Proje kabul kriteri:
> *"MQTT bağlantısı 30 saniye kesildiğinde hiçbir olay kaybolmaz; kesinti sonrası kuyruk boşalır ve veri tabanındaki sayım tutar."*

### 4.1. ESP32 Bellek Stratejisi
1. **Dairesel Halka Bellek (Circular Buffer / FIFO Queue):**
   - ESP32 RAM'inde 200 adet `piece_event_t` yapısı tahsis edilir.
   - Her parça olayı öncelikle bu kuyruğa eklenir.
2. **Kopma Anı Davranışı:**
   - Wi-Fi veya MQTT bağlantısı koptuğunda (`mqttClient.connected() == false`), konveyör parça ayırma işlemine devam eder.
   - Ayıklanan parçaların olayları kuyrukta birikmeye başlar.
   - 30 saniyelik bir kesintide bant hızına bağlı olarak ortalama 10-25 parça birikir (200 kapasite fazlasıyla yeterlidir).
3. **Bağlantı Geri Geldiğinde (Reconnection & Flush):**
   - ESP32 broker'a yeniden bağlandığı anda kuyruktaki en eski olaydan başlayarak sırayla (`sequence_no` artan sırada) olayları MQTT üzerinden QoS 1 ile yayınlar ve kuyruktan çıkarır.
   - Yer servisi (`CollectorService`) gelen `sequence_no` değerlerini kontrol ederek mükerrer kayıtları engeller (idempotency).
