import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:intl/intl.dart';
import 'package:latlong2/latlong.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/map/map.dart';
import 'package:macless_haystack/theme/app_theme.dart';
import 'package:macless_haystack/theme/motion.dart';

class AccessoryHistory extends StatefulWidget {
  final Accessory accessory;

  /// Full screen map with the previous locations of [accessory],
  /// connected chronologically.
  const AccessoryHistory({super.key, required this.accessory});

  @override
  State<StatefulWidget> createState() => _AccessoryHistoryState();
}

class _AccessoryHistoryState extends State<AccessoryHistory> {
  final MapController _mapController = MapController();

  static const _dayOptions = [1, 2, 3, 7, 14, 30];
  int numberOfDays = 7;
  bool showLine = true;
  bool showPoints = true;
  Pair<dynamic, dynamic>? selected;

  @override
  void initState() {
    super.initState();
    final latest = widget.accessory.latestHistoryEntry();
    final age = DateTime.now().difference(latest).inDays + 1;
    numberOfDays = _dayOptions.firstWhere((d) => d >= min(age, 7), orElse: () => 30);
  }

  List<Pair<dynamic, dynamic>> get _entries {
    final cutoff = DateTime.now().subtract(Duration(days: numberOfDays));
    return widget.accessory
        .getSortedLocationHistory()
        .where((e) => e.end.isAfter(cutoff))
        .toList();
  }

  void _fit() {
    final entries = _entries;
    if (entries.isEmpty) return;
    if (entries.length == 1) {
      _mapController.move(entries.first.location, 16);
      return;
    }
    _mapController.fitCamera(CameraFit.bounds(
      bounds: LatLngBounds.fromPoints(entries.map((e) => e.location).toList()),
      padding: const EdgeInsets.fromLTRB(48, 140, 48, 200),
      maxZoom: 17,
    ));
  }

