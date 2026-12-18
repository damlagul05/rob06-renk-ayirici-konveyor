import 'dart:convert';
import 'package:flutter/foundation.dart';

/// ESP32'den MQTT üzerinden gelen tek bir parça ayırma olayı.
class PartEvent {
  final int seqId;
  final String color;
  final String mode;
  final int box;
  final int r;
  final int g;
  final int b;
  final int c;
  final int delayMs;
  final DateTime receivedAt;

  const PartEvent({
    required this.seqId,
    required this.color,
    required this.mode,
    required this.box,
    required this.r,
    required this.g,
    required this.b,
    required this.c,
    required this.delayMs,
    required this.receivedAt,
  });

  factory PartEvent.fromJson(Map<String, dynamic> json, {DateTime? now}) {
    return PartEvent(
      seqId: (json['seq_id'] as num?)?.toInt() ?? 0,
      color: (json['color'] ?? 'UNKNOWN').toString().toUpperCase(),
      mode: (json['mode'] ?? 'TCS').toString(),
      box: (json['box'] as num?)?.toInt() ?? 0,
      r: (json['r'] as num?)?.toInt() ?? 0,
      g: (json['g'] as num?)?.toInt() ?? 0,
      b: (json['b'] as num?)?.toInt() ?? 0,
      c: (json['c'] as num?)?.toInt() ?? 0,
      delayMs: (json['delay_ms'] as num?)?.toInt() ?? 0,
      receivedAt: now ?? DateTime.now(),
    );
  }
}

/// Vardiya sayaçlarını, bant durumunu ve duruş sürelerini yöneten durum sınıfı.
class ShiftState extends ChangeNotifier {
  int _redCount = 0;
  int _greenCount = 0;
  int _blueCount = 0;
  int _unknownCount = 0;

  final Set<int> _seenSeqIds = {};
  final List<PartEvent> _recentEvents = [];
  PartEvent? _lastEvent;

  DateTime _shiftStart = DateTime.now();
  bool _beltRunning = false;
  DateTime? _stoppedSince;
  int _accumulatedDowntimeSec = 0;

  int get redCount => _redCount;
  int get greenCount => _greenCount;
  int get blueCount => _blueCount;
  int get unknownCount => _unknownCount;
  int get totalCount => _redCount + _greenCount + _blueCount + _unknownCount;

  List<PartEvent> get recentEvents => List.unmodifiable(_recentEvents);
  PartEvent? get lastEvent => _lastEvent;
  bool get beltRunning => _beltRunning;

  double get successRate {
    if (totalCount == 0) return 100.0;
    final known = _redCount + _greenCount + _blueCount;
    return (known / totalCount) * 100.0;
  }

  int currentDowntimeSec([DateTime? now]) {
    final current = now ?? DateTime.now();
    int total = _accumulatedDowntimeSec;
    if (!_beltRunning && _stoppedSince != null) {
      total += current.difference(_stoppedSince!).inSeconds;
    }
    return total < 0 ? 0 : total;
  }

  double hourlyRate([DateTime? now]) {
    final current = now ?? DateTime.now();
    final elapsedSec = current.difference(_shiftStart).inSeconds;
    if (elapsedSec <= 0 || totalCount == 0) return 0.0;
    return (totalCount / elapsedSec) * 3600.0;
  }

  /// MQTT'den gelen mesajı işler ve ilgili sayaçları günceller.
  void handleMqttMessage(String topic, String payload, {DateTime? now}) {
    final current = now ?? DateTime.now();
    try {
      final decoded = jsonDecode(payload);
      if (decoded is! Map<String, dynamic>) return;

      if (topic.endsWith('/events')) {
        final evt = PartEvent.fromJson(decoded, now: current);
        // QoS 1 tekrar iletiminde aynı sıra numarasını iki kez sayma.
        if (evt.seqId > 0 && _seenSeqIds.contains(evt.seqId)) return;
        if (evt.seqId > 0) _seenSeqIds.add(evt.seqId);

        _lastEvent = evt;
        _recentEvents.insert(0, evt);
        if (_recentEvents.length > 100) {
          _recentEvents.removeLast();
        }

        switch (evt.color) {
          case 'RED':
            _redCount++;
            break;
          case 'GREEN':
            _greenCount++;
            break;
          case 'BLUE':
            _blueCount++;
            break;
          default:
            _unknownCount++;
            break;
        }
        notifyListeners();
      } else if (topic.endsWith('/status')) {
        final beltStr = (decoded['belt'] ?? '').toString().toUpperCase();
        final nowRunning = beltStr == 'RUNNING';

        if (nowRunning && !_beltRunning) {
          if (_stoppedSince != null) {
            _accumulatedDowntimeSec += current
                .difference(_stoppedSince!)
                .inSeconds;
            _stoppedSince = null;
          }
          _beltRunning = true;
          notifyListeners();
        } else if (!nowRunning && _beltRunning) {
          _stoppedSince = current;
          _beltRunning = false;
          notifyListeners();
        }
      }
    } catch (_) {
      // Bozuk veya beklenmeyen JSON mesajlarını sessizce yok say.
    }
  }

  /// Vardiya sayaçlarını ve istatistikleri sıfırlar.
  void resetShift({DateTime? now}) {
    final current = now ?? DateTime.now();
    _redCount = 0;
    _greenCount = 0;
    _blueCount = 0;
    _unknownCount = 0;
    _seenSeqIds.clear();
    _recentEvents.clear();
    _lastEvent = null;
    _shiftStart = current;
    _accumulatedDowntimeSec = 0;
    _stoppedSince = _beltRunning ? null : current;
    notifyListeners();
  }
}
