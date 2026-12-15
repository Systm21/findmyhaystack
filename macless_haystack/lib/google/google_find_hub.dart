import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter_settings_screens/flutter_settings_screens.dart';
import 'package:http/http.dart' as http;
import 'package:logger/logger.dart';
import 'package:pointycastle/digests/sha256.dart';

import '../findMy/models.dart';
import '../preferences/user_preferences_model.dart';

/// A tracker in the user's Google Find Hub account (as known to the endpoint).
class GoogleDevice {
  final String id;
  final String name;

  /// 'tracker' (commercial tag), 'custom' (DIY tag) or 'android' (phone).
  final String kind;

  GoogleDevice(this.id, this.name, this.kind);

  factory GoogleDevice.fromJson(Map<String, dynamic> json) =>
      GoogleDevice(json['id'], json['name'] ?? '', json['kind'] ?? 'tracker');
}

class GoogleStatus {
  final bool configured;
  final String? account;
  final String? lastError;

  /// False if the endpoint runs without Apple login (Google only).
  final bool appleEnabled;

  GoogleStatus(this.configured, this.account, this.lastError, {this.appleEnabled = true});
}

/// Result of registering a new DIY tag in Google Find Hub.
class GoogleRegistration {
  final String? id;
  final String name;

  /// The advertisement key (EID) as hex, to be flashed onto the tag.
  final String eid;

  GoogleRegistration(this.id, this.name, this.eid);
}

class EndpointException implements Exception {
  final int? statusCode;
  final String message;

  EndpointException(this.message, [this.statusCode]);

  bool get notConfigured => statusCode == 409;

  @override
  String toString() => message;
}

/// Talks to the /google/* routes of the findmyhaystack endpoint. The endpoint
/// holds the Google login, decrypts the reports and keeps a history.
class GoogleFindHub {
  static final logger = Logger(printer: PrettyPrinter(methodCount: 0));

  static String get _baseUrl {
    var url = Settings.getValue<String>(endpointUrl) ?? '';
    if (url.isEmpty) url = 'http://localhost:6176';
    while (url.endsWith('/')) {
      url = url.substring(0, url.length - 1);
    }
    return url;
  }

  static String? get _credentials {
    final user = Settings.getValue<String>(endpointUser, defaultValue: '')!;
    final pass = Settings.getValue<String>(endpointPass, defaultValue: '')!;
    if (user.trim().isEmpty && pass.trim().isEmpty) return null;
    return 'Basic ${base64.encode(utf8.encode("$user:$pass"))}';
  }

  static Future<dynamic> _request(String method, String path,
      {Map<String, dynamic>? body,
      Duration timeout = const Duration(seconds: 90)}) async {
    final uri = Uri.parse('$_baseUrl$path');
    final headers = <String, String>{'Content-Type': 'application/json'};
    final credentials = _credentials;
    if (credentials != null) headers['Authorization'] = credentials;

    int status;
    String text;
    if (kIsWeb) {
      final response = method == 'GET'
          ? await http.get(uri, headers: headers).timeout(timeout)
          : await http
              .post(uri, headers: headers, body: jsonEncode(body ?? {}))
              .timeout(timeout);
      status = response.statusCode;
      text = response.body;
    } else {
      final client = HttpClient()
        // The endpoint usually runs with a self-signed certificate at home.
        ..badCertificateCallback = (X509Certificate cert, String host, int port) => true;
      try {
        final request = method == 'GET'
            ? await client.getUrl(uri)
            : await client.postUrl(uri);
        headers.forEach(request.headers.set);
        if (method != 'GET') {
          final encoded = utf8.encode(jsonEncode(body ?? {}));
          request.headers.set(HttpHeaders.contentLengthHeader, encoded.length);
          request.add(encoded);
        }
        final response = await request.close().timeout(timeout);
        status = response.statusCode;
        text = await response.transform(utf8.decoder).join();
      } finally {
        client.close();
      }
    }

    if (status == 401) {
      throw EndpointException('Authentication failure. User/password wrong', 401);
    }
    dynamic decoded;
    try {
      decoded = text.isEmpty ? null : jsonDecode(text);
    } catch (_) {
      decoded = null;
    }
    if (status != 200) {
      final error = decoded is Map ? decoded['error'] : null;
      if (status == 404) {
        throw EndpointException(
            'This endpoint does not support Google Find Hub. Update it to findmyhaystack.',
            404);
      }
      throw EndpointException(error?.toString() ?? 'Endpoint answered $status', status);
    }
    return decoded;
  }

  static Future<GoogleStatus> status() async {
    final json = await _request('GET', '/google/status',
        timeout: const Duration(seconds: 10));
    return GoogleStatus(json['configured'] == true, json['account'], json['lastError'],
        appleEnabled: json['appleEnabled'] != false);
  }

  static Future<List<GoogleDevice>> devices() async {
    final json = await _request('GET', '/google/devices');
    return (json['devices'] as List)
        .map((d) => GoogleDevice.fromJson(Map<String, dynamic>.from(d)))
        .toList();
  }

  static Future<GoogleRegistration> register(String name) async {
    final json = await _request('POST', '/google/register', body: {'name': name});
    return GoogleRegistration(json['id'], json['name'], json['eid']);
  }

  /// What the given trackers send by Bluetooth: {id: {'rolling', 'validUntil', 'eids'}}.
  /// Bought trackers are missing in the answer, the endpoint cannot compute theirs.
  static Future<Map<String, Map<String, dynamic>>> advertisedIds(List<String> ids) async {
    try {
      final json = await _request('POST', '/google/eids', body: {'ids': ids});
      return {
        for (final e in (json['tags'] as Map).entries)
          e.key as String: Map<String, dynamic>.from(e.value)
      };
    } on EndpointException catch (e) {
      if (e.statusCode != 404) rethrow;
      throw EndpointException('Update your endpoint to v0.5.0 or newer to recognize Google tags nearby.', 404);
    }
  }

  /// Fetches the stored and freshly located reports for the given trackers.
  static Future<Map<String, List<FindMyLocationReport>>> reports(
      Iterable<String> ids, int days) async {
    final idList = ids.toSet().toList();
    if (idList.isEmpty) return {};
    final json = await _request('POST', '/google/reports',
        body: {'ids': idList, 'days': days == 0 ? 30 : days, 'refresh': true});
    final result = <String, List<FindMyLocationReport>>{
      for (final id in idList) id: []
    };
    for (final raw in (json['results'] as List)) {
      final r = Map<String, dynamic>.from(raw);
      result.putIfAbsent(r['id'], () => []).add(reportFromJson(r));
    }
    final errors = json['errors'];
    if (errors is Map && errors.isNotEmpty) {
      logger.w('Google locate errors: $errors');
    }
    if (days == 0) {
      // "latest location only"
      result.updateAll((key, value) => value.take(1).toList());
    }
    return result;
  }

  static FindMyLocationReport reportFromJson(Map<String, dynamic> r) {
    final timestamp =
        DateTime.fromMillisecondsSinceEpoch((r['timestamp'] as num).toInt() * 1000);
    final lat = (r['lat'] as num).toDouble();
    final lon = (r['lon'] as num).toDouble();
    final report = FindMyLocationReport.withHash(
        lat, lon, timestamp, _hash('${r['id']}|${r['timestamp']}|$lat|$lon'));
    report.accuracy = (r['accuracy'] as num?)?.round() ?? 0;
    report.network = 'google';
    return report;
  }

  static String _hash(String input) {
    final digest = SHA256Digest().process(Uint8List.fromList(utf8.encode(input)));
    return 'g${base64.encode(digest)}';
  }
}
