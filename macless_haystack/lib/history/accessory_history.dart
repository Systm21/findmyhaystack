import 'dart:math';

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:intl/intl.dart';
import 'package:latlong2/latlong.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/map/map.dart';
import 'package:macless_haystack/map/map_flight.dart';
import 'package:macless_haystack/theme/app_theme.dart';
import 'package:macless_haystack/theme/motion.dart';
import 'package:macless_haystack/theme/network_filter.dart';

class AccessoryHistory extends StatefulWidget {
  final Accessory accessory;

  /// The network to start with; null for both together.
  final String? network;

  /// Full screen map with the previous locations of [accessory],
  /// connected chronologically.
  const AccessoryHistory({super.key, required this.accessory, this.network});

  @override
  State<StatefulWidget> createState() => _AccessoryHistoryState();
}

class _AccessoryHistoryState extends State<AccessoryHistory>
    with SingleTickerProviderStateMixin {
  final MapController _mapController = MapController();
  late final MapFlight _flight = MapFlight(_mapController, this);

  @override
  void dispose() {
    _flight.dispose();
    super.dispose();
  }

  static const _dayOptions = [1, 2, 3, 7, 14, historyDays];
  int numberOfDays = 7;
  bool showLine = true;
  bool showPoints = true;
  late String? network = widget.network;
  HistoryEntry? selected;

  @override
  void initState() {
    super.initState();
    // A week, or more if there is nothing in it
    final history = widget.accessory.historyFor(network);
    if (history.isEmpty) return;
    final age = DateTime.now().difference(history.last.end).inDays + 1;
    numberOfDays = _dayOptions.firstWhere((d) => d >= max(age, 7), orElse: () => historyDays);
  }

  List<HistoryEntry> get _entries {
    final cutoff = DateTime.now().subtract(Duration(days: numberOfDays));
    return widget.accessory
        .historyFor(network)
        .where((e) => e.end.isAfter(cutoff))
        .toList();
  }

  void _show({int? days, required String? from}) {
    setState(() {
      numberOfDays = days ?? numberOfDays;
      network = from;
      selected = null;
    });
    WidgetsBinding.instance.addPostFrameCallback((_) => _fit());
  }

  void _fit({bool animate = true}) {
    final entries = _entries;
    if (entries.isEmpty) return;
    if (entries.length == 1) {
      _flight.to(entries.first.location, 16, animate: animate && !reduceMotion(context));
      return;
    }
    final target = CameraFit.bounds(
      bounds: LatLngBounds.fromPoints(entries.map((e) => e.location).toList()),
      padding: const EdgeInsets.fromLTRB(48, 140, 48, 200),
      maxZoom: 17,
    ).fit(_mapController.camera);
    _flight.to(target.center, target.zoom, animate: animate && !reduceMotion(context));
  }

  double _pointSize(HistoryEntry entry) {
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
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: mapOverlayStyle(context),
      child: Scaffold(
        extendBodyBehindAppBar: true,
        body: Stack(
          children: [
            Listener(
              onPointerDown: (_) => _flight.stop(),
              child: FlutterMap(
                mapController: _mapController,
                options: MapOptions(
                  backgroundColor: mapBackground(context),
                  initialCenter: const LatLng(51.1657, 10.4515),
                  initialZoom: 13,
                  minZoom: 2,
                  maxZoom: 18,
                  interactionOptions: mapInteraction,
                  onMapReady: () => WidgetsBinding.instance.addPostFrameCallback((_) => _fit(animate: false)),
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
                            width: 44,
                            height: 44,
                            child: Semantics(
                              button: true,
                              label: DateFormat.MMMd().add_Hm().format(entries[i].start),
                              child: GestureDetector(
                                behavior: HitTestBehavior.opaque,
                                onTap: () {
                                  HapticFeedback.selectionClick();
                                  setState(() => selected = entries[i]);
                                },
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
                          ),
                      ],
                    ),
                ],
              ),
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
                    child: Column(mainAxisSize: MainAxisSize.min, children: [
                      if (widget.accessory.hasApple && widget.accessory.hasGoogle) ...[
                        NetworkFilter(network: network, onChanged: (n) => _show(from: n)),
                        const SizedBox(height: Space.s),
                      ],
                      SizedBox(
                        width: double.infinity,
                        child: CupertinoSlidingSegmentedControl<int>(
                          groupValue: numberOfDays,
                          children: {
                            for (final d in _dayOptions)
                              d: Padding(
                                padding: const EdgeInsets.symmetric(vertical: Space.s),
                                child: Text(d == 1 ? '24 h' : '$d d',
                                    maxLines: 1,
                                    style: theme.textTheme.titleSmall?.copyWith(fontSize: 14)),
                              ),
                          },
                          onValueChanged: (d) => _show(days: d, from: network),
                        ),
                      ),
                    ]),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _EntryCard extends StatelessWidget {
  final HistoryEntry entry;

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
          for (final network in const ['apple', 'google'])
            if (entry.networks.contains(network))
              Padding(
                padding: const EdgeInsets.only(left: Space.xs),
                child: NetworkBadge(network: network),
              ),
        ],
      ),
    );
  }
}
