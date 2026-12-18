import 'dart:async';
import 'package:flutter/material.dart';
import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_server_client.dart';

import 'shift_state.dart';

void main() {
  runApp(const Rob06ShiftApp());
}

class Rob06ShiftApp extends StatelessWidget {
  final bool autoConnect;
  const Rob06ShiftApp({super.key, this.autoConnect = true});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ROB-06 Vardiya Raporu',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorSchemeSeed: Colors.indigo,
        brightness: Brightness.light,
      ),
      home: ShiftDashboardPage(autoConnect: autoConnect),
    );
  }
}

class ShiftDashboardPage extends StatefulWidget {
  final bool autoConnect;
  const ShiftDashboardPage({super.key, this.autoConnect = true});

  @override
  State<ShiftDashboardPage> createState() => _ShiftDashboardPageState();
}

class _ShiftDashboardPageState extends State<ShiftDashboardPage> {
  final TextEditingController _brokerController = TextEditingController(
    text: 'broker.hivemq.com',
  );
  final ShiftState _shiftState = ShiftState();

  MqttServerClient? _client;
  StreamSubscription<List<MqttReceivedMessage<MqttMessage?>>>? _updatesSub;
  Timer? _clockTimer;

  bool _isConnected = false;
  bool _isConnecting = false;
  String _connectionStatus = 'Bağlı değil';

