import 'package:geocoding/geocoding.dart';
import 'package:intl/intl.dart';
import 'package:latlong2/latlong.dart';

/// "now", "5 min ago", "3 h ago", "yesterday 14:05", "12 Dec 09:30"
String relativeTime(DateTime? time, {DateTime? now}) {
  if (time == null || time.year <= 1970) return 'No location yet';
  now ??= DateTime.now();
  final diff = now.difference(time);
  if (diff.inSeconds < 60) return 'Now';
  if (diff.inMinutes < 60) return '${diff.inMinutes} min ago';
  if (diff.inHours < 12) return '${diff.inHours} h ago';
  final today = DateTime(now.year, now.month, now.day);
  final day = DateTime(time.year, time.month, time.day);
  final clock = DateFormat.Hm().format(time);
  if (day == today) return 'Today $clock';
  if (today.difference(day).inDays == 1) return 'Yesterday $clock';
  return '${DateFormat.MMMd().format(time)} $clock';
}

/// Human readable place, falling back to coordinates.
String placeName(Placemark? place, LatLng? location, {Placemark? here}) {
  if (place != null && (place.locality?.isNotEmpty ?? false)) {
    final street = place.street?.isNotEmpty ?? false ? place.street : null;
    if (here != null && here.country != place.country) {
      return '${place.locality}, ${place.country}';
    }
    return street != null ? '$street, ${place.locality}' : place.locality!;
  }
  if (location == null) return 'Unknown location';
  return '${location.latitude.toStringAsFixed(4)}, ${location.longitude.toStringAsFixed(4)}';
}

String formatDistance(double meters) {
  if (meters < 1000) return '${meters.round()} m';
  if (meters < 10000) return '${(meters / 1000).toStringAsFixed(1)} km';
  return '${(meters / 1000).round()} km';
}
