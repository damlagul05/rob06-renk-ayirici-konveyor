import 'package:flutter_test/flutter_test.dart';
import 'package:rob06_vardiya_app/main.dart';
import 'package:rob06_vardiya_app/shift_state.dart';

void main() {
  test('ShiftState increments color counters and ignores duplicate seq_id', () {
    final state = ShiftState();

    state.handleMqttMessage(
      'conveyor/events',
      '{"seq_id":1,"color":"RED","mode":"TCS","box":1,"r":900,"g":200,"b":180,"c":1300,"delay_ms":800}',
    );
    state.handleMqttMessage(
      'conveyor/events',
      '{"seq_id":1,"color":"RED","mode":"TCS","box":1,"r":900,"g":200,"b":180,"c":1300,"delay_ms":800}',
    );
    state.handleMqttMessage(
      'conveyor/events',
      '{"seq_id":2,"color":"GREEN","mode":"TCS","box":2,"r":210,"g":850,"b":200,"c":1300,"delay_ms":800}',
    );
    state.handleMqttMessage(
      'conveyor/events',
      '{"seq_id":3,"color":"BLUE","mode":"CAM","box":3,"r":0,"g":0,"b":0,"c":0,"delay_ms":750}',
    );

    expect(state.redCount, 1);
    expect(state.greenCount, 1);
    expect(state.blueCount, 1);
    expect(state.unknownCount, 0);
    expect(state.totalCount, 3);
    expect(state.lastEvent?.seqId, 3);
  });

  test('ShiftState tracks belt running/stopped downtime', () {
    final state = ShiftState();
    final t0 = DateTime(2026, 11, 29, 21, 0, 0);

    state.handleMqttMessage('conveyor/status', '{"belt":"RUNNING"}', now: t0);
    expect(state.beltRunning, isTrue);

    state.handleMqttMessage(
      'conveyor/status',
      '{"belt":"STOPPED"}',
      now: t0.add(const Duration(seconds: 10)),
    );
    expect(state.beltRunning, isFalse);

    state.handleMqttMessage(
      'conveyor/status',
      '{"belt":"RUNNING"}',
      now: t0.add(const Duration(seconds: 25)),
    );
    expect(state.beltRunning, isTrue);
    expect(state.currentDowntimeSec(t0.add(const Duration(seconds: 30))), 15);
  });

  testWidgets('Shift dashboard renders initial counters', (tester) async {
    await tester.pumpWidget(const Rob06ShiftApp(autoConnect: false));

    expect(find.text('ROB-06 Vardiya Raporu'), findsOneWidget);
    expect(find.text('Kırmızı'), findsOneWidget);
    expect(find.text('Yeşil'), findsOneWidget);
    expect(find.text('Mavi'), findsOneWidget);
    expect(find.text('0'), findsNWidgets(4));
  });
}
