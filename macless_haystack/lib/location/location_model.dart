import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:geocoding/geocoding.dart' as geocode;
import 'package:latlong2/latlong.dart';
import 'package:location/location.dart';
import 'package:logger/logger.dart';

class LocationModel extends ChangeNotifier {
  LatLng? here;
  geocode.Placemark? herePlace;
  StreamSubscription<LocationData>? locationStream;
  bool initialLocationSet = false;
  Location location = Location();
  AppLifecycleListener? _lifecycle;

  var logger = Logger(
    printer: PrettyPrinter(methodCount: 0),
  );

  /// Requests access to the device location from the user.
  ///
  /// Initializes the location services and requests location
  /// access from the user if not granged.
  /// Returns if location access was granted.
  Future<bool> requestLocationAccess() async {
    bool serviceEnabled;
    PermissionStatus permissionGranted;

    serviceEnabled = await location.serviceEnabled();
    if (!serviceEnabled) {
      serviceEnabled = await location.requestService();
      if (!serviceEnabled) {
        return false;
      }
    }

    permissionGranted = await location.requestPermission();
    if (permissionGranted == PermissionStatus.denied) {
      permissionGranted = await location.requestPermission();
      if (permissionGranted != PermissionStatus.granted) {
        return false;
      }
    }
    return true;
  }

  /// Requests location updates from the platform.
  ///
  /// Listeners will be notified about location changes.
  Future<void> requestLocationUpdates() async {
    var permissionGranted = await requestLocationAccess();
    if (permissionGranted) {
      // Handle future location updates
      _lifecycle ??= AppLifecycleListener(onHide: _stopListening, onShow: _listen);
      _listen();

      var locationData = await location.getLocation();
      // Fetch the current location
      _updateLocation(locationData);
    } else {
      initialLocationSet = true;
      cancelLocationUpdates();
    }
  }

  /// Only while the app is visible: the watch for tags keeps it running in the
  /// background, and GPS would go on there.
  void _listen() {
    final state = WidgetsBinding.instance.lifecycleState;
    if (state == AppLifecycleState.hidden || state == AppLifecycleState.paused) return;
    locationStream ??= location.onLocationChanged.listen(_updateLocation);
  }

  void _stopListening() {
    locationStream?.cancel();
    locationStream = null;
  }

  /// Updates the current location if new location data is available.
  ///
  /// Additionally updates the current address information to match
  /// the new location.
  void _updateLocation(LocationData locationData) {
    if (locationData.latitude != null && locationData.longitude != null) {
      logger.d(
          'Location here: ${locationData.latitude!}, ${locationData.longitude!}');
      here = LatLng(locationData.latitude!, locationData.longitude!);
      initialLocationSet = true;
      getAddress(here!).then((value) {
        herePlace = value;
        notifyListeners();
      });
    } else {
      logger.e('Received invalid location data: $locationData');
    }
    notifyListeners();
  }

  /// Cancels the listening for location updates.
  void cancelLocationUpdates() {
    _lifecycle?.dispose();
    _lifecycle = null;
    _stopListening();
    _removeCurrentLocation();
    notifyListeners();
  }

  /// Resets the currently stored location and address information
  void _removeCurrentLocation() {
    here = null;
    herePlace = null;
  }

  /// Returns the address for a given geolocation (latitude & longitude).
  ///
  /// Only works on mobile platforms with their local APIs.
  Future<geocode.Placemark?> getAddress(LatLng? location) async {
    if (location == null) {
      return null;
    }
    double lat = location.latitude;
    double lng = location.longitude;

    try {
      if (geocode.GeocodingPlatform.instance != null) {
        List<geocode.Placemark> placemarks =
            await geocode.placemarkFromCoordinates(lat, lng);
        return placemarks.first;
      }
    } on MissingPluginException {
      return null;
    } on PlatformException {
      return null;
    }
    return null;
  }
}
