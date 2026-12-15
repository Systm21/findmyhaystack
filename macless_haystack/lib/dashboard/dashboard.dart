import 'package:flutter/material.dart';
import 'package:flutter/physics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_settings_screens/flutter_settings_screens.dart';
import 'package:geocoding/geocoding.dart';
import 'package:latlong2/latlong.dart';
import 'package:logger/logger.dart';
import 'package:maps_launcher/maps_launcher.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_detail.dart';
import '../accessory/accessory_icon.dart';
import '../accessory/accessory_list_item.dart';
import '../accessory/accessory_model.dart';
import '../accessory/accessory_registry.dart';
import '../history/accessory_history.dart';
import '../item_management/new_item_action.dart';
import '../location/location_model.dart';
import '../map/map.dart';
import '../preferences/preferences_page.dart';
import '../preferences/user_preferences_model.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import '../theme/network_filter.dart';
import '../util/format.dart';

class Dashboard extends StatefulWidget {
  /// The home screen: a full screen map with a draggable sheet on top that
  /// lists all tags or shows the selected one.
  const Dashboard({super.key});

  @override
  State<StatefulWidget> createState() => _DashboardState();
}

class _DashboardState extends State<Dashboard> with TickerProviderStateMixin {
  static const _sheetMin = 0.14;
  static const _sheetMid = 0.42;
  static const _sheetMax = 0.92;

  final MapController _mapController = MapController();
  final DraggableScrollableController _sheet = DraggableScrollableController();
  late final AnimationController _camera =
      AnimationController.unbounded(vsync: this)..addListener(_onCameraTick);
  LatLng? _camFrom, _camTo;
  double _zoomFrom = 0, _zoomTo = 0;

  Accessory? _selected;

  /// Whose locations are shown: 'apple', 'google' or both together (null).
  String? _network;
  bool _refreshing = false;
  bool _mapReady = false;
  bool _initialFitDone = false;

  final logger = Logger(printer: PrettyPrinter());

  @override
  void initState() {
    super.initState();
    var userPreferences = Provider.of<UserPreferences>(context, listen: false);
    var locationModel = Provider.of<LocationModel>(context, listen: false);
    var locationPreferenceKnown = userPreferences.locationPreferenceKnown ?? false;
    var locationAccessWanted = userPreferences.locationAccessWanted ?? false;
    if (!locationPreferenceKnown || locationAccessWanted) {
      locationModel.requestLocationUpdates();
    }
    if (Settings.getValue<bool>(fetchLocationOnStartupKey, defaultValue: true)!) {
      loadLocationUpdates(null);
    }
  }

  @override
  void dispose() {
    _camera.dispose();
    _sheet.dispose();
    super.dispose();
  }

  // ---------------------------------------------------------------- camera

  double get _sheetPixels {
    final height = MediaQuery.sizeOf(context).height;
    final extent = _sheet.isAttached ? _sheet.size : _sheetMid;
    return height * extent;
  }

  void _onCameraTick() {
    if (_camFrom == null || _camTo == null) return;
    final t = _camera.value;
    _mapController.move(
      LatLng(
        _camFrom!.latitude + (_camTo!.latitude - _camFrom!.latitude) * t,
        _camFrom!.longitude + (_camTo!.longitude - _camFrom!.longitude) * t,
      ),
      _zoomFrom + (_zoomTo - _zoomFrom) * t,
    );
  }

  /// Moves the camera with a critically damped spring, starting from where
  /// the map is right now. A touch on the map stops it immediately.
  void _flyTo(CameraFit fit) {
    if (!_mapReady) return;
    final target = fit.fit(_mapController.camera);
    if (reduceMotion(context)) {
      _mapController.move(target.center, target.zoom);
      return;
    }
    _camFrom = _mapController.camera.center;
    _zoomFrom = _mapController.camera.zoom;
    _camTo = target.center;
    _zoomTo = target.zoom;
    _camera.stop();
    _camera.value = 0;
    _camera.animateWith(
        SpringSimulation(spring(damping: 1.0, response: 0.6), 0, 1, 0));
  }

  EdgeInsets get _mapPadding => EdgeInsets.fromLTRB(
      48, MediaQuery.paddingOf(context).top + 48, 72, _sheetPixels + 32);

