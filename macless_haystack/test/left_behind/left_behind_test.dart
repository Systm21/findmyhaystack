import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_settings_screens/flutter_settings_screens.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/accessory/accessory_registry.dart';
import 'package:macless_haystack/findMy/find_my_controller.dart';
import 'package:macless_haystack/left_behind/left_behind.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('findmyhaystack/left_behind');
  const privateKey = 'AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGw==';
  late List<MethodCall> calls;
  late AccessoryRegistry registry;

  Accessory tag(String id, {String apple = '', List<String> more = const [], String? google}) => Accessory(
      id: id,
      name: id,
      hashedPublicKey: apple,
      datePublished: null,
      hashesWithTS: {},
      locationHistory: [],
      lastBatteryStatus: null,
      additionalKeys: more,
      googleId: google);

  Map<String, dynamic> googleIds(String eid, {bool rolling = false, int? fetched}) => {
        'rolling': rolling,
        'validUntil': rolling ? 1800000000 : null,
        'eids': [eid],
        'fetched': fetched ?? DateTime.now().millisecondsSinceEpoch,
      };

  setUp(() async {
    debugDefaultTargetPlatformOverride = TargetPlatform.android;
    FlutterSecureStorage.setMockInitialValues({});
    calls = [];
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel,
        (call) async {
      calls.add(call);
      if (call.method == 'takeOpenedTag') return null;
      return {'supported': true, 'running': true, 'places': '[{"name":"Home","latitude":47,"longitude":8.5,"radius":150}]',
        'lastSeen': {'a': 1000}};
    });
    registry = AccessoryRegistry();
  });
  tearDown(() => debugDefaultTargetPlatformOverride = null);

  Future<LeftBehind> start(Map<String, dynamic> storedGoogleIds) async {
    SharedPreferences.setMockInitialValues({
      'LEFT_BEHIND_GOOGLE_IDS': jsonEncode(storedGoogleIds),
      'HAYSTACK_URL': 'http://127.0.0.1:9', // nothing answers there
    });
    await Settings.init();
    final watch = LeftBehind(registry);
    await pumpEventQueue();
    return watch;
  }

  test('reads the state of the Android service', () async {
    final watch = await start({});
    expect(watch.supported, isTrue);
    expect(watch.state.places.single.name, 'Home');
    expect(watch.state.lastSeen['a'], DateTime.fromMillisecondsSinceEpoch(1000));
    expect(watch.state.canWatch, isFalse);
  });

  test('describes what a tag sends, without its private key', () async {
    final watch = await start({'g1': googleIds('ab' * 20)});
    final pair = await FindMyController.importKeyPair(privateKey);
    final tags = await watch.describeTags([tag('a', apple: pair.hashedPublicKey, google: 'g1')]);

    final advertised = base64Decode(pair.getBase64AdvertisementKey());
    expect(tags.single['appleKeys'], [
      [for (final b in advertised.sublist(6)) b.toRadixString(16).padLeft(2, '0')].join()
    ]);
    expect((tags.single['appleKeys'] as List).single, hasLength(44));
    expect(tags.single['googleIds'], ['ab' * 20]);
    expect(tags.single['googleIdsUntil'], isNull);
    expect(jsonEncode(tags), isNot(contains(privateKey)));
    expect(watch.problems, isEmpty);
  });

  test('a rolling Google tag keeps its stored identifiers if the endpoint is away', () async {
    final watch = await start({'g1': googleIds('cd' * 20, rolling: true, fetched: 0)});
    final tags = await watch.describeTags([tag('a', google: 'g1')]);
    expect(tags.single['googleIds'], ['cd' * 20]);
    expect(tags.single['googleIdsUntil'], 1800000000000);
    expect(watch.problems, isEmpty);
  });

  test('a Google tag that cannot be recognized gives a reason and is not watched', () async {
    final watch = await start({});
    final accessory = tag('a', google: 'g9');
    registry.addAccessory(accessory);
    final problem = await watch.setWatched(accessory, true);
    expect(problem, isNotEmpty);
    expect(accessory.notifyLeftBehind, isFalse);
  });

  test('the two switches of a tag are independent', () async {
    final watch = await start({});
    final pair = await FindMyController.importKeyPair(privateKey);
    final scooter = tag('a', apple: pair.hashedPublicKey);
    registry.addAccessory(scooter);

    List<bool> sent() {
      final tags = jsonDecode(calls.lastWhere((c) => c.method == 'setTags').arguments as String) as List;
      return [for (final t in tags) ...[t['alert'] as bool, t['share'] as bool]];
    }

    expect(await watch.setShared(scooter, true), isNull);
    expect(sent(), [false, true]);
    expect(await watch.setWatched(scooter, true), isNull);
    expect(sent(), [true, true]);
    await watch.setShared(scooter, false);
    expect(sent(), [true, false]);
    await watch.setWatched(scooter, false);
    expect(sent(), isEmpty);
  });

  test('the choice is stored with the tag', () {
    final accessory = tag('a', google: 'g1')..notifyLeftBehind = true
      ..shareNearby = true;
    expect(Accessory.fromJson(jsonDecode(jsonEncode(accessory))).notifyLeftBehind, isTrue);
    expect(accessory.clone().notifyLeftBehind, isTrue);
    expect(Accessory.fromJson(jsonDecode(jsonEncode(accessory))).shareNearby, isTrue);
    expect(accessory.clone().shareNearby, isTrue);
  });
}
