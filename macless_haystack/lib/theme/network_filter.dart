import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'app_theme.dart';

/// Chooses whose locations are shown: both networks together (null), only
/// 'apple' or only 'google'.
class NetworkFilter extends StatelessWidget {
  final String? network;
  final ValueChanged<String?> onChanged;

  const NetworkFilter({super.key, required this.network, required this.onChanged});

  static String title(String? network) => switch (network) {
        'apple' => 'Apple Find My',
        'google' => 'Google Find Hub',
        _ => 'both networks',
      };

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.titleSmall?.copyWith(fontSize: 14);
    Widget label(String text) => Padding(
        padding: const EdgeInsets.symmetric(vertical: Space.s),
        child: Text(text, style: style, maxLines: 1));
    return SizedBox(
      width: double.infinity,
      // The control cannot have a null value, so '' stands for both
      child: CupertinoSlidingSegmentedControl<String>(
        groupValue: network ?? '',
        children: {
          '': label('All'),
          'apple': label('Apple'),
          'google': label('Google'),
        },
        onValueChanged: (value) {
          HapticFeedback.selectionClick();
          onChanged(value == null || value.isEmpty ? null : value);
        },
      ),
    );
  }
}