  void _fitAll() {
    final accessories = Provider.of<AccessoryRegistry>(context, listen: false)
        .accessories
        .where((a) => a.isActive)
        .map((a) => a.fixFor(_network)?.location)
        .nonNulls
        .toList();
    final here = Provider.of<LocationModel>(context, listen: false).here;
    final points = [...accessories, if (here != null) here];
    if (points.isEmpty) return;
    _flyTo(CameraFit.coordinates(
        coordinates: points, padding: _mapPadding, maxZoom: 16));
  }

  void _select(Accessory accessory) {
    HapticFeedback.selectionClick();
    setState(() => _selected = accessory);
    if (_sheet.isAttached && _sheet.size < _sheetMid - 0.01) {
      _sheet.animateTo(_sheetMid,
          duration: const Duration(milliseconds: 350), curve: Curves.easeOutCubic);
    }
    _showOnMap(accessory);
  }

  void _showOnMap(Accessory accessory) {
    final fix = accessory.fixFor(_network);
    if (fix == null || !accessory.isActive) return;
    _flyTo(CameraFit.coordinates(
        coordinates: [fix.location],
        padding: EdgeInsets.fromLTRB(
            48, 96, 48, MediaQuery.sizeOf(context).height * _sheetMid + 24),
        maxZoom: 16));
  }

  void _setNetwork(String? network) {
    setState(() => _network = network);
    _selected != null ? _showOnMap(_selected!) : _fitAll();
  }

  void _deselect() {
    if (_selected != null) setState(() => _selected = null);
  }

  // ---------------------------------------------------------------- data

  /// Fetch location updates for all accessories or only one.
  Future<void> loadLocationUpdates(Accessory? accessory) async {
    var accessoryRegistry = Provider.of<AccessoryRegistry>(context, listen: false);
    var inactive = 0;
    Iterable<Accessory> accessories;
    if (accessory == null) {
      accessories = accessoryRegistry.accessories;
      inactive = accessories.where((a) => !a.isActive).length;
    } else {
      accessories = [accessory];
    }
    setState(() => _refreshing = true);
    try {
      var count = await accessoryRegistry
          .loadLocationReports(accessories.where((a) => a.isActive));
      if (!mounted) return;
      if (!_initialFitDone && _selected == null) {
        _initialFitDone = true;
        _fitAll();
      }
      if (accessories.isNotEmpty) {
        final warnings = accessoryRegistry.lastWarnings;
        _toast(
          '${count == 1 ? '1 location' : '$count locations'} received'
          '${inactive > 0 ? ' · $inactive paused' : ''}'
          '${warnings.isNotEmpty ? '\n${warnings.join('\n')}' : ''}',
          warning: warnings.isNotEmpty,
        );
      }
    } catch (e, stacktrace) {
      logger.e('Error on fetching', error: e, stackTrace: stacktrace);
      if (mounted) {
        _toast('Could not load locations. ${e.toString().replaceFirst('Exception: ', '')}',
            error: true);
      }
    } finally {
      if (mounted) setState(() => _refreshing = false);
    }
  }

  void _toast(String text, {bool error = false, bool warning = false}) {
    final messenger = ScaffoldMessenger.of(context);
    messenger.hideCurrentSnackBar();
    messenger.showSnackBar(SnackBar(
      content: Row(children: [
        Icon(
          error
              ? Icons.error_outline
              : warning
                  ? Icons.warning_amber_rounded
                  : Icons.check_circle_outline,
          color: error
              ? AppColors.danger
              : warning
                  ? AppColors.warning
                  : AppColors.success,
          size: 20,
        ),
        const SizedBox(width: Space.m),
        Expanded(child: Text(text)),
      ]),
      duration: Duration(seconds: error || warning ? 6 : 3),
    ));
  }

  // ---------------------------------------------------------------- UI

