import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:macless_haystack/map/map.dart';
import 'package:macless_haystack/preferences/user_preferences_model.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  test('the app follows the phone until a theme is chosen', () async {
    SharedPreferences.setMockInitialValues({});
    final preferences = UserPreferences();
    await pumpEventQueue();
    expect(preferences.themeMode, ThemeMode.system);
    await preferences.setThemeMode(ThemeMode.dark);

    final restarted = UserPreferences();
    await pumpEventQueue();
    expect(restarted.themeMode, ThemeMode.dark);
  });

  test('an unknown stored theme means system', () async {
    SharedPreferences.setMockInitialValues({themeModeKey: 'sepia'});
    final preferences = UserPreferences();
    await pumpEventQueue();
    expect(preferences.themeMode, ThemeMode.system);
  });

  testWidgets('the map follows the app unless it is switched', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final preferences = UserPreferences();
    late bool dark;
    Widget app(ThemeMode mode) => ChangeNotifierProvider.value(
          value: preferences,
          child: MaterialApp(
            theme: ThemeData.light(),
            darkTheme: ThemeData.dark(),
            themeMode: mode,
            home: Builder(builder: (context) {
              dark = isMapDark(context);
              return const SizedBox();
            }),
          ),
        );

    await tester.pumpWidget(app(ThemeMode.light));
    expect(dark, isFalse);
    await tester.pumpWidget(app(ThemeMode.dark));
    await tester.pumpAndSettle();
    expect(dark, isTrue);

    await preferences.setDarkMap(false);
    await tester.pump();
    expect(dark, isFalse);

    await preferences.setDarkMap(null);
    await tester.pump();
    expect(dark, isTrue);
  });
}
