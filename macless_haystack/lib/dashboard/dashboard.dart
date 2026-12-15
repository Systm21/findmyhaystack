import 'dart:async';
import 'dart:math';

import 'package:flutter/gestures.dart';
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
import '../left_behind/left_behind.dart';
import '../location/location_model.dart';
import '../map/map.dart';
import '../map/map_flight.dart';
import '../preferences/preferences_page.dart';
import '../preferences/user_preferences_model.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import '../theme/network_filter.dart';
import '../theme/size_reporter.dart';
import '../util/format.dart';

/// The two positions the sheet rests at, as shares of the screen height.
/// It opens at [max], where its content fits exactly or fills the screen.
typedef _Detents = ({double min, double max});

class Dashboard extends StatefulWidget {
  /// The home screen: a full screen map with a draggable sheet on top that
  /// lists all tags or shows the selected one.
  const Dashboard({super.key});

  @override
  State<StatefulWidget> createState() => _DashboardState();
}

class _DashboardState extends State<Dashboard> with TickerProviderStateMixin {
  static const _sheetMin = 0.14;
  static const _sheetMax = 0.92;

  final MapController _mapController = MapController();
  final DraggableScrollableController _sheet = DraggableScrollableController();

  // Heights of the sheet contents in pixels, measured after the layout: the
  // list without and with its tags, the panel of the selected tag without and
  // with its buttons
  double _listCompact = 0;
  double _listHeight = 0;
  double _panelCompact = 0;
  double _panelFull = 0;

  /// The sheet is on its way to another position and may pass any height.
  bool _sheetMoving = false;

  /// Where the sheet rests or moves to. Not measured, as its size lags behind
  /// when the positions change.
  bool _sheetToMin = false;

  /// Counts [_moveSheet], so a tap wins over the release of the same finger.
  int _sheetMoves = 0;

  /// A tag was selected, its panel opens as soon as its height is known.
  bool _openPanel = false;
  int _sheetPointers = 0;
  VelocityTracker? _sheetVelocity;
  late final MapFlight _flight = MapFlight(_mapController, this);

