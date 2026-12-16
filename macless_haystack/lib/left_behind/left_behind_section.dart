import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_model.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import '../util/format.dart';
import 'left_behind.dart';
import 'left_behind_page.dart';

/// What the phone listens for a tag for.
enum _Use {
  alert('Notify when left behind'),
  share('Tell other apps');

  final String title;
  const _Use(this.title);
}

/// The switches on the edit page of a tag.
class LeftBehindSection extends StatefulWidget {
  final Accessory accessory;

  /// One of the switches of [accessory] has changed.
  final VoidCallback onChanged;

  const LeftBehindSection({super.key, required this.accessory, required this.onChanged});

  @override
  State<LeftBehindSection> createState() => _LeftBehindSectionState();
}

class _LeftBehindSectionState extends State<LeftBehindSection> {
  /// The switch that is being turned on or off right now.
  _Use? _busy;
  String? _problem;
  late final Timer _refresh;

  @override
  void initState() {
    super.initState();
    // Shows soon whether the phone hears the tag
    final watch = context.read<LeftBehind>();
    _refresh = Timer.periodic(const Duration(seconds: 3), (_) {
      if (widget.accessory.notifyLeftBehind || widget.accessory.shareNearby) watch.refresh();
    });
  }

  @override
  void dispose() {
    _refresh.cancel();
    super.dispose();
  }

  Future<void> _switch(_Use use, bool on) async {
    final watch = context.read<LeftBehind>();
    if (on && !watch.state.canWatch && !await _explain(use)) return;
    if (!mounted) return;
    setState(() {
      _busy = use;
      _problem = null;
    });
    if (on && !watch.state.canWatch) await watch.requestPermissions();
    String? problem;
    if (on && !watch.state.canWatch) {
      problem = 'Android did not allow everything the app needs for this. See “Places and permissions” below.';
    } else {
      problem = await switch (use) {
        _Use.alert => watch.setWatched(widget.accessory, on),
        _Use.share => watch.setShared(widget.accessory, on),
      };
    }
    if (!mounted) return;
    setState(() {
      _busy = null;
      _problem = problem;
    });
    widget.onChanged();
  }

  /// Says what the questions of Android are for before they appear.
  Future<bool> _explain(_Use use) async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text(use.title),
          content: Text('The app then listens for your tag by Bluetooth, also while it is closed, and '
              '${switch (use) {
            _Use.alert => 'tells you when you move away from it.',
            _Use.share => 'tells the other apps on this phone when the tag is nearby and when it is gone. '
                'Every app can receive that, with the name of the tag.',
          }}\n\n'
              'Android asks for three things: notifications, devices nearby to hear the tag, and your '
              'location, which Android requires for this. Your location stays on this phone.'),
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
    final alert = widget.accessory.notifyLeftBehind;
    final share = widget.accessory.shareNearby;
    final on = alert || share;
    final seen = watch.state.lastSeen[widget.accessory.id];
    final noticed = seen == null ? 'Not noticed near this phone yet' : 'Near this phone: ${relativeTime(seen)}';
    final problem = _problem ?? (on ? watch.problems[widget.accessory.id] : null);
    return GroupedSection(
      header: 'Nearby',
      footer: problem,
      children: [
        SwitchListTile(
          title: Text(_Use.alert.title),
          subtitle: Text(alert ? noticed : 'When you move away from this tag'),
          value: alert || _busy == _Use.alert,
          onChanged: _busy != null ? null : (on) => _switch(_Use.alert, on),
        ),
        SwitchListTile(
          title: Text(_Use.share.title),
          subtitle: Text(share ? noticed : 'When this tag is nearby or gone, for MacroDroid or Tasker'),
          value: share || _busy == _Use.share,
          onChanged: _busy != null ? null : (on) => _switch(_Use.share, on),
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