  @override
  void initState() {
    super.initState();
    _shiftState.addListener(_onStateChanged);
    _clockTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() {});
    });
    if (widget.autoConnect) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _connectMqtt());
    }
  }

  void _onStateChanged() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _clockTimer?.cancel();
    _updatesSub?.cancel();
    _client?.disconnect();
    _shiftState.removeListener(_onStateChanged);
    _shiftState.dispose();
    _brokerController.dispose();
    super.dispose();
  }

  Future<void> _connectMqtt() async {
    final brokerIp = _brokerController.text.trim();
    if (brokerIp.isEmpty) return;

    setState(() {
      _isConnecting = true;
      _connectionStatus = 'Bağlanıyor...';
    });

    await _updatesSub?.cancel();
    _client?.disconnect();

    final clientId =
        'rob06_mobile_${DateTime.now().millisecondsSinceEpoch % 100000}';
    final client = MqttServerClient(brokerIp, clientId)
      ..port = 1883
      ..keepAlivePeriod = 20
      ..autoReconnect = true
      ..setProtocolV311();
    client.logging(on: false);

    client.onConnected = () {
      if (!mounted) return;
      setState(() {
        _isConnected = true;
        _isConnecting = false;
        _connectionStatus = 'Bağlı ($brokerIp)';
      });
    };

    client.onDisconnected = () {
      if (!mounted) return;
      setState(() {
        _isConnected = false;
        _isConnecting = false;
        _connectionStatus = 'Bağlantı kesildi';
      });
    };

    client.connectionMessage = MqttConnectMessage()
        .withClientIdentifier(clientId)
        .startClean()
        .withWillQos(MqttQos.atLeastOnce);

    try {
      await client.connect();
    } catch (_) {
      client.disconnect();
      if (!mounted) return;
      setState(() {
        _isConnected = false;
        _isConnecting = false;
        _connectionStatus = 'Bağlantı hatası (IP / Mosquitto kontrol edin)';
      });
      return;
    }

    if (client.connectionStatus?.state != MqttConnectionState.connected) {
      client.disconnect();
      if (!mounted) return;
      setState(() {
        _isConnected = false;
        _isConnecting = false;
        _connectionStatus = 'Broker bağlantıyı reddetti';
      });
      return;
    }

    _client = client;
    client.subscribe('rob06_damla/events', MqttQos.atLeastOnce);
    client.subscribe('rob06_damla/status', MqttQos.atLeastOnce);

    _updatesSub = client.updates?.listen((messages) {
      for (final msg in messages) {
        final pubMsg = msg.payload as MqttPublishMessage;
        final payloadStr = MqttPublishPayload.bytesToStringAsString(
          pubMsg.payload.message,
        );
        _shiftState.handleMqttMessage(msg.topic, payloadStr);
      }
    });
  }

  void _disconnectMqtt() {
    _updatesSub?.cancel();
    _client?.disconnect();
    setState(() {
      _isConnected = false;
      _connectionStatus = 'Bağlı değil';
    });
  }

  void _sendCommand(String cmd) {
    if (!_isConnected || _client == null) return;
    final builder = MqttClientPayloadBuilder();
    builder.addString(cmd);
    _client!.publishMessage(
      'rob06_damla/cmd',
      MqttQos.atLeastOnce,
      builder.payload!,
    );
  }

  Color _colorForLabel(String label) {
    switch (label) {
      case 'RED':
        return Colors.red.shade600;
      case 'GREEN':
        return Colors.green.shade600;
      case 'BLUE':
        return Colors.blue.shade600;
      default:
        return Colors.grey.shade600;
    }
  }

  String _trLabel(String label) {
    switch (label) {
      case 'RED':
        return 'KIRMIZI';
      case 'GREEN':
        return 'YEŞİL';
      case 'BLUE':
        return 'MAVİ';
      default:
        return 'BİLİNMEYEN';
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('ROB-06 Vardiya Raporu'),
        actions: [
          IconButton(
            tooltip: 'Vardiyayı Sıfırla',
            onPressed: _shiftState.resetShift,
            icon: const Icon(Icons.restart_alt),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(14),
        children: [
          _buildConnectionCard(),
          const SizedBox(height: 12),
          _buildLastObjectCard(),
          const SizedBox(height: 12),
          GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 10,
            crossAxisSpacing: 10,
            childAspectRatio: 1.55,
            children: [
              _buildColorCounterCard(
                'Kırmızı',
                _shiftState.redCount,
                Colors.red.shade600,
              ),
              _buildColorCounterCard(
                'Yeşil',
                _shiftState.greenCount,
                Colors.green.shade600,
              ),
              _buildColorCounterCard(
                'Mavi',
                _shiftState.blueCount,
                Colors.blue.shade600,
              ),
              _buildColorCounterCard(
                'Karışan / Bilinmeyen',
                _shiftState.unknownCount,
                Colors.grey.shade700,
              ),
            ],
          ),
          const SizedBox(height: 12),
          _buildShiftSummaryCard(),
          const SizedBox(height: 12),
          _buildControlCard(),
          const SizedBox(height: 12),
          _buildRecentEventsCard(),
        ],
      ),
    );
  }

  Widget _buildConnectionCard() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.circle,
                  size: 12,
                  color: _isConnected ? Colors.green : Colors.red,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'MQTT Durumu: $_connectionStatus',
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _brokerController,
                    enabled: !_isConnected && !_isConnecting,
                    decoration: const InputDecoration(
                      labelText: 'MQTT Sunucusu (Broker)',
                      hintText: 'broker.hivemq.com',
                      isDense: true,
                      border: OutlineInputBorder(),
                    ),
                    keyboardType: TextInputType.url,
                  ),
                ),
                const SizedBox(width: 10),
                FilledButton(
                  onPressed: _isConnecting
                      ? null
                      : (_isConnected ? _disconnectMqtt : _connectMqtt),
                  child: Text(_isConnected ? 'Kes' : 'Bağlan'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildLastObjectCard() {
    final evt = _shiftState.lastEvent;
    final color = evt == null ? Colors.indigo : _colorForLabel(evt.color);

    return AnimatedContainer(
      duration: const Duration(milliseconds: 250),
      decoration: BoxDecoration(
        color: color.withAlpha(28),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: color, width: 2),
      ),
      padding: const EdgeInsets.all(14),
      child: Row(
        children: [
          CircleAvatar(
            radius: 28,
            backgroundColor: color,
            child: Icon(
              evt == null ? Icons.sensors : Icons.inventory_2,
              color: Colors.white,
              size: 28,
            ),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: evt == null
                ? const Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Son Geçen Nesne',
                        style: TextStyle(fontWeight: FontWeight.bold),
                      ),
                      SizedBox(height: 4),
                      Text('Banttan parça geçmesi bekleniyor...'),
                    ],
                  )
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Son Parça #${evt.seqId}: ${_trLabel(evt.color)}',
                        style: TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                          color: color,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Kutu: ${evt.box}  |  Mod: ${evt.mode}  |  Gecikme: ${evt.delayMs} ms',
                        style: const TextStyle(fontSize: 13),
                      ),
                      Text(
                        'RGBC: (${evt.r}, ${evt.g}, ${evt.b}, ${evt.c})',
                        style: TextStyle(
                          fontSize: 12,
                          color: Colors.grey.shade700,
                        ),
                      ),
                    ],
                  ),
          ),
        ],
      ),
    );
  }

  Widget _buildColorCounterCard(String title, int count, Color color) {
    final total = _shiftState.totalCount;
    final pct = total > 0 ? ((count / total) * 100).toStringAsFixed(1) : '0.0';

    return Card(
      elevation: 1,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: color.withAlpha(110), width: 1.5),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Row(
              children: [
                Container(
                  width: 12,
                  height: 12,
                  decoration: BoxDecoration(
                    color: color,
                    shape: BoxShape.circle,
                  ),
                ),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    title,
                    style: const TextStyle(
                      fontWeight: FontWeight.w600,
                      fontSize: 13,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ],
            ),
            Row(
              crossAxisAlignment: CrossAxisAlignment.baseline,
              textBaseline: TextBaseline.alphabetic,
              children: [
                Text(
                  '$count',
                  style: TextStyle(
                    fontSize: 30,
                    fontWeight: FontWeight.bold,
                    color: color,
                  ),
                ),
                const Spacer(),
                Text(
                  '%$pct',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    color: Colors.grey.shade700,
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildShiftSummaryCard() {
    final total = _shiftState.totalCount;
    final rate = _shiftState.hourlyRate().toStringAsFixed(0);
    final downtime = _shiftState.currentDowntimeSec();
    final success = _shiftState.successRate.toStringAsFixed(1);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Vardiya Özeti',
              style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 10),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                _metricItem('Toplam Üretim', '$total parça'),
                _metricItem('Saatlik Hız', '$rate /saat'),
                _metricItem('Duruş Süresi', '$downtime sn'),
                _metricItem('Tanıma', '%$success'),
              ],
            ),
            const SizedBox(height: 12),
            if (total > 0)
              ClipRRect(
                borderRadius: BorderRadius.circular(6),
                child: SizedBox(
                  height: 12,
                  child: Row(
                    children: [
                      if (_shiftState.redCount > 0)
                        Expanded(
                          flex: _shiftState.redCount,
                          child: Container(color: Colors.red.shade600),
                        ),
                      if (_shiftState.greenCount > 0)
                        Expanded(
                          flex: _shiftState.greenCount,
                          child: Container(color: Colors.green.shade600),
                        ),
                      if (_shiftState.blueCount > 0)
                        Expanded(
                          flex: _shiftState.blueCount,
                          child: Container(color: Colors.blue.shade600),
                        ),
                      if (_shiftState.unknownCount > 0)
                        Expanded(
                          flex: _shiftState.unknownCount,
                          child: Container(color: Colors.grey.shade500),
                        ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _metricItem(String label, String value) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
        ),
        const SizedBox(height: 2),
        Text(
          value,
          style: const TextStyle(fontSize: 14, fontWeight: FontWeight.bold),
        ),
      ],
    );
  }

  Widget _buildControlCard() {
    final running = _shiftState.beltRunning;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Text(
                  'Hat Kontrolü',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                const Spacer(),
                Chip(
                  label: Text(running ? 'BANT ÇALIŞIYOR' : 'BANT DURDU'),
                  backgroundColor: running
                      ? Colors.green.withAlpha(35)
                      : Colors.orange.withAlpha(35),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                FilledButton.icon(
                  onPressed:
                      _isConnected ? () => _sendCommand('BELT_START') : null,
                  icon: const Icon(Icons.play_arrow),
                  label: const Text('Bandı Başlat'),
                ),
                OutlinedButton.icon(
                  onPressed:
                      _isConnected ? () => _sendCommand('BELT_STOP') : null,
                  icon: const Icon(Icons.stop),
                  label: const Text('Durdur'),
                ),
                OutlinedButton(
                  onPressed:
                      _isConnected ? () => _sendCommand('MODE_TCS') : null,
                  child: const Text('TCS34725 Modu'),
                ),
                OutlinedButton(
                  onPressed:
                      _isConnected ? () => _sendCommand('MODE_TCS_ONLY') : null,
                  child: const Text('Sadece 34725 Test'),
                ),
                OutlinedButton(
                  onPressed:
                      _isConnected ? () => _sendCommand('MODE_CAM') : null,
                  child: const Text('Kamera Modu'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildRecentEventsCard() {
    final events = _shiftState.recentEvents;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Son Geçen Parçalar',
              style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 8),
            if (events.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 12),
                child: Text('Henüz kayıtlı parça yok.'),
              )
            else
              ...events.take(15).map((e) {
                final c = _colorForLabel(e.color);
                final timeStr =
                    '${e.receivedAt.hour.toString().padLeft(2, '0')}:'
                    '${e.receivedAt.minute.toString().padLeft(2, '0')}:'
                    '${e.receivedAt.second.toString().padLeft(2, '0')}';
                return ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: CircleAvatar(
                    radius: 14,
                    backgroundColor: c,
                    child: Text(
                      '${e.box}',
                      style: const TextStyle(color: Colors.white, fontSize: 12),
                    ),
                  ),
                  title: Text('#${e.seqId} - ${_trLabel(e.color)} (${e.mode})'),
                  subtitle: Text('RGB: ${e.r}, ${e.g}, ${e.b}'),
                  trailing: Text(
                    timeStr,
                    style: TextStyle(color: Colors.grey.shade600),
                  ),
                );
              }),
          ],
        ),
      ),
    );
  }
}
