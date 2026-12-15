import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:macless_haystack/accessory/accessory_icon.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/accessory/accessory_registry.dart';
import 'package:macless_haystack/location/location_model.dart';
import 'package:macless_haystack/preferences/user_preferences_model.dart';
import 'package:macless_haystack/theme/app_theme.dart';
import 'package:macless_haystack/theme/motion.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

const _darkMapMatrix = <double>[
  // invert + 180° hue rotation (keeps water blue, parks green), dimmed to 85 %
  0.488, -1.216, -0.122, 0, 217,
  -0.362, -0.366, -0.122, 0, 217,
  -0.362, -1.216, 0.728, 0, 217,
  0, 0, 0, 1, 0,
];

/// If the map has night colours: chosen with the button on the map, otherwise
/// like the app.
bool isMapDark(BuildContext context) =>
    context.select<UserPreferences, bool?>((p) => p.darkMap) ??
    Theme.of(context).brightness == Brightness.dark;

/// Colour where no map tile is loaded yet.
Color mapBackground(BuildContext context) =>
    isMapDark(context) ? AppColors.groupedDark : AppColors.groupedLight;

/// Keeps the icons of the status bar legible on the map.
SystemUiOverlayStyle mapOverlayStyle(BuildContext context) =>
    isMapDark(context) ? SystemUiOverlayStyle.light : SystemUiOverlayStyle.dark;

/// OpenStreetMap tiles, darkened for the night colours.
class AppTileLayer extends StatefulWidget {
  const AppTileLayer({super.key});

  @override
  State<AppTileLayer> createState() => _AppTileLayerState();
}

class _AppTileLayerState extends State<AppTileLayer> {
  // Kept for all rebuilds; the TileLayer disposes it
  final _tileProvider = NetworkTileProvider();

  /// [_darkMapMatrix], or on the way to it from the original colours at [t] 0.
  static List<double> _matrixAt(double t) => [
        for (var i = 0; i < 20; i++)
          (i % 6 == 0 ? 1.0 : 0.0) * (1 - t) + _darkMapMatrix[i] * t,
      ];

  @override
  Widget build(BuildContext context) {
    // Cross-fades between day and night instead of a sudden change of brightness
    return TweenAnimationBuilder<double>(
      tween: Tween(end: isMapDark(context) ? 1 : 0),
      duration: const Duration(milliseconds: 300),
      curve: Curves.easeInOut,
      builder: (context, t, _) {
        final filter = ColorFilter.matrix(_matrixAt(t));
        return TileLayer(
          tileProvider: _tileProvider,
          urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
          userAgentPackageName: 'de.supaeasy.findmyhaystack',
          tileBuilder: t == 0
              ? null
              : (context, child, tile) =>
                  ColorFiltered(colorFilter: filter, child: child),
        );
      },
    );
  }
}

const osmCopyrightUrl = 'https://www.openstreetmap.org/copyright';

/// Credits OpenStreetMap once per app start. As its attribution guidelines
/// allow, the note goes away after five seconds or when the map is touched;
/// after that the settings name the source under "About".
class MapAttribution extends StatefulWidget {
  const MapAttribution({super.key});

  @override
  State<MapAttribution> createState() => _MapAttributionState();
}

class _MapAttributionState extends State<MapAttribution> {
  static const _touches = {
    MapEventSource.tap,
    MapEventSource.longPress,
    MapEventSource.doubleTap,
    MapEventSource.dragStart,
    MapEventSource.multiFingerGestureStart,
    MapEventSource.scrollWheel,
  };
  static bool _credited = false;