  @override
  Widget build(BuildContext context) {
    final topInset = MediaQuery.paddingOf(context).top;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: Theme.of(context).brightness == Brightness.dark
          ? SystemUiOverlayStyle.light
          : SystemUiOverlayStyle.dark,
      child: Scaffold(
        resizeToAvoidBottomInset: false,
        body: Stack(
          children: [
            Positioned.fill(
              child: Listener(
                onPointerDown: (_) => _camera.stop(),
                child: AccessoryMap(
                  mapController: _mapController,
                  selected: _selected,
                  network: _network,
                  onAccessoryTap: _select,
                  onMapTap: _deselect,
                  onMapReady: () {
                    _mapReady = true;
                    WidgetsBinding.instance.addPostFrameCallback((_) => _fitAll());
                  },
                ),
              ),
            ),
            Positioned(
              top: topInset + Space.s,
              right: Space.m,
              child: Column(children: [
                GlassIconButton(
                  icon: Icons.settings_outlined,
                  tooltip: 'Settings',
                  onPressed: () => Navigator.push(context,
                      MaterialPageRoute(builder: (_) => const PreferencesPage())),
                ),
                const SizedBox(height: Space.s),
                GlassIconButton(
                  icon: Icons.refresh,
                  tooltip: 'Refresh all',
                  onPressed: _refreshing ? null : () => loadLocationUpdates(null),
                  child: _refreshing
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2))
                      : null,
                ),
                const SizedBox(height: Space.s),
                GlassIconButton(
                  icon: Icons.near_me_outlined,
                  tooltip: 'Show all',
                  onPressed: () {
                    _deselect();
                    _fitAll();
                  },
                ),
              ]),
            ),
            DraggableScrollableSheet(
              controller: _sheet,
              initialChildSize: _sheetMid,
              minChildSize: _sheetMin,
              maxChildSize: _sheetMax,
              snap: true,
              snapSizes: const [_sheetMid],
              snapAnimationDuration: const Duration(milliseconds: 280),
              builder: (context, scrollController) => GlassSurface(
                thick: true,
                borderRadius:
                    const BorderRadius.vertical(top: Radius.circular(Radii.sheet)),
                child: _SheetContent(
                  scrollController: scrollController,
                  selected: _selected,
                  network: _network,
                  onNetwork: _setNetwork,
                  refreshing: _refreshing,
                  onSelect: _select,
                  onClose: _deselect,
                  onRefresh: loadLocationUpdates,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SheetContent extends StatelessWidget {
  final ScrollController scrollController;
  final Accessory? selected;
  final String? network;
  final ValueChanged<String?> onNetwork;
  final bool refreshing;
  final ValueChanged<Accessory> onSelect;
  final VoidCallback onClose;
  final Future<void> Function(Accessory?) onRefresh;

  const _SheetContent({
    required this.scrollController,
    required this.selected,
    required this.network,
    required this.onNetwork,
    required this.refreshing,
    required this.onSelect,
    required this.onClose,
    required this.onRefresh,
  });

  @override
  Widget build(BuildContext context) {
    final registry = context.watch<AccessoryRegistry>();
    final locationModel = context.watch<LocationModel>();
    final accessories = registry.accessories;
    final reduce = reduceMotion(context);
    final current = selected != null && accessories.contains(selected) ? selected : null;

    return CustomScrollView(
      controller: scrollController,
      slivers: [
        SliverToBoxAdapter(
          child: Center(
            child: Container(
              margin: const EdgeInsets.only(top: Space.s, bottom: Space.xs),
              width: 36,
              height: 5,
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.onSurface.withValues(alpha: 0.25),
                borderRadius: BorderRadius.circular(3),
              ),
            ),
          ),
        ),
        SliverToBoxAdapter(
          child: AnimatedSwitcher(
            duration: Duration(milliseconds: reduce ? 150 : 260),
            switchInCurve: Curves.easeOutCubic,
            switchOutCurve: Curves.easeInCubic,
            transitionBuilder: (child, animation) => FadeTransition(
              opacity: animation,
              child: reduce
                  ? child
                  : SlideTransition(
                      position: Tween(begin: const Offset(0, 0.04), end: Offset.zero)
                          .animate(animation),
                      child: child,
                    ),
            ),
            layoutBuilder: (currentChild, previous) => Stack(
              alignment: Alignment.topCenter,
              children: [...previous, if (currentChild != null) currentChild],
            ),
            child: current != null
                ? _AccessoryPanel(
                    key: ValueKey(current),
                    accessory: current,
                    network: network,
                    onNetwork: onNetwork,
                    refreshing: refreshing,
                    onClose: onClose,
                    onRefresh: () => onRefresh(current),
                    here: locationModel.here,
                    herePlace: locationModel.herePlace,
                  )
                : _ListHeader(
                    key: const ValueKey('list'),
                    count: accessories.length,
                    // Only useful with tags in both networks
                    filter: network != null ||
                            accessories.any((a) => a.hasApple) &&
                                accessories.any((a) => a.hasGoogle)
                        ? NetworkFilter(network: network, onChanged: onNetwork)
                        : null,
                  ),
          ),
        ),
        if (current == null) ...[
          if (registry.loading)
            const SliverToBoxAdapter(
              child: Padding(
                padding: EdgeInsets.all(Space.xxl),
                child: Center(child: CircularProgressIndicator.adaptive()),
              ),
            )
          else if (accessories.isEmpty)
            const SliverToBoxAdapter(child: _EmptyState())
          else
            SliverReorderableList(
              itemCount: accessories.length,
              onReorder: (oldIndex, newIndex) {
                final list = List<Accessory>.from(accessories);
                final item = list.removeAt(oldIndex);
                list.insert(newIndex > oldIndex ? newIndex - 1 : newIndex, item);
                registry.saveOrderUpdates(list);
                HapticFeedback.mediumImpact();
              },
              proxyDecorator: (child, index, animation) => Material(
                color: Colors.transparent,
                child: ScaleTransition(
                  scale: Tween(begin: 1.0, end: 1.03).animate(animation),
                  child: child,
                ),
              ),
              itemBuilder: (context, index) {
                final accessory = accessories[index];
                String? distance;
                final fix = accessory.fixFor(network);
                if (locationModel.here != null && fix != null) {
                  distance = formatDistance(const Distance()
                      .as(LengthUnit.Meter, locationModel.here!, fix.location));
                }
                return ReorderableDelayedDragStartListener(
                  key: ValueKey(accessory),
                  index: index,
                  child: AccessoryListItem(
                    accessory: accessory,
                    network: network,
                    distance: distance,
                    herePlace: locationModel.herePlace,
                    onTap: () => onSelect(accessory),
                  ),
                );
              },
            ),
          SliverToBoxAdapter(
            child: SizedBox(height: MediaQuery.paddingOf(context).bottom + Space.xxl),
          ),
        ],
      ],
    );
  }
}

class _ListHeader extends StatelessWidget {
  final int count;
  final Widget? filter;

  const _ListHeader({super.key, required this.count, this.filter});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(Space.l, Space.s, Space.s, Space.s),
      child: Column(children: [
        Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Tags', style: theme.textTheme.headlineMedium),
                  Text(
                    count == 0 ? 'Apple Find My · Google Find Hub' : '$count ${count == 1 ? 'tag' : 'tags'} · long press to reorder',
                    style: theme.textTheme.bodySmall?.copyWith(color: secondaryLabel(context)),
                  ),
                ],
              ),
            ),
            IconButton.filledTonal(
              tooltip: 'Add tag',
              onPressed: () => NewKeyAction.showCreationSheet(context),
              icon: const Icon(Icons.add),
            ),
          ],
        ),
        if (filter != null)
          Padding(
            padding: const EdgeInsets.only(top: Space.m, right: Space.s),
            child: filter,
          ),
      ]),
    );
  }
}

