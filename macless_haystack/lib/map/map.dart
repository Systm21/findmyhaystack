import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:macless_haystack/accessory/accessory_icon.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/accessory/accessory_registry.dart';
import 'package:macless_haystack/location/location_model.dart';
import 'package:macless_haystack/theme/app_theme.dart';
import 'package:provider/provider.dart';

const _darkMapMatrix = <double>[
  // invert + 180° hue rotation (keeps water blue, parks green), dimmed to 85 %
  0.488, -1.216, -0.122, 0, 217,
  -0.362, -0.366, -0.122, 0, 217,
  -0.362, -1.216, 0.728, 0, 217,
  0, 0, 0, 1, 0,
];

/// OpenStreetMap tiles, darkened in dark mode.
class AppTileLayer extends StatelessWidget {
  const AppTileLayer({super.key});

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return TileLayer(
      tileProvider: NetworkTileProvider(),
      urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      userAgentPackageName: 'de.supaeasy.findmyhaystack',
      tileBuilder: isDark
          ? (context, child, tile) => ColorFiltered(
                colorFilter: const ColorFilter.matrix(_darkMapMatrix),
                child: child,
              )
          : null,
    );
  }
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
          backgroundColor: Theme.of(context).scaffoldBackgroundColor,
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
              final size = isSelected ? 26.0 : 20.0;
              return Marker(
                width: 64,
                height: 64,
                point: accessory.fixFor(network)!.location,
                child: GestureDetector(
                  onTap: () => onAccessoryTap?.call(accessory),
                  child: Center(
                    child: AccessoryIcon(
                      icon: accessory.icon,
                      color: accessory.color,
                      size: size,
                      onMap: true,
                    ),
                  ),
                ),
              );
            }).toList(),
          ),
          const SimpleAttributionWidget(
            source: Text('OpenStreetMap'),
            alignment: Alignment.topLeft,
          ),
        ],
      );
    });
  }
}
