import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:macless_haystack/location/location_model.dart';

void main() {
  testWidgets('follows the phone only while the app is visible', (tester) async {
    var listening = false;
    final messenger = tester.binding.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(const MethodChannel('lyokone/location'), (call) async {
      return call.method == 'getLocation' ? {'latitude': 47.0, 'longitude': 8.0} : 1;
    });
    messenger.setMockStreamHandler(
        const EventChannel('lyokone/locationstream'),
        MockStreamHandler.inline(
            onListen: (_, events) => listening = true, onCancel: (_) => listening = false));

    Future<void> go(List<AppLifecycleState> states) async {
      states.forEach(tester.binding.handleAppLifecycleStateChanged);
      await tester.pump();
    }

    const inactive = AppLifecycleState.inactive, hidden = AppLifecycleState.hidden;
    await go([AppLifecycleState.resumed]);
    final model = LocationModel();
    await model.requestLocationUpdates();
    await tester.pump();
    expect(listening, isTrue);

    await go([inactive, hidden, AppLifecycleState.paused]);
    expect(listening, isFalse);
    await model.requestLocationUpdates(); // the answer came after the app was closed
    await tester.pump();
    expect(listening, isFalse);

    await go([hidden, inactive, AppLifecycleState.resumed]);
    expect(listening, isTrue);

    model.cancelLocationUpdates();
    await go([inactive, hidden, inactive, AppLifecycleState.resumed]);
    expect(listening, isFalse);
  });
}
