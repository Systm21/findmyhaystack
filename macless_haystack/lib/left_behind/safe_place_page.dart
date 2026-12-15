import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_registry.dart';
import '../location/location_model.dart';
import '../map/map.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import 'left_behind.dart';

/// What the user did on the [SafePlacePage]; no place means it was deleted.
class SafePlaceResult {
  final SafePlace? place;

  const SafePlaceResult(this.place);
}

/// Chooses a place by moving the map under a fixed circle.
class SafePlacePage extends StatefulWidget {
  final SafePlace? place;

  const SafePlacePage({super.key, this.place});

  @override
  State<SafePlacePage> createState() => _SafePlacePageState();
}

class _SafePlacePageState extends State<SafePlacePage> {
  final _map = MapController();
  late final _name = TextEditingController(text: widget.place?.name ?? '');
  late double _radius = widget.place?.radius ?? SafePlace.defaultRadius;
  late LatLng _center = widget.place?.location ?? _likelyPlace() ?? const LatLng(47.3769, 8.5417);

  /// Where the phone is, or else where a tag was seen last.
  LatLng? _likelyPlace() =>
      context.read<LocationModel>().here ??
      context.read<AccessoryRegistry>().accessories.map((a) => a.lastLocation).nonNulls.firstOrNull;

  @override
  void initState() {
    super.initState();
    if (widget.place == null && context.read<LocationModel>().here == null) _findMe();
  }

  Future<void> _findMe() async {
    final location = context.read<LocationModel>();
    await location.requestLocationUpdates();
    if (mounted && location.here != null) _map.move(location.here!, _map.camera.zoom);
  }

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  void _save() {
    final name = _name.text.trim();
    Navigator.pop(context,
        SafePlaceResult(SafePlace(name.isEmpty ? 'Place' : name, _center, radius: _radius)));
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final here = context.watch<LocationModel>().here;
    return Scaffold(
      resizeToAvoidBottomInset: true,
      appBar: AppBar(
        title: Text(widget.place == null ? 'Add place' : 'Edit place'),
        actions: [
          if (widget.place != null)
            IconButton(
              tooltip: 'Delete place',
              icon: const Icon(Icons.delete_outline, color: AppColors.danger),
              onPressed: () => Navigator.pop(context, const SafePlaceResult(null)),
            ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: Stack(
              children: [
                FlutterMap(
                  mapController: _map,
                  options: MapOptions(
                    initialCenter: _center,
                    initialZoom: 16,
                    minZoom: 3,
                    maxZoom: 18,
                    backgroundColor: mapBackground(context),
                    interactionOptions: mapInteraction,
                    onPositionChanged: (camera, _) => setState(() => _center = camera.center),
                  ),
                  children: [
                    const AppTileLayer(),
                    CircleLayer(circles: [
                      CircleMarker(
                        point: _center,
                        radius: _radius,
                        useRadiusInMeter: true,
                        color: AppColors.accent.withValues(alpha: 0.18),
                        borderColor: AppColors.accent,
                        borderStrokeWidth: 2,
                      ),
                    ]),
                    if (here != null) MarkerLayer(markers: [hereMarker(here)]),
                  ],
                ),
                const IgnorePointer(
                  child: Center(child: Icon(Icons.add, color: AppColors.accent, size: 28)),
                ),
                Positioned(
                  right: Space.m,
                  top: Space.m,
                  child: GlassIconButton(
                    icon: Icons.my_location,
                    tooltip: 'Where I am',
                    onPressed: _findMe,
                  ),
                ),
              ],
            ),
          ),
          Padding(
            padding: EdgeInsets.fromLTRB(
                Space.l, Space.l, Space.l, Space.l + MediaQuery.paddingOf(context).bottom),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextField(
                  controller: _name,
                  textCapitalization: TextCapitalization.sentences,
                  maxLength: 30,
                  decoration: InputDecoration(
                      hintText: 'Name, e.g. Home',
                      counterText: '',
                      fillColor: theme.colorScheme.surface),
                ),
                const SizedBox(height: Space.m),
                Row(children: [
                  Text('Within ${_radius.round()} m', style: theme.textTheme.bodyMedium),
                  Expanded(
                    child: Slider(
                      value: _radius,
                      min: 50,
                      max: 500,
                      divisions: 9,
                      label: '${_radius.round()} m',
                      onChanged: (value) => setState(() => _radius = value),
                    ),
                  ),
                ]),
                const SizedBox(height: Space.s),
                FilledButton(onPressed: _save, child: const Text('Save place')),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
