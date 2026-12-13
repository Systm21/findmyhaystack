import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_settings_screens/flutter_settings_screens.dart';
import 'package:geocoding/geocoding.dart';
import 'package:latlong2/latlong.dart';
import 'package:macless_haystack/accessory/accessory_battery.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/accessory/accessory_registry.dart';
import 'package:macless_haystack/findMy/models.dart';
import 'package:macless_haystack/location/location_model.dart';
import 'package:mockito/annotations.dart';
import 'package:mockito/mockito.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:test/test.dart';

import 'accessory_registry_test.mocks.dart';

/// Every report gets its own hash. The registry skips reports whose hash
/// (last 10 characters) it has already seen, so hashes must not collide.
int _hashCounter = 0;

FindMyLocationReport appleReport(double lat, double lon, DateTime timestamp,
    {AccessoryBatteryStatus? battery}) {
  final report = FindMyLocationReport.withHash(
      lat, lon, timestamp, 'apple-${(_hashCounter++).toString().padLeft(10, '0')}');
  report.batteryStatus = battery;
  return report;
}

FindMyLocationReport googleReport(double lat, double lon, DateTime timestamp) {
  final report = FindMyLocationReport.withHash(lat, lon, timestamp,
      'google-${(_hashCounter++).toString().padLeft(10, '0')}');
  report.network = 'google';
  return report;
}

DateTime at(int hour, [int minute = 0, int day = 1]) =>
    DateTime(2024, 1, day, hour, minute);

Accessory newAccessory(LocationModel locationModel,
    {String hashedPublicKey = 'apple-key', String? googleId}) {
  final accessory = Accessory(
      id: 'accessory-1',
      name: 'Tag',
      hashedPublicKey: hashedPublicKey,
      datePublished: null,
      hashesWithTS: {},
      locationHistory: [],
      lastBatteryStatus: null,
      additionalKeys: [],
      googleId: googleId);
  accessory.locationModel = locationModel;
  return accessory;
}

///
/// Creates the default history (reports are passed in unsorted order):
///  LAT  | LON | start | end
///  1      2     8:00    9:00
///  2      2     10:00   10:00
///  1      2     12:00   12:00
///
Future<List<FindMyLocationReport>> fillDefaultLocations(
    AccessoryRegistry registry, Accessory accessory) async {
  final reports = [
    appleReport(1, 2, at(8)),
    appleReport(2, 2, at(10)),
    appleReport(1, 2, at(9)),
    appleReport(1, 2, at(12)),
  ];
  await registry.fillLocationHistory(reports, accessory);
  return reports;
}

void expectEntry(Pair entry, double lat, double lon, DateTime start,
    DateTime end) {
  expect(entry.location, LatLng(lat, lon));
  expect(entry.start, start);
  expect(entry.end, end);
}

