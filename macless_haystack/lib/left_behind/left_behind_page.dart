import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_registry.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import 'left_behind.dart';
import 'safe_place_page.dart';

/// Places without notifications, and what Android has to allow.
class LeftBehindPage extends StatelessWidget {
  const LeftBehindPage({super.key});

  Future<void> _edit(BuildContext context, LeftBehind watch, [int? index]) async {
    final places = [...watch.state.places];
    final result = await Navigator.push<SafePlaceResult>(
        context,
        MaterialPageRoute(
            builder: (_) => SafePlacePage(place: index == null ? null : places[index])));
    if (result == null) return;
    if (index != null) places.removeAt(index);
    if (result.place != null) places.insert(index ?? places.length, result.place!);
    await watch.setPlaces(places);
  }

  @override
  Widget build(BuildContext context) {
    final watch = context.watch<LeftBehind>();
    final state = watch.state;
    final watched =
        context
            .watch<AccessoryRegistry>()
            .accessories
            .where((a) => a.notifyLeftBehind || a.shareNearby)
            .toList();
    return Scaffold(
      appBar: AppBar(title: const Text('Left behind')),
      body: ListView(
        children: [
          GroupedSection(
            footer: 'The app tells you when you move away from a tag that was with you. This takes '
                'about two to four minutes, because bags and walls can cover the signal for a moment. '
                'Switch it on for each tag on its edit page.',
            children: [
              ListTile(
                leading: Icon(
                  state.running ? Icons.check_circle : Icons.pause_circle_outline,
                  color: state.running ? AppColors.success : null,
                ),
                title: Text(watched.isEmpty
                    ? 'No tag is watched'
                    : state.running
                        ? 'Watching ${watched.map((a) => a.name).join(', ')}'
                        : 'Not watching'),
                subtitle: watched.isNotEmpty && !state.canWatch
                    ? const Text('Something is not allowed yet, see below')
                    : null,
              ),
            ],
          ),
          GroupedSection(
            header: 'No notification at these places',
            footer: 'Tags may stay behind here, for example at home or at work.',
            children: [
              for (final (index, place) in state.places.indexed)
                ListTile(
                  leading: const Icon(Icons.place_outlined),
                  title: Text(place.name),
                  subtitle: Text('Within ${place.radius.round()} m'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => _edit(context, watch, index),
                ),
              ListTile(
                leading: const Icon(Icons.add, color: AppColors.accent),
                title: const Text('Add place'),
                onTap: () => _edit(context, watch),
              ),
            ],
          ),
          GroupedSection(
            header: 'Allowed by Android',
            footer: 'Some manufacturers stop apps in the background to save power. If notifications do '
                'not come, take the app out of the battery optimization.',
            children: [
              _permission('Notifications', 'To tell you', state.notifications, watch),
              _permission('Devices nearby', 'To hear your tags', state.bluetooth, watch),
              _permission('Location', 'To notice that you are leaving', state.location, watch),
              ListTile(
                title: const Text('Location all the time'),
                subtitle: const Text('To go on by itself after the phone restarts'),
                trailing: _mark(state.backgroundLocation, required: false),
                onTap: state.backgroundLocation || !state.location
                    ? null
                    : watch.requestBackgroundLocation,
              ),
              ListTile(
                title: const Text('No battery optimization'),
                subtitle: const Text('Recommended if notifications are missing'),
                trailing: _mark(state.battery, required: false),
                onTap: state.battery ? null : watch.openBatterySettings,
              ),
            ],
          ),
          SizedBox(height: Space.xxl + MediaQuery.paddingOf(context).bottom),
        ],
      ),
    );
  }

  Widget _permission(String title, String reason, bool allowed, LeftBehind watch) => ListTile(
        title: Text(title),
        subtitle: Text(reason),
        trailing: _mark(allowed),
        onTap: allowed
            ? null
            : () async {
                final before = watch.state;
                await watch.requestPermissions();
                // Android no longer asks after two refusals, only its settings help then
                final after = watch.state;
                if (!after.canWatch &&
                    after.bluetooth == before.bluetooth &&
                    after.location == before.location &&
                    after.notifications == before.notifications) {
                  await watch.openAppSettings();
                }
              },
      );

  static Widget _mark(bool allowed, {bool required = true}) => allowed
      ? const Icon(Icons.check_circle, color: AppColors.success, semanticLabel: 'Allowed')
      : required
          ? const Icon(Icons.warning_amber_rounded,
              color: AppColors.warning, semanticLabel: 'Not allowed')
          : const Icon(Icons.chevron_right);
}
