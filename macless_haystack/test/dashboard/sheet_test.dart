import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_settings_screens/flutter_settings_screens.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/accessory/accessory_registry.dart';
import 'package:macless_haystack/dashboard/dashboard.dart';
import 'package:macless_haystack/left_behind/left_behind.dart';
import 'package:macless_haystack/location/location_model.dart';
import 'package:macless_haystack/preferences/user_preferences_model.dart';
import 'package:macless_haystack/theme/app_theme.dart';
import 'package:macless_haystack/theme/motion.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

Map<String, dynamic> _tag(int i, {bool apple = true, bool google = true}) => {
      'id': 't$i',
      'name': 'Tag $i',
      'hashedPublicKey': apple ? 'k$i' : '',
      'datePublished': DateTime(2026, 12, 15).millisecondsSinceEpoch,
      'latitude': 47.37 + i * 0.001,
      'longitude': 8.54,
      'isActive': true,
      'icon': 'mappin',
      'color': 'ff0a84ff',
      'hashesWithTS': '{}',
      'additionalKeys': <String>[],
      if (google) 'googleId': 'g$i',
      'lastNetwork': google ? 'google' : 'apple',
    };

void main() {
  late AccessoryRegistry registry;

  Future<void> open(WidgetTester tester, List<Map<String, dynamic>> tags,
      {double textScale = 1, bool reduceMotion = false}) async {
    tester.view.physicalSize = const Size(412, 915);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    SharedPreferences.setMockInitialValues({
      fetchLocationOnStartupKey: false,
      locationPreferenceKnownKey: true,
      locationAccessWantedKey: false,
    });
    await Settings.init();
    FlutterSecureStorage.setMockInitialValues({
      for (var i = 0; i < tags.length; i++) 'k$i': 'x',
      accessoryStorageKey: jsonEncode(tags),
    });
    registry = AccessoryRegistry();
    await registry.loadAccessories();
    final preferences = UserPreferences();
    await tester.pump();
    await tester.pumpWidget(MultiProvider(
      providers: [
        ChangeNotifierProvider.value(value: registry),
        ChangeNotifierProvider.value(value: preferences),
        ChangeNotifierProvider(create: (_) => LocationModel()),
        ChangeNotifierProvider(create: (_) => LeftBehind(registry)),
      ],
      child: MaterialApp(
        theme: AppTheme.light(),
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(
              textScaler: TextScaler.linear(textScale), disableAnimations: reduceMotion),
          child: child!,
        ),
        home: const Dashboard(),
      ),
    ));
    await tester.pump(const Duration(seconds: 6)); // also past the map credit
    await tester.pump(const Duration(seconds: 1));
  }

  double top(WidgetTester tester) =>
      tester.getTopLeft(find.byType(CustomScrollView)).dy;

  /// Space between the last row and the lower edge of the screen.
  double below(WidgetTester tester, Finder finder) =>
      915 - tester.getBottomLeft(finder).dy;

  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 120; i++) {
      await tester.pump(const Duration(milliseconds: 16));
    }
  }

  Future<void> drag(WidgetTester tester, double dy, Duration duration) async {
    await tester.timedDragFrom(Offset(150, top(tester) + 40), Offset(0, dy), duration);
  }

  final both = [_tag(0), _tag(1), _tag(2)];

  testWidgets('the list opens with all tags and cannot be pulled higher', (tester) async {
    await open(tester, both);
    final opened = top(tester);
    expect(below(tester, find.text('Tag 2')), greaterThan(28));
    await drag(tester, -300, const Duration(milliseconds: 200));
    await settle(tester);
    expect(top(tester), closeTo(opened, 1));
  });

  testWidgets('a short fling closes and opens, a slow pull of the same length does not',
      (tester) async {
    await open(tester, both);
    final opened = top(tester);

    await drag(tester, 60, const Duration(milliseconds: 80));
    await settle(tester);
    final closed = top(tester);
    expect(closed, greaterThan(opened + 100));

    await drag(tester, -60, const Duration(milliseconds: 80));
    await settle(tester);
    expect(top(tester), closeTo(opened, 1));

    await drag(tester, 60, const Duration(milliseconds: 2500));
    await settle(tester);
    expect(top(tester), closeTo(opened, 1));
  });

  testWidgets('the sheet goes on at the speed of the finger and never overshoots',
      (tester) async {
    await open(tester, both);
    final opened = top(tester);
    final tops = <double>[];
    final gesture = await tester.startGesture(Offset(150, opened + 40));
    for (var i = 0; i < 8; i++) {
      await gesture.moveBy(const Offset(0, 14), timeStamp: Duration(milliseconds: 16 * (i + 1)));
      await tester.pump(const Duration(milliseconds: 16));
      tops.add(top(tester));
    }
    final dragStep = tops.last - tops[tops.length - 2];
    await gesture.up(timeStamp: const Duration(milliseconds: 130));
    for (var i = 0; i < 120; i++) {
      await tester.pump(const Duration(milliseconds: 16));
      tops.add(top(tester));
    }
    expect(dragStep, closeTo(14, 1));
    // No stop between the drag and the spring, then it only slows down
    expect(tops[8] - tops[7], closeTo(dragStep, 3));
    for (var i = 9; i < 20; i++) {
      expect(tops[i] - tops[i - 1], lessThanOrEqualTo(tops[i - 1] - tops[i - 2] + 0.5));
    }
    expect(tops.reduce((a, b) => a > b ? a : b), closeTo(tops.last, 0.5));
  });

  testWidgets('a finger catches the moving sheet and sends it back', (tester) async {
    await open(tester, both);
    final opened = top(tester);
    await drag(tester, 60, const Duration(milliseconds: 80));
    for (var i = 0; i < 6; i++) {
      await tester.pump(const Duration(milliseconds: 16));
    }
    final caught = top(tester);
    final gesture = await tester.startGesture(Offset(150, caught + 40));
    await tester.pump(const Duration(milliseconds: 16));
    final held = top(tester);
    await tester.pump(const Duration(milliseconds: 300));
    expect(top(tester), closeTo(held, 0.5)); // rests under the finger
    for (var i = 0; i < 5; i++) {
      await gesture.moveBy(const Offset(0, -16));
      await tester.pump(const Duration(milliseconds: 16));
    }
    await gesture.up();
    await settle(tester);
    expect(top(tester), closeTo(opened, 1));
  });

  testWidgets('a network filter hides the other tags and resizes the list', (tester) async {
    await open(tester, [_tag(0), _tag(1, google: false), _tag(2)]);
    final opened = top(tester);
    await tester.tap(find.text('Google').first);
    await settle(tester);
    expect(find.text('Tag 1'), findsNothing);
    expect(top(tester), greaterThan(opened + 40));
    await tester.tap(find.text('All').first);
    await settle(tester);
    expect(find.text('Tag 1'), findsOneWidget);
    expect(top(tester), closeTo(opened, 1));
  });

  testWidgets('a tag added on another page is visible afterwards', (tester) async {
    await open(tester, [_tag(0, google: false)]);
    Navigator.push(tester.element(find.byType(Dashboard)),
        MaterialPageRoute(builder: (_) => const Scaffold(body: Text('Add'))));
    await settle(tester);
    Navigator.pop(tester.element(find.text('Add')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 16));
    registry.addAccessory(Accessory.fromJson(_tag(1, apple: false)));
    await settle(tester);
    expect(below(tester, find.text('Tag 1')), greaterThan(28));
  });

  testWidgets('a long list scrolls to its end', (tester) async {
    await open(tester, [for (var i = 0; i < 15; i++) _tag(i)]);
    expect(top(tester), closeTo(915 * 0.08, 2));
    await tester.dragFrom(const Offset(150, 700), const Offset(0, -600));
    await settle(tester);
    expect(below(tester, find.text('Tag 14')), greaterThan(28));
  });

  testWidgets('tag: same space below the buttons and below the filter; back closes it',
      (tester) async {
    await open(tester, both);
    final list = top(tester);
    await tester.tap(find.text('Tag 1'));
    await settle(tester);
    final buttons = below(tester,
        find.ancestor(of: find.text('Edit'), matching: find.byType(Pressable)).first);
    await drag(tester, 60, const Duration(milliseconds: 80));
    await settle(tester);
    final filter = below(tester, find.ancestor(of: find.text('Google'), matching: find.byType(SizedBox)).first);
    expect(buttons, closeTo(28, 1));
    expect(filter, closeTo(buttons, 4));

    await tester.binding.handlePopRoute();
    await settle(tester);
    expect(find.text('Directions'), findsNothing);
    expect(top(tester), closeTo(list, 1));
  });

  testWidgets('the add button works, also right after closing a tag', (tester) async {
    await open(tester, both);
    await tester.tap(find.text('Tag 1'));
    await settle(tester);
    await tester.tap(find.byTooltip('Close'));
    await settle(tester);
    await tester.tap(find.byTooltip('Add tag'));
    await settle(tester);
    expect(find.text('From JSON file'), findsOneWidget);
    await tester.tap(find.text('Apple private key'));
    await settle(tester);
    expect(find.text('Import key'), findsOneWidget);
    await tester.drag(find.byType(ListView), const Offset(0, -900));
    await settle(tester);
    await tester.tap(find.text('Import'));
    await settle(tester);
    expect(tester.takeException(), isNull);
  });

  testWidgets('the handle works with a tap, without motion if wanted', (tester) async {
    await open(tester, both, reduceMotion: true);
    final opened = top(tester);
    await tester.tapAt(Offset(206, opened + 8));
    await tester.pump();
    await tester.pump();
    expect(top(tester), greaterThan(opened + 100));
    await tester.tapAt(Offset(206, top(tester) + 8));
    await tester.pump();
    await tester.pump();
    expect(top(tester), closeTo(opened, 1));
  });

  testWidgets('large text fits', (tester) async {
    await open(tester, both, textScale: 1.8);
    expect(tester.takeException(), isNull);
    await tester.tap(find.text('Tag 1'));
    await settle(tester);
    expect(tester.takeException(), isNull);
  });
}