@GenerateMocks([LocationModel, FlutterSecureStorage])
void main() {
  late MockLocationModel locationModel;
  late MockFlutterSecureStorage storage;
  late AccessoryRegistry registry;
  late Accessory accessory;

  setUpAll(() async {
    SharedPreferences.setMockInitialValues({});
    await Settings.init();
  });

  setUp(() {
    locationModel = MockLocationModel();
    when(locationModel.getAddress(any))
        .thenAnswer((_) async => const Placemark());
    storage = MockFlutterSecureStorage();
    registry = AccessoryRegistry();
    registry.setStorage = storage;
    accessory = newAccessory(locationModel);
  });

  group('fillLocationHistory', () {
    test('same location, unsorted, empty history: one merged entry',
        () async {
      await registry.fillLocationHistory([
        appleReport(1, 2, at(8)),
        appleReport(1, 2, at(6)),
        appleReport(1, 2, at(10)),
      ], accessory);

      expect(accessory.locationHistory.length, 1);
      expectEntry(accessory.locationHistory[0], 1, 2, at(6), at(10));
      expect(accessory.latestHistoryEntry(), at(10));
      expect(accessory.datePublished, at(10));
      expect(accessory.lastLocation, const LatLng(1, 2));
      expect(accessory.lastNetwork, 'apple');
    });

    test('different locations, unsorted, empty history: one entry per stay',
        () async {
      await fillDefaultLocations(registry, accessory);

      final history = accessory.locationHistory;
      expect(history.length, 3);
      expectEntry(history[0], 1, 2, at(8), at(9));
      expectEntry(history[1], 2, 2, at(10), at(10));
      expectEntry(history[2], 1, 2, at(12), at(12));

      // latestHistoryEntry is the end of the first stored entry
      expect(accessory.latestHistoryEntry(), at(9));
      expect(accessory.datePublished, at(12));
      expect(accessory.lastLocation, const LatLng(1, 2));
    });

    test('the same reports a second time change nothing', () async {
      final reports = await fillDefaultLocations(registry, accessory);
      accessory.hasChangedFlag = false;

      reports.shuffle();
      await registry.fillLocationHistory(reports, accessory);

      final history = accessory.locationHistory;
      expect(history.length, 3);
      expectEntry(history[0], 1, 2, at(8), at(9));
      expectEntry(history[1], 2, 2, at(10), at(10));
      expectEntry(history[2], 1, 2, at(12), at(12));
      expect(accessory.datePublished, at(12));
      expect(accessory.hasChangedFlag, isFalse);
    });

    test('a known hash is skipped even in a new report object', () async {
      final first = appleReport(1, 2, at(8));
      await registry.fillLocationHistory([first], accessory);

      final sameHash =
          FindMyLocationReport.withHash(5, 5, at(9), first.hash);
      await registry.fillLocationHistory([sameHash], accessory);

      expect(accessory.locationHistory.length, 1);
      expectEntry(accessory.locationHistory[0], 1, 2, at(8), at(8));
      expect(accessory.datePublished, at(8));
    });

    test('same location at the end extends the last entry', () async {
      await fillDefaultLocations(registry, accessory);

      await registry
          .fillLocationHistory([appleReport(1, 2, at(8, 0, 2))], accessory);

      final history = accessory.locationHistory;
      expect(history.length, 3);
      expectEntry(history[2], 1, 2, at(12), at(8, 0, 2));
      expect(accessory.latestHistoryEntry(), at(9));
      expect(accessory.datePublished, at(8, 0, 2));
      expect(accessory.lastLocation, const LatLng(1, 2));
    });

    test('same location inside an entry changes nothing', () async {
      await fillDefaultLocations(registry, accessory);

      await registry
          .fillLocationHistory([appleReport(1, 2, at(8, 30))], accessory);

      final history = accessory.locationHistory;
      expect(history.length, 3);
      expectEntry(history[0], 1, 2, at(8), at(9));
      expectEntry(history[2], 1, 2, at(12), at(12));
      expect(accessory.datePublished, at(12));
      expect(accessory.lastLocation, const LatLng(1, 2));
    });

    test('other location inside the first entry splits it', () async {
      await fillDefaultLocations(registry, accessory);

      await registry
          .fillLocationHistory([appleReport(4, 5, at(8, 30))], accessory);

      final history = accessory.getSortedLocationHistory();
      expect(history.length, 5);
      expectEntry(history[0], 1, 2, at(8), at(8));
      expectEntry(history[1], 4, 5, at(8, 30), at(8, 30));
      expectEntry(history[2], 1, 2, at(9), at(9));
      expectEntry(history[3], 2, 2, at(10), at(10));
      expectEntry(history[4], 1, 2, at(12), at(12));
      // An older report does not move the last known location
      expect(accessory.datePublished, at(12));
      expect(accessory.lastLocation, const LatLng(1, 2));
    });

    test('other location inside a later entry splits that entry', () async {
      await registry.fillLocationHistory([
        appleReport(1, 2, at(8)),
        appleReport(1, 2, at(9)),
        appleReport(2, 2, at(10)),
        appleReport(2, 2, at(11)),
        appleReport(1, 2, at(12)),
      ], accessory);
      expect(accessory.locationHistory.length, 3);

      await registry
          .fillLocationHistory([appleReport(4, 5, at(10, 30))], accessory);

      final history = accessory.getSortedLocationHistory();
      expect(history.length, 5);
      expectEntry(history[0], 1, 2, at(8), at(9));
      expectEntry(history[1], 2, 2, at(10), at(10));
      expectEntry(history[2], 4, 5, at(10, 30), at(10, 30));
      expectEntry(history[3], 2, 2, at(11), at(11));
      expectEntry(history[4], 1, 2, at(12), at(12));
    });

    test('other location at the exact time of an entry is skipped', () async {
      await fillDefaultLocations(registry, accessory);

      await registry.fillLocationHistory([
        appleReport(4, 5, at(8)),
        appleReport(4, 5, at(9)),
      ], accessory);

      final history = accessory.getSortedLocationHistory();
      expect(history.length, 3);
      expectEntry(history[0], 1, 2, at(8), at(9));
      expect(accessory.datePublished, at(12));
      expect(accessory.lastLocation, const LatLng(1, 2));
    });

    test('other location at the end adds an entry and moves the last location',
        () async {
      await fillDefaultLocations(registry, accessory);

      await registry
          .fillLocationHistory([appleReport(1, 3, at(8, 0, 2))], accessory);

      final history = accessory.locationHistory;
      expect(history.length, 4);
      expectEntry(history[3], 1, 3, at(8, 0, 2), at(8, 0, 2));
      expect(accessory.latestHistoryEntry(), at(9));
      expect(accessory.datePublished, at(8, 0, 2));
      expect(accessory.lastLocation, const LatLng(1, 3));
    });

    test('reports with coordinates out of range are not added to the history',
        () async {
      await registry.fillLocationHistory([
        appleReport(95, 2, at(9)),
        appleReport(1, 200, at(10)),
        appleReport(1, 2, at(12)),
      ], accessory);

      expect(accessory.locationHistory.length, 1);
      expectEntry(accessory.locationHistory[0], 1, 2, at(12), at(12));
    });
  });

  group('fillLocationHistory with invalid reports', () {
    test('an invalid newest report does not become the last location',
        () async {
      await registry.fillLocationHistory([
        appleReport(1, 2, at(8)),
        appleReport(1, 200, at(11)),
        appleReport(95, 2, at(12)),
      ], accessory);

      expect(accessory.datePublished, at(8));
      expect(accessory.lastLocation, const LatLng(1, 2));
      expect(accessory.locationHistory.length, 1);
    });

    test('only invalid reports leave the last location unknown', () async {
      await registry.fillLocationHistory(
          [appleReport(-91, 2, at(12))], accessory);

      expect(accessory.datePublished, isNull);
      expect(accessory.lastLocation, isNull);
      expect(accessory.locationHistory, isEmpty);
    });
  });

  group('fillLocationHistory with Apple and Google reports', () {
    test('a newer Google report wins over an older Apple report', () async {
      await registry.fillLocationHistory([
        googleReport(3, 4, at(11)),
        appleReport(1, 2, at(10)),
      ], accessory);

      expect(accessory.datePublished, at(11));
      expect(accessory.lastLocation, const LatLng(3, 4));
      expect(accessory.lastNetwork, 'google');
    });

    test('a newer Apple report wins over an older Google report', () async {
      await registry.fillLocationHistory([
        appleReport(1, 2, at(12), battery: AccessoryBatteryStatus.medium),
        googleReport(3, 4, at(11)),
      ], accessory);

      expect(accessory.datePublished, at(12));
      expect(accessory.lastLocation, const LatLng(1, 2));
      expect(accessory.lastNetwork, 'apple');
      expect(accessory.lastBatteryStatus, AccessoryBatteryStatus.medium);
    });

    test('a Google report keeps the battery status of earlier Apple reports',
        () async {
      await registry.fillLocationHistory(
          [appleReport(1, 2, at(10), battery: AccessoryBatteryStatus.low)],
          accessory);

      await registry
          .fillLocationHistory([googleReport(3, 4, at(11))], accessory);

      expect(accessory.lastNetwork, 'google');
      expect(accessory.lastBatteryStatus, AccessoryBatteryStatus.low);
    });

    test('an older report of the other network does not move the location',
        () async {
      await registry
          .fillLocationHistory([appleReport(1, 2, at(12))], accessory);

      await registry
          .fillLocationHistory([googleReport(3, 4, at(11))], accessory);

      expect(accessory.datePublished, at(12));
      expect(accessory.lastLocation, const LatLng(1, 2));
      expect(accessory.lastNetwork, 'apple');
    });

    test('both networks feed one history', () async {
      await registry.fillLocationHistory([
        appleReport(1, 2, at(8)),
        googleReport(1.0005, 2.0005, at(9)),
        appleReport(1, 2, at(10)),
        googleReport(3, 4, at(11)),
      ], accessory);

      final history = accessory.locationHistory;
      expect(history.length, 2);
      // Locations closer than 0.001° are the same stay, whichever network saw them
      expectEntry(history[0], 1, 2, at(8), at(10));
      expectEntry(history[1], 3, 4, at(11), at(11));
    });
  });

  group('loadLocationReports', () {
    late Map<String, List<FindMyLocationReport>> appleReports;
    late Map<String, List<FindMyLocationReport>> googleReports;
    late List<String> fetchedApple;
    late List<List<String>> fetchedGoogle;

    Future<int> refresh(List<Accessory> accessories) =>
        registry.loadLocationReports(accessories);

    setUp(() {
      appleReports = {};
      googleReports = {};
      fetchedApple = [];
      fetchedGoogle = [];
      registry.appleReportsFetcher = (accessory, url) async {
        fetchedApple.add(accessory.hashedPublicKey);
        return appleReports[accessory.hashedPublicKey] ?? [];
      };
      registry.googleReportsFetcher = (ids, days) async {
        fetchedGoogle.add(ids);
        return {for (final id in ids) id: googleReports[id] ?? []};
      };
    });

    test('newest report of both networks wins (Google newer)', () async {
      final tag = newAccessory(locationModel, googleId: 'g1');
      tag.datePublished = at(7);
      appleReports['apple-key'] = [
        appleReport(1, 2, at(8)),
        appleReport(1, 2, at(10), battery: AccessoryBatteryStatus.ok),
      ];
      googleReports['g1'] = [googleReport(3, 4, at(11)), googleReport(3, 4, at(9))];

      final count = await refresh([tag]);

      expect(count, 4);
      expect(fetchedApple, ['apple-key']);
      expect(fetchedGoogle, [
        ['g1']
      ]);
      expect(tag.datePublished, at(11));
      expect(tag.lastLocation, const LatLng(3, 4));
      expect(tag.lastNetwork, 'google');
      expect(tag.hasChangedFlag, isTrue);
      expect(registry.lastWarnings, isEmpty);
      expect(tag.locationHistory.length, 4);
    });

    test('newest report of both networks wins (Apple newer)', () async {
      final tag = newAccessory(locationModel, googleId: 'g1');
      tag.datePublished = at(7);
      appleReports['apple-key'] = [
        appleReport(1, 2, at(12), battery: AccessoryBatteryStatus.ok),
      ];
      googleReports['g1'] = [googleReport(3, 4, at(11))];

      await refresh([tag]);

      expect(tag.datePublished, at(12));
      expect(tag.lastLocation, const LatLng(1, 2));
      expect(tag.lastNetwork, 'apple');
      expect(tag.lastBatteryStatus, AccessoryBatteryStatus.ok);
    });

    test('newest report wins also without a known location before', () async {
      final tag = newAccessory(locationModel, googleId: 'g1');
      appleReports['apple-key'] = [appleReport(1, 2, at(10))];
      googleReports['g1'] = [googleReport(3, 4, at(11))];

      await refresh([tag]);

      expect(tag.datePublished, at(11));
      expect(tag.lastLocation, const LatLng(3, 4));
      expect(tag.lastNetwork, 'google');
    });

    test('first location and history are there right after the refresh',
        () async {
      final tag = newAccessory(locationModel);
      expect(tag.datePublished, isNull);
      appleReports['apple-key'] = [
        appleReport(1, 2, at(8)),
        appleReport(1, 2, at(9)),
        appleReport(3, 4, at(10)),
      ];

      await registry.loadLocationReports([tag]);

      expect(tag.datePublished, at(10));
      expect(tag.lastLocation, const LatLng(3, 4));
      expect(tag.lastNetwork, 'apple');
      expect(tag.hasChangedFlag, isTrue);
      expect(tag.locationHistory.length, 2);
      expectEntry(tag.locationHistory[0], 1, 2, at(8), at(9));
      verify(storage.write(key: historyStorageKey, value: anyNamed('value')))
          .called(1);
    });

    test('an invalid newest report does not become the last location',
        () async {
      final tag = newAccessory(locationModel, googleId: 'g1');
      tag.datePublished = at(7);
      appleReports['apple-key'] = [appleReport(1, 2, at(10))];
      googleReports['g1'] = [googleReport(95, 4, at(12))];

      await registry.loadLocationReports([tag]);

      expect(tag.datePublished, at(10));
      expect(tag.lastLocation, const LatLng(1, 2));
      expect(tag.lastNetwork, 'apple');
      expect(tag.locationHistory.length, 1);
    });

    test('reports older than the known location do not move it', () async {
      final tag = newAccessory(locationModel, googleId: 'g1');
      tag.datePublished = at(12);
      tag.lastLocation = const LatLng(5, 5);
      tag.lastNetwork = 'apple';
      appleReports['apple-key'] = [appleReport(1, 2, at(10))];
      googleReports['g1'] = [googleReport(3, 4, at(11))];

      await refresh([tag]);

      expect(tag.datePublished, at(12));
      expect(tag.lastLocation, const LatLng(5, 5));
      expect(tag.lastNetwork, 'apple');
      expect(tag.hasChangedFlag, isFalse);
    });

    test('Google-only accessories are not fetched from Apple', () async {
      final tag =
          newAccessory(locationModel, hashedPublicKey: '', googleId: 'g1');
      googleReports['g1'] = [googleReport(3, 4, at(11))];

      final count = await refresh([tag]);

      expect(count, 1);
      expect(fetchedApple, isEmpty);
      expect(tag.lastNetwork, 'google');
      expect(tag.lastLocation, const LatLng(3, 4));
    });

    test('Apple-only accessories are not fetched from Google', () async {
      final tag = newAccessory(locationModel);
      appleReports['apple-key'] = [appleReport(1, 2, at(10))];

      await refresh([tag]);

      expect(fetchedGoogle, isEmpty);
      expect(tag.lastNetwork, 'apple');
    });

    test('reports go to the accessory they belong to', () async {
      final appleTag = newAccessory(locationModel, hashedPublicKey: 'a1');
      final googleTag =
          newAccessory(locationModel, hashedPublicKey: '', googleId: 'g2');
      appleReports['a1'] = [appleReport(1, 2, at(10))];
      googleReports['g2'] = [googleReport(3, 4, at(11))];

      await refresh([appleTag, googleTag]);

      expect(appleTag.lastLocation, const LatLng(1, 2));
      expect(appleTag.lastNetwork, 'apple');
      expect(googleTag.lastLocation, const LatLng(3, 4));
      expect(googleTag.lastNetwork, 'google');
    });

    test('a failing network is a warning when the other one delivers',
        () async {
      final tag = newAccessory(locationModel, googleId: 'g1');
      appleReports['apple-key'] = [appleReport(1, 2, at(10))];
      registry.googleReportsFetcher =
          (ids, days) => Future.error(Exception('endpoint down'));

      await refresh([tag]);

      expect(registry.lastWarnings.length, 1);
      expect(registry.lastWarnings.single, startsWith('Google Find Hub:'));
      expect(tag.lastNetwork, 'apple');
      expect(tag.lastLocation, const LatLng(1, 2));
    });

    test('fails when every network fails and nothing was delivered',
        () async {
      final tag = newAccessory(locationModel, googleId: 'g1');
      registry.appleReportsFetcher =
          (accessory, url) => Future.error(Exception('apple down'));
      registry.googleReportsFetcher =
          (ids, days) => Future.error(Exception('google down'));

      await expectLater(registry.loadLocationReports([tag]),
          throwsA(isA<Exception>()));
    });
  });
}