class _EmptyState extends StatelessWidget {
  const _EmptyState();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(Space.xl, Space.xl, Space.xl, Space.l),
      child: Column(
        children: [
          Icon(Icons.radar, size: 44, color: secondaryLabel(context)),
          const SizedBox(height: Space.m),
          Text('No tags yet', style: theme.textTheme.titleLarge),
          const SizedBox(height: Space.xs),
          Text(
            'Create a tag for Apple Find My, link a tracker from Google Find Hub, or both at once.',
            textAlign: TextAlign.center,
            style: theme.textTheme.bodyMedium?.copyWith(color: secondaryLabel(context)),
          ),
          const SizedBox(height: Space.l),
          FilledButton.icon(
            onPressed: () => NewKeyAction.showCreationSheet(context),
            icon: const Icon(Icons.add),
            label: const Text('Add tag'),
          ),
        ],
      ),
    );
  }
}

class _AccessoryPanel extends StatelessWidget {
  final Accessory accessory;
  final String? network;
  final ValueChanged<String?> onNetwork;
  final bool refreshing;
  final VoidCallback onClose;
  final VoidCallback onRefresh;
  final LatLng? here;
  final Placemark? herePlace;

  const _AccessoryPanel({
    super.key,
    required this.accessory,
    required this.network,
    required this.onNetwork,
    required this.refreshing,
    required this.onClose,
    required this.onRefresh,
    this.here,
    this.herePlace,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    String? distance;
    final fix = accessory.fixFor(network);
    if (here != null && fix != null) {
      distance = formatDistance(
          const Distance().as(LengthUnit.Meter, here!, fix.location));
    }
    final source = NetworkFilter.title(network ?? accessory.lastNetwork ?? 'apple');
    void edit() => Navigator.push(context,
        MaterialPageRoute(builder: (_) => AccessoryDetail(accessory: accessory)));

    return Padding(
      padding: const EdgeInsets.fromLTRB(Space.l, Space.s, Space.s, Space.l),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Pressable(
                onTap: edit,
                semanticLabel: 'Edit tag',
                child: AccessoryIcon(
                    icon: accessory.icon, color: accessory.color, size: 26),
              ),
              const SizedBox(width: Space.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(children: [
                      Flexible(
                        child: Text(accessory.name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: theme.textTheme.headlineSmall),
                      ),
                      const SizedBox(width: Space.s),
                      BatteryGlyph(status: accessory.lastBatteryStatus),
                    ]),
                    const SizedBox(height: 2),
                    FutureBuilder<Placemark?>(
                      future: accessory.placeFor(network),
                      builder: (context, snapshot) => Text(
                        fix == null
                            ? 'No location yet'
                            : placeName(snapshot.data, fix.location, here: herePlace),
                        style: theme.textTheme.bodyMedium,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      fix == null
                          ? (!accessory.isActive
                              ? 'Paused'
                              : accessory.uses(network)
                                  ? 'Waiting for the first report'
                                  : 'Not in ${NetworkFilter.title(network)}')
                          : '${relativeTime(fix.time)} · via $source${distance != null ? ' · $distance' : ''}',
                      style: theme.textTheme.bodySmall?.copyWith(color: secondaryLabel(context)),
                    ),
                  ],
                ),
              ),
              IconButton(
                tooltip: 'Close',
                onPressed: onClose,
                icon: Container(
                  padding: const EdgeInsets.all(4),
                  decoration: BoxDecoration(
                    color: theme.colorScheme.onSurface.withValues(alpha: 0.08),
                    shape: BoxShape.circle,
                  ),
                  child: Icon(Icons.close, size: 18, color: secondaryLabel(context)),
                ),
              ),
            ],
          ),
          const SizedBox(height: Space.l),
          if (network != null || accessory.hasApple && accessory.hasGoogle)
            Padding(
              padding: const EdgeInsets.only(right: Space.s),
              child: NetworkFilter(network: network, onChanged: onNetwork),
            )
          else
            NetworkBadge(network: accessory.hasGoogle ? 'google' : 'apple'),
          const SizedBox(height: Space.l),
          Padding(
            padding: const EdgeInsets.only(right: Space.s),
            child: Row(
              children: [
                _PanelAction(
                  icon: Icons.directions,
                  label: 'Directions',
                  onTap: fix == null
                      ? null
                      : () => MapsLauncher.launchCoordinates(
                          fix.location.latitude,
                          fix.location.longitude,
                          accessory.name),
                ),
                _PanelAction(
                  icon: Icons.timeline,
                  label: 'History',
                  onTap: () => Navigator.push(
                      context,
                      MaterialPageRoute(
                          builder: (_) => AccessoryHistory(
                              accessory: accessory,
                              network: accessory.uses(network) ? network : null))),
                ),
                _PanelAction(
                  icon: Icons.refresh,
                  label: 'Refresh',
                  busy: refreshing,
                  onTap: accessory.isActive && !refreshing ? onRefresh : null,
                ),
                _PanelAction(
                  icon: Icons.edit_outlined,
                  label: 'Edit',
                  onTap: edit,
                ),
              ],
            ),
          ),
          if (!accessory.isActive) ...[
            const SizedBox(height: Space.l),
            Padding(
              padding: const EdgeInsets.only(right: Space.s),
              child: FilledButton(
                onPressed: () {
                  final registry = Provider.of<AccessoryRegistry>(context, listen: false);
                  final updated = accessory.clone()..isActive = true;
                  registry.editAccessory(accessory, updated);
                },
                child: const Text('Resume tracking'),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _PanelAction extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback? onTap;
  final bool busy;

  const _PanelAction({required this.icon, required this.label, this.onTap, this.busy = false});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final enabled = onTap != null;
    return Expanded(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: Space.xs),
        child: Pressable(
          onTap: onTap,
          semanticLabel: label,
          child: Opacity(
            opacity: enabled || busy ? 1 : 0.4,
            child: Container(
              padding: const EdgeInsets.symmetric(vertical: Space.m),
              decoration: BoxDecoration(
                color: theme.colorScheme.surface.withValues(alpha: 0.9),
                borderRadius: BorderRadius.circular(Radii.m),
              ),
              child: Column(
                children: [
                  SizedBox(
                    height: 24,
                    child: busy
                        ? const Center(
                            child: SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2)))
                        : Icon(icon, color: AppColors.accent),
                  ),
                  const SizedBox(height: Space.xs),
                  Text(label,
                      style: theme.textTheme.labelMedium,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