  bool _visible = !_credited;
  Timer? _timer;
  StreamSubscription<MapEvent>? _events;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_visible || _timer != null) return;
    _timer = Timer(const Duration(seconds: 5), _hide);
    _events = MapController.of(context).mapEventStream.listen((event) {
      if (_touches.contains(event.source)) _hide();
    });
  }

  void _hide() {
    _credited = true;
    if (mounted && _visible) setState(() => _visible = false);
  }

  @override
  void dispose() {
    _timer?.cancel();
    _events?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Align(
        alignment: Alignment.topLeft,
        child: Padding(
          padding: EdgeInsets.only(
              left: Space.m, top: MediaQuery.paddingOf(context).top + Space.s),
          child: IgnorePointer(
            ignoring: !_visible,
            child: AnimatedOpacity(
              opacity: _visible ? 1 : 0,
              duration: const Duration(milliseconds: 400),
              child: GestureDetector(
                onTap: () => launchUrl(Uri.parse(osmCopyrightUrl),
                    mode: LaunchMode.externalApplication),
                child: GlassSurface(
                  borderRadius: BorderRadius.circular(Radii.s),
                  padding: const EdgeInsets.symmetric(
                      horizontal: Space.s + 2, vertical: Space.xs + 1),
                  child: Text('© OpenStreetMap contributors',
                      style: Theme.of(context).textTheme.bodySmall),
                ),
              ),
            ),
          ),
        ),
      );
}

const mapInteraction = InteractionOptions(
    enableMultiFingerGestureRace: true,
    flags: InteractiveFlag.pinchZoom |
        InteractiveFlag.drag |
        InteractiveFlag.doubleTapZoom |
        InteractiveFlag.scrollWheelZoom |
        InteractiveFlag.flingAnimation |
        InteractiveFlag.pinchMove);

/// The blue dot of the user's own position.
Marker hereMarker(LatLng here) => Marker(
      width: 22,
      height: 22,
      point: here,
      child: Container(
        decoration: BoxDecoration(
          color: AppColors.accent,
          shape: BoxShape.circle,
          border: Border.all(color: Colors.white, width: 3),
          boxShadow: [
            BoxShadow(
                color: AppColors.accent.withValues(alpha: 0.35),
                blurRadius: 10,
                spreadRadius: 4),
          ],
        ),
      ),
    );

class AccessoryMap extends StatelessWidget {
  final MapController mapController;
  final Accessory? selected;

  /// Show the positions from this network only; null for the newest of both.
  final String? network;
  final ValueChanged<Accessory>? onAccessoryTap;
  final VoidCallback? onMapTap;
  final VoidCallback? onMapReady;

  /// Displays a map with all active accessories at their latest position.
  const AccessoryMap({
    super.key,
    required this.mapController,
    this.selected,
    this.network,
    this.onAccessoryTap,
    this.onMapTap,
    this.onMapReady,
  });

  @override
  Widget build(BuildContext context) {
    return Consumer2<AccessoryRegistry, LocationModel>(builder:
        (BuildContext context, AccessoryRegistry accessoryRegistry,
            LocationModel locationModel, Widget? child) {
      final visible = accessoryRegistry.accessories
          .where((a) => a.isActive && a.fixFor(network) != null)
          .toList();
      // Draw the selected accessory last so it is on top
      if (selected != null && visible.remove(selected)) visible.add(selected!);

      return FlutterMap(
        mapController: mapController,
        options: MapOptions(
          initialCenter: locationModel.here ?? const LatLng(47.3769, 8.5417),
          maxZoom: 18.0,
          minZoom: 2.0,
          initialZoom: 13.0,
          backgroundColor: mapBackground(context),
          interactionOptions: mapInteraction,
          onTap: (_, __) => onMapTap?.call(),
          onMapReady: onMapReady,
        ),
        children: [
          const AppTileLayer(),
          if (locationModel.here != null)
            MarkerLayer(markers: [hereMarker(locationModel.here!)]),
          MarkerLayer(
            markers: visible.map((accessory) {
              final isSelected = accessory == selected;
              return Marker(
                key: ValueKey(accessory),
                width: 64,
                height: 64,
                point: accessory.fixFor(network)!.location,
                child: Center(
                  child: Pressable(
                    onTap: () => onAccessoryTap?.call(accessory),
                    pressedScale: 0.92,
                    semanticLabel: accessory.name,
                    child: AnimatedScale(
                      // Grows on selection; scaled down so it stays sharp
                      scale: isSelected ? 1 : 20 / 26,
                      duration: reduceMotion(context)
                          ? Duration.zero
                          : const Duration(milliseconds: 220),
                      curve: Curves.easeOutCubic,
                      child: AccessoryIcon(
                        icon: accessory.icon,
                        color: accessory.color,
                        size: 26,
                        onMap: true,
                      ),
                    ),
                  ),
                ),
              );
            }).toList(),
          ),
          const MapAttribution(),
        ],
      );
    });
  }
}