  double _pointSize(Pair<dynamic, dynamic> entry) {
    // Longer stays get bigger dots: one step every 6 hours, max. 4 steps.
    final steps = min((entry.end.difference(entry.start).inHours / 6).floor() + 1, 4);
    return 10.0 + steps * 4;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final entries = _entries;
    final color = widget.accessory.color;

    final polylines = <Polyline>[];
    if (showLine && entries.length > 1) {
      // Older segments fade out, recent ones are solid.
      for (var i = 0; i < entries.length - 1; i++) {
        final t = (i + 1) / (entries.length - 1);
        polylines.add(Polyline(
          points: [entries[i].location, entries[i + 1].location],
          strokeWidth: 4,
          color: color.withValues(alpha: 0.25 + 0.75 * t),
        ));
      }
    }

    final padding = MediaQuery.paddingOf(context);
    return Scaffold(
      extendBodyBehindAppBar: true,
      body: Stack(
        children: [
          FlutterMap(
            mapController: _mapController,
            options: MapOptions(
              backgroundColor: theme.colorScheme.surface,
              initialCenter: const LatLng(51.1657, 10.4515),
              initialZoom: 13,
              minZoom: 2,
              maxZoom: 18,
              interactionOptions: mapInteraction,
              onMapReady: () => WidgetsBinding.instance.addPostFrameCallback((_) => _fit()),
              onTap: (_, __) => setState(() => selected = null),
            ),
            children: [
              const AppTileLayer(),
              PolylineLayer(polylines: polylines),
              if (showPoints)
                MarkerLayer(
                  markers: [
                    for (var i = 0; i < entries.length; i++)
                      Marker(
                        point: entries[i].location,
                        width: 36,
                        height: 36,
                        child: GestureDetector(
                          onTap: () => setState(() => selected = entries[i]),
                          child: Center(
                            child: AnimatedContainer(
                              duration: reduceMotion(context)
                                  ? Duration.zero
                                  : const Duration(milliseconds: 180),
                              width: _pointSize(entries[i]) * (entries[i] == selected ? 1.4 : 1),
                              height: _pointSize(entries[i]) * (entries[i] == selected ? 1.4 : 1),
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                color: i == entries.length - 1 || entries[i] == selected
                                    ? color
                                    : color.withValues(alpha: 0.55),
                                border: Border.all(color: Colors.white, width: 2),
                                boxShadow: const [
                                  BoxShadow(color: Colors.black26, blurRadius: 4)
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              const SimpleAttributionWidget(
                source: Text('OpenStreetMap contributors'),
                alignment: Alignment.bottomLeft,
              ),
            ],
          ),
          // Top bar: back, title, layers.
          Positioned(
            top: padding.top + Space.s,
            left: Space.l,
            right: Space.l,
            child: Row(
              children: [
                GlassIconButton(
                  icon: Icons.arrow_back_ios_new,
                  tooltip: 'Back',
                  onPressed: () => Navigator.pop(context),
                ),
                const SizedBox(width: Space.s),
                Expanded(
                  child: GlassSurface(
                    borderRadius: BorderRadius.circular(22),
                    padding: const EdgeInsets.symmetric(horizontal: Space.l, vertical: Space.s),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(widget.accessory.name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: theme.textTheme.titleSmall),
                        Text(
                          entries.isEmpty
                              ? 'No locations in this period'
                              : '${entries.length} locations',
                          style: theme.textTheme.bodySmall
                              ?.copyWith(color: secondaryLabel(context)),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: Space.s),
                GlassIconButton(
                  icon: Icons.timeline,
                  tooltip: showLine ? 'Hide route' : 'Show route',
                  onPressed: () => setState(() => showLine = !showLine),
                  child: Icon(Icons.timeline,
                      size: 21,
                      color: showLine ? AppColors.accent : secondaryLabel(context)),
                ),
                const SizedBox(width: Space.s),
                GlassIconButton(
                  icon: Icons.scatter_plot_outlined,
                  tooltip: showPoints ? 'Hide points' : 'Show points',
                  onPressed: () => setState(() {
                    showPoints = !showPoints;
                    selected = null;
                  }),
                  child: Icon(Icons.scatter_plot_outlined,
                      size: 21,
                      color: showPoints ? AppColors.accent : secondaryLabel(context)),
                ),
              ],
            ),
          ),
          // Bottom: selected entry and period picker.
          Positioned(
            left: Space.l,
            right: Space.l,
            bottom: padding.bottom + Space.l,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                AnimatedSwitcher(
                  duration: reduceMotion(context)
                      ? Duration.zero
                      : const Duration(milliseconds: 200),
                  child: selected == null
                      ? const SizedBox.shrink()
                      : Padding(
                          key: ValueKey(selected),
                          padding: const EdgeInsets.only(bottom: Space.s),
                          child: _EntryCard(entry: selected!),
                        ),
                ),
                GlassSurface(
                  thick: true,
                  padding: const EdgeInsets.all(Space.s),
                  child: SegmentedButton<int>(
                    showSelectedIcon: false,
                    segments: [
                      for (final d in _dayOptions)
                        ButtonSegment(value: d, label: Text(d == 1 ? '24 h' : '$d d')),
                    ],
                    selected: {numberOfDays},
                    onSelectionChanged: (value) {
                      setState(() {
                        numberOfDays = value.first;
                        selected = null;
                      });
                      WidgetsBinding.instance.addPostFrameCallback((_) => _fit());
                    },
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _EntryCard extends StatelessWidget {
  final Pair<dynamic, dynamic> entry;

  const _EntryCard({required this.entry});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final fmt = DateFormat.MMMd().add_Hm();
    final same = entry.end.difference(entry.start).inMinutes < 1;
    return GlassSurface(
      thick: true,
      padding: const EdgeInsets.all(Space.l),
      child: Row(
        children: [
          const Icon(Icons.schedule, size: 20),
          const SizedBox(width: Space.m),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  same
                      ? fmt.format(entry.start)
                      : '${fmt.format(entry.start)} – ${fmt.format(entry.end)}',
                  style: theme.textTheme.titleSmall,
                ),
                Text(
                  '${entry.location.latitude.toStringAsFixed(5)}, '
                  '${entry.location.longitude.toStringAsFixed(5)}',
                  style: theme.textTheme.bodySmall?.copyWith(color: secondaryLabel(context)),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
