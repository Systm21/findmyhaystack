import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_model.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import '../util/format.dart';
import 'left_behind.dart';
import 'left_behind_page.dart';

/// The switch on the edit page of a tag.
class LeftBehindSection extends StatefulWidget {
  final Accessory accessory;
  final ValueChanged<bool> onChanged;

  const LeftBehindSection({super.key, required this.accessory, required this.onChanged});

  @override
  State<LeftBehindSection> createState() => _LeftBehindSectionState();
}

class _LeftBehindSectionState extends State<LeftBehindSection> {
  bool _busy = false;
  String? _problem;
  late final Timer _refresh;

  @override
  void initState() {
    super.initState();
    // Shows soon whether the phone hears the tag
    final watch = context.read<LeftBehind>();
    _refresh = Timer.periodic(const Duration(seconds: 3), (_) {
      if (widget.accessory.notifyLeftBehind) watch.refresh();
    });
  }

  @override
  void dispose() {
    _refresh.cancel();
    super.dispose();
  }

  Future<void> _switch(bool on) async {
    final watch = context.read<LeftBehind>();
    if (on && !watch.state.canWatch && !await _explain()) return;
    if (!mounted) return;
    setState(() {
      _busy = true;
      _problem = null;
    });
    if (on && !watch.state.canWatch) await watch.requestPermissions();
    String? problem;
    if (on && !watch.state.canWatch) {
      problem = 'Android did not allow everything the app needs for this. See “Places and permissions” below.';
    } else {
      problem = await watch.setWatched(widget.accessory, on);
    }
    if (!mounted) return;
    setState(() {
      _busy = false;
      _problem = problem;
    });
    widget.onChanged(widget.accessory.notifyLeftBehind);
  }

  /// Says what the questions of Android are for before they appear.
  Future<bool> _explain() async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Notify when left behind'),
          content: const Text(
              'The app then listens for your tag by Bluetooth, also while it is closed, and tells you '
              'when you move away from it.\n\n'
              'Android asks for three things: notifications, devices nearby to hear the tag, and your '
              'location to notice that you are leaving. Your location stays on this phone.'),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Not now')),
            TextButton(onPressed: () => Navigator.pop(context, true), child: const Text('Continue')),
          ],
        ),
      ) ??
      false;

  @override
  Widget build(BuildContext context) {
    final watch = context.watch<LeftBehind>();
    if (!watch.supported) return const SizedBox.shrink();
    final on = widget.accessory.notifyLeftBehind;
    final seen = watch.state.lastSeen[widget.accessory.id];
    final problem = _problem ?? (on ? watch.problems[widget.accessory.id] : null);
    return GroupedSection(
      header: 'Nearby',
      footer: problem,
      children: [
        SwitchListTile(
          title: const Text('Notify when left behind'),
          subtitle: Text(!on
              ? 'When you move away from this tag'
              : seen == null
                  ? 'Not noticed near this phone yet'
                  : 'Near this phone: ${relativeTime(seen)}'),
          value: on || _busy,
          onChanged: _busy ? null : _switch,
        ),
        ListTile(
          title: const Text('Places and permissions'),
          subtitle: Text(switch (watch.state.places.length) {
            0 => 'Add your home, or you are told there too',
            1 => '1 place without notifications',
            final n => '$n places without notifications',
          }),
          trailing: on && !watch.state.canWatch
              ? const Icon(Icons.warning_amber_rounded, color: AppColors.warning)
              : const Icon(Icons.chevron_right),
          onTap: () => Navigator.push(
              context, MaterialPageRoute(builder: (_) => const LeftBehindPage())),
        ),
      ],
    );
  }
}
