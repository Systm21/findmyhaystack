import 'package:flutter/physics.dart';
import 'package:flutter/scheduler.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../theme/motion.dart';

/// Moves a map with critically damped springs. A new target takes over the
/// current position and speed, so the map never jerks; [stop] hands it over to
/// the finger at once.
class MapFlight {
  final MapController map;
  late final Ticker _ticker;

  // Latitude, longitude and zoom move independently of each other
  List<SpringSimulation> _springs = const [];
  double _time = 0;

  MapFlight(this.map, TickerProvider vsync) {
    _ticker = vsync.createTicker(_onTick);
  }

  void to(LatLng center, double zoom, {bool animate = true}) {
    final speed = [
      for (var i = 0; i < 3; i++) _ticker.isActive ? _springs[i].dx(_time) : 0.0
    ];
    stop();
    if (!animate) {
      map.move(center, zoom);
      return;
    }
    final camera = map.camera;
    SpringSimulation toward(double from, double to, double velocity, double tolerance) =>
        SpringSimulation(spring(response: 0.6), from, to, velocity,
            tolerance: Tolerance(distance: tolerance, velocity: tolerance));
    _springs = [
      toward(camera.center.latitude, center.latitude, speed[0], 1e-7),
      toward(camera.center.longitude, center.longitude, speed[1], 1e-7),
      toward(camera.zoom, zoom, speed[2], 1e-4),
    ];
    _time = 0;
    _ticker.start();
  }

  void _onTick(Duration elapsed) {
    _time = elapsed.inMicroseconds / Duration.microsecondsPerSecond;
    final [latitude, longitude, zoom] = [for (final s in _springs) s.x(_time)];
    map.move(LatLng(latitude, longitude), zoom);
    if (_springs.every((s) => s.isDone(_time))) stop();
  }

  void stop() {
    if (_ticker.isActive) _ticker.stop();
  }

  void dispose() => _ticker.dispose();
}