  /// Height of the sheet in pixels while it moves on its own.
  late final AnimationController _sheetSpring =
      AnimationController.unbounded(vsync: this)
        ..addListener(_onSheetTick)
        ..addStatusListener((status) {
          if (status == AnimationStatus.completed) _endSheetMove();
        });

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
    _sheetSpring.dispose();
    _flight.dispose();
    _sheet.dispose();
    super.dispose();
  }

  // ---------------------------------------------------------------- sheet

  /// Space below the last row, clear of the system's navigation bar.
  double get _sheetMargin => max(28, MediaQuery.paddingOf(context).bottom + Space.m);

  _Detents get _detents {
    final height = MediaQuery.sizeOf(context).height;
    double share(double content) =>
        ((content + _sheetMargin) / height).clamp(_sheetMin, _sheetMax);
    final selected = _selected;
    // All tags are visible; if they do not fit on the screen, the list scrolls
    if (selected == null) return (min: share(_listCompact), max: share(_listHeight));
    final full = share(_panelFull);
    final compact = _AccessoryPanel.hasFilter(selected, _network) ? share(_panelCompact) : _sheetMin;
    return (min: min(compact, full), max: full);
  }

  /// Applies new content heights. A sheet that rests at a position stays there
  /// although the position has moved.
  void _updateDetents(VoidCallback change) {
    if (!mounted) return;
    final before = _detents;
    setState(change);
    if (_detents == before || _openPanel) return;
    if (_sheetMoving) {
      _moveSheet(toMin: _sheetToMin);
      return;
    }
    if (_sheetPointers > 0) return; // it snaps when the finger lets go
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted || !_sheet.isAttached) return;
      final target = _sheetToMin ? _detents.min : _detents.max;
      if ((_sheet.size - target).abs() > 0.002) _moveSheet(toMin: _sheetToMin);
    });
  }

  /// Springs to a position, from wherever the sheet is and with the speed of a
  /// movement that this one replaces.
  void _moveSheet({bool toMin = false}) {
    _sheetMoves++;
    final speed = _sheetSpring.isAnimating ? _sheetSpring.velocity : 0.0;
    setState(() {
      _sheetMoving = true;
      _sheetToMin = toMin;
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && _sheetPointers == 0) _springSheet(speed);
    });
  }

  void _springSheet(double velocity, {bool handover = false}) {
    if (!_sheet.isAttached) return;
    final height = MediaQuery.sizeOf(context).height;
    final target = _sheetToMin ? _detents.min : _detents.max;
    if (reduceMotion(context)) {
      _sheetSpring.stop();
      _sheet.jumpTo(target);
      _endSheetMove();
      return;
    }
    // No overshoot: above its content the sheet has nothing to show
    final simulation = SpringSimulation(
        spring(response: 0.35), _sheet.size * height, target * height, velocity,
        tolerance: const Tolerance(distance: 0.5, velocity: 10));
    _sheetSpring.animateWith(handover ? HandoverSimulation(simulation) : simulation);
  }

  void _onSheetTick() {
    if (!_sheet.isAttached) return;
    final size = _sheetSpring.value / MediaQuery.sizeOf(context).height;
    final target = _sheetToMin ? _detents.min : _detents.max;
    _sheet.jumpTo(_sheetToMin ? max(size, target) : min(size, target));
  }

  void _endSheetMove() {
    if (!mounted || !_sheetMoving || _openPanel) return;
    setState(() => _sheetMoving = false);
  }

  void _onSheetDown(PointerDownEvent event) {
    _sheetPointers++;
    _sheetSpring.stop(); // the finger catches a moving sheet
    _sheetVelocity = VelocityTracker.withKind(event.kind)
      ..addPosition(event.timeStamp, event.position);
  }

  void _onSheetUp(PointerEvent event) {
    _sheetPointers = max(0, _sheetPointers - 1);
    if (_sheetPointers > 0) return;
    final velocity = event is PointerUpEvent
        ? -(_sheetVelocity?.getVelocity().pixelsPerSecond.dy ?? 0)
        : 0.0;
    // After the sheet has handled the end of the gesture itself
    final moves = _sheetMoves;
    scheduleMicrotask(() {
      if (moves == _sheetMoves) _releaseSheet(velocity);
    });
  }

  /// Goes on at the speed of the finger ([velocity], pixels per second upwards)
  /// to the position nearest to where the fling would come to rest.
  void _releaseSheet(double velocity) {
    if (!mounted || !_sheet.isAttached || _openPanel || _sheetPointers > 0) return;
    final (:min, :max) = _detents;
    final size = _sheet.size;
    if ((size - min).abs() < 0.001 || (size - max).abs() < 0.001) {
      _sheetToMin = (size - min).abs() < (size - max).abs();
      _endSheetMove();
      return;
    }
    final rest = size + projectFling(velocity) / MediaQuery.sizeOf(context).height;
    setState(() {
      _sheetMoving = true;
      _sheetToMin = rest < (min + max) / 2;
    });
    _springSheet(velocity, handover: true);
  }

  /// For a tap on the handle, also for people who cannot swipe.
  void _toggleSheet() {
    final (:min, :max) = _detents;
    _moveSheet(toMin: _sheet.isAttached && _sheet.size > (min + max) / 2);
  }

  // ---------------------------------------------------------------- camera

  /// Height of the map that the sheet covers, or will cover when it has arrived;
  /// limited so that some map is left to fit the tags into.
  double get _sheetPixels {
    final detents = _detents;
    final extent = _sheetToMin ? detents.min : detents.max;
    final height = MediaQuery.sizeOf(context).height;
    return min(height * min(extent, 0.7), max(0, height - 240));
  }

  void _flyTo(CameraFit fit, {bool animate = true}) {
    if (!_mapReady) return;
    final target = fit.fit(_mapController.camera);
    _flight.to(target.center, target.zoom, animate: animate && !reduceMotion(context));
  }

  EdgeInsets get _mapPadding => EdgeInsets.fromLTRB(
      48, MediaQuery.paddingOf(context).top + 48, 72, _sheetPixels + 32);

  void _fitAll({bool animate = true}) {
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
            coordinates: points, padding: _mapPadding, maxZoom: 16),
        animate: animate);
  }

  void _select(Accessory accessory) {
    HapticFeedback.selectionClick();
    if (accessory == _selected) {
      _moveSheet();
      _showOnMap(accessory);
      return;
    }
    setState(() {
      _selected = accessory;
      _openPanel = true;
      _sheetMoving = true;
    });
  }

  void _openNotifiedTag() {
    if (!mounted) return;
    final watch = context.read<LeftBehind>();
    final tag = context
        .read<AccessoryRegistry>()
        .accessories
        .where((a) => a.id == watch.openedTag)
        .firstOrNull;
    watch.openedTag = null;
    if (tag == null) return;
    Navigator.popUntil(context, (route) => route.isFirst);
    _select(tag);
  }

  void _onPanelSize(Accessory accessory, double compact, double full) {
    if (accessory != _selected) return;
    if (_openPanel) {
      _openPanel = false;
      _panelCompact = compact;
      _panelFull = full;
      _moveSheet();
      _showOnMap(accessory);
    } else {
      _updateDetents(() {
        _panelCompact = compact;
        _panelFull = full;
      });
    }
  }

  void _onListHeight(double compact, double full) {
    final first = _listHeight == 0;
    _updateDetents(() {
      _listCompact = compact;
      _listHeight = full;
    });
    if (first && _selected == null) _fitAll(animate: false);
  }

  void _showOnMap(Accessory accessory) {
    final fix = accessory.fixFor(_network);
    if (fix == null || !accessory.isActive) return;
    _flyTo(CameraFit.coordinates(
        coordinates: [fix.location],
        padding: EdgeInsets.fromLTRB(48, 96, 48, _sheetPixels + 24),
        maxZoom: 16));
  }

  void _setNetwork(String? network) {
    setState(() => _network = network);
    // After the frame, when the new height of the list is known
    WidgetsBinding.instance.endOfFrame.then((_) {
      if (mounted) _selected != null ? _showOnMap(_selected!) : _fitAll();
    });
  }

  void _deselect() {
    if (_selected == null) return;
    setState(() {
      _selected = null;
      _openPanel = false;
    });
    _moveSheet();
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
    // The selected tag can be deleted on its edit page
    final exists = context.select<AccessoryRegistry, bool>(
        (r) => _selected == null || r.accessories.contains(_selected));
    if (!exists) WidgetsBinding.instance.addPostFrameCallback((_) => _deselect());
    // A tap on a notification leads to its tag
    if (context.select<LeftBehind, String?>((w) => w.openedTag) != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _openNotifiedTag());
    }

    final detents = _detents;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: mapOverlayStyle(context),
      // Back leads from a tag to the list first, then out of the app
      child: PopScope(
        canPop: _selected == null,
        onPopInvokedWithResult: (didPop, _) {
          if (!didPop) _deselect();
        },
        child: Scaffold(
          resizeToAvoidBottomInset: false,
          body: Stack(
            children: [
              Positioned.fill(
                child: Listener(
                  onPointerDown: (_) => _flight.stop(),
                  child: AccessoryMap(
                    mapController: _mapController,
                    selected: _selected,
                    network: _network,
                    onAccessoryTap: _select,
                    onMapTap: _deselect,
                    onMapReady: () {
                      _mapReady = true;
                      WidgetsBinding.instance.addPostFrameCallback((_) => _fitAll(animate: false));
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
                  const SizedBox(height: Space.s),
                  const _MapColorsButton(),
                ]),
              ),
              DraggableScrollableSheet(
                controller: _sheet,
                initialChildSize: detents.max,
                minChildSize: _sheetMoving ? _sheetMin : detents.min,
                maxChildSize: _sheetMoving ? _sheetMax : detents.max,
                // Its own snapping moves at a constant speed, see _releaseSheet
                builder: (context, scrollController) => Listener(
                  onPointerDown: _onSheetDown,
                  onPointerMove: (event) =>
                      _sheetVelocity?.addPosition(event.timeStamp, event.position),
                  onPointerUp: _onSheetUp,
                  onPointerCancel: _onSheetUp,
                  child: GlassSurface(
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
                      onToggle: _toggleSheet,
                      onRefresh: loadLocationUpdates,
                      sheet: _sheet,
                      detents: detents,
                      bottomMargin: _sheetMargin,
                      onListHeight: _onListHeight,
                      onPanelSize: _onPanelSize,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// How far the sheet is open, from 0 at its lower position to 1 a bit above.
/// What the lower position hides fades in with it instead of peeking out.
double _opening(BuildContext context, DraggableScrollableController sheet, _Detents detents) {
  if (!sheet.isAttached || detents.max - detents.min < 0.01) return 1;
  final pixels = (sheet.size - detents.min) * MediaQuery.sizeOf(context).height;
  return (pixels / 60).clamp(0.0, 1.0);
}

/// Switches the map between day and night colours; the app keeps its own.
class _MapColorsButton extends StatelessWidget {
  const _MapColorsButton();

  @override
  Widget build(BuildContext context) {
    final dark = isMapDark(context);
    final appDark = Theme.of(context).brightness == Brightness.dark;
    return GlassIconButton(
      icon: dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
      tooltip: dark ? 'Map in day colors' : 'Map in night colors',
      onPressed: () {
        HapticFeedback.selectionClick();
        // Back to the colours of the app: follow the app again
        context.read<UserPreferences>().setDarkMap(!dark == appDark ? null : !dark);
      },
    );
  }
}

class _SheetContent extends StatefulWidget {
  final ScrollController scrollController;
  final Accessory? selected;
  final String? network;
  final ValueChanged<String?> onNetwork;
  final bool refreshing;
  final ValueChanged<Accessory> onSelect;
  final VoidCallback onClose;
  final VoidCallback onToggle;
  final Future<void> Function(Accessory?) onRefresh;
  final DraggableScrollableController sheet;
  final _Detents detents;
  final double bottomMargin;
  final void Function(double compact, double full) onListHeight;
  final void Function(Accessory accessory, double compact, double full) onPanelSize;

  const _SheetContent({
    required this.scrollController,
    required this.selected,
    required this.network,
    required this.onNetwork,
    required this.refreshing,
    required this.onSelect,
    required this.onClose,
    required this.onToggle,
    required this.onRefresh,
    required this.sheet,
    required this.detents,
    required this.bottomMargin,
    required this.onListHeight,
    required this.onPanelSize,
  });

  @override
  State<_SheetContent> createState() => _SheetContentState();
}

class _SheetContentState extends State<_SheetContent> {
  static const _handleHeight = Space.s + 5 + Space.xs;

  double _headerHeight = 0, _rowHeight = 0, _emptyHeight = 0;
  double _reportedHeight = 0;
  double _compactHeight = 0;

  /// Tells the dashboard how much room the list with all [count] tags needs.
  void _reportListHeight(int count) {
    final rows = count == 0 ? _emptyHeight : count * _rowHeight;
    if (!mounted || _headerHeight == 0 || rows == 0) return;
    final header = _handleHeight + _headerHeight;
    if (header + rows == _reportedHeight) return;
    _reportedHeight = header + rows;
    widget.onListHeight(header - _ListHeader.bottomPadding, header + rows);
  }

  Widget _fadeIn(Widget sliver) => AnimatedBuilder(
        animation: widget.sheet,
        builder: (context, child) {
          final open = _opening(context, widget.sheet, widget.detents);
          return SliverIgnorePointer(
            ignoring: open < 0.3,
            sliver: SliverOpacity(
                opacity: open, alwaysIncludeSemantics: true, sliver: child),
          );
        },
        child: sliver,
      );

  @override
  Widget build(BuildContext context) {
    final registry = context.watch<AccessoryRegistry>();
    final locationModel = context.watch<LocationModel>();
    final accessories = registry.accessories;
    final reduce = reduceMotion(context);
    final _SheetContent(:selected, :network, :onNetwork, :sheet, :detents) = widget;
    final current = selected != null && accessories.contains(selected) ? selected : null;
    final visible = accessories.where((a) => a.uses(network)).toList();
    if (current == null && !registry.loading) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _reportListHeight(visible.length));
    }

    return CustomScrollView(
      controller: widget.scrollController,
      slivers: [
        SliverToBoxAdapter(
          child: Semantics(
            button: true,
            label: 'Open or close the list',
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTap: widget.onToggle,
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
                    refreshing: widget.refreshing,
                    onClose: widget.onClose,
                    onRefresh: () => widget.onRefresh(current),
                    sheet: sheet,
                    detents: detents,
                    onCompactHeight: (height) => _compactHeight = height,
                    onFullHeight: (height) => widget.onPanelSize(
                        current, _handleHeight + _compactHeight, _handleHeight + height),
                    here: locationModel.here,
                    herePlace: locationModel.herePlace,
                  )
                : SizeReporter(
                    key: const ValueKey('list'),
                    onSize: (size) {
                      _headerHeight = size.height;
                      _reportListHeight(visible.length);
                    },
                    child: _ListHeader(
                      count: visible.length,
                      total: accessories.length,
                      // Only useful with tags in both networks
                      filter: network != null ||
                              accessories.any((a) => a.hasApple) &&
                                  accessories.any((a) => a.hasGoogle)
                          ? NetworkFilter(network: network, onChanged: onNetwork)
                          : null,
                    ),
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
          else if (visible.isEmpty)
            _fadeIn(SliverToBoxAdapter(
              child: SizeReporter(
                onSize: (size) {
                  _emptyHeight = size.height;
                  _reportListHeight(visible.length);
                },
                child: accessories.isEmpty
                    ? const _EmptyState()
                    : Padding(
                        padding: const EdgeInsets.symmetric(
                            horizontal: Space.l, vertical: Space.m),
                        child: Text('No tags in ${NetworkFilter.title(network)}',
                            style: Theme.of(context)
                                .textTheme
                                .bodyMedium
                                ?.copyWith(color: secondaryLabel(context))),
                      ),
              ),
            ))
          else
            _fadeIn(SliverReorderableList(
              itemCount: visible.length,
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
                final accessory = visible[index];
                String? distance;
                final fix = accessory.fixFor(network);
                if (locationModel.here != null && fix != null) {
                  distance = formatDistance(const Distance()
                      .as(LengthUnit.Meter, locationModel.here!, fix.location));
                }
                return ReorderableDelayedDragStartListener(
                  // The order belongs to the complete list
                  enabled: visible.length == accessories.length,
                  key: ValueKey(accessory),
                  index: index,
                  child: SizeReporter(
                    onSize: (size) {
                      _rowHeight = size.height; // all rows have the same height
                      _reportListHeight(visible.length);
                    },
                    child: AccessoryListItem(
                      accessory: accessory,
                      network: network,
                      distance: distance,
                      herePlace: locationModel.herePlace,
                      onTap: () => widget.onSelect(accessory),
                    ),
                  ),
                );
              },
            )),
          SliverToBoxAdapter(
            child: SizedBox(height: widget.bottomMargin),
          ),
        ],
      ],
    );
  }
}

class _ListHeader extends StatelessWidget {
  /// Number of listed tags and of all tags.
  final int count, total;
  final Widget? filter;

  const _ListHeader({required this.count, required this.total, this.filter});

  static const bottomPadding = Space.s;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(Space.l, Space.s, Space.s, bottomPadding),
      child: Column(children: [
        Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Tags', style: theme.textTheme.headlineMedium),
                  Text(
                    total == 0
                        ? 'Apple Find My · Google Find Hub'
                        : count < total
                            ? '$count of $total tags'
                            : '$count ${count == 1 ? 'tag' : 'tags'} · long press to reorder',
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
  final DraggableScrollableController sheet;
  final _Detents detents;

  /// Height down to the network filter; reported before [onFullHeight].
  final ValueChanged<double> onCompactHeight;

  /// Height of everything, with the buttons.
  final ValueChanged<double> onFullHeight;

  const _AccessoryPanel({
    super.key,
    required this.accessory,
    required this.network,
    required this.onNetwork,
    required this.refreshing,
    required this.onClose,
    required this.onRefresh,
    required this.sheet,
    required this.detents,
    required this.onCompactHeight,
    required this.onFullHeight,
    this.here,
    this.herePlace,
  });

  /// Tags in both networks can be shown by network.
  static bool hasFilter(Accessory accessory, String? network) =>
      network != null || accessory.hasApple && accessory.hasGoogle;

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

    return SizeReporter(
      onSize: (size) => onFullHeight(size.height),
      child: Padding(
        padding: const EdgeInsets.only(left: Space.l, right: Space.s),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizeReporter(
              onSize: (size) => onCompactHeight(size.height),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const SizedBox(height: Space.s),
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
                  if (hasFilter(accessory, network))
                    Padding(
                      padding: const EdgeInsets.only(right: Space.s),
                      child: NetworkFilter(network: network, onChanged: onNetwork),
                    )
                  else
                    NetworkBadge(network: accessory.hasGoogle ? 'google' : 'apple'),
                ],
              ),
            ),
            const SizedBox(height: Space.l),
            // Fade in as the sheet opens, so they do not peek out below the filter
            AnimatedBuilder(
              animation: sheet,
              builder: (context, child) {
                final open = _opening(context, sheet, detents);
                return IgnorePointer(
                  ignoring: open < 0.3,
                  child: Opacity(opacity: open, alwaysIncludeSemantics: true, child: child),
                );
              },
              child: Column(children: [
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
              ]),
            ),
          ],
        ),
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
