import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../theme/app_theme.dart';
import '../theme/motion.dart';
import 'deployment_instructions.dart';

/// Shows the keys a tag has to send, ready to copy, and how to flash them.
class TagKeysPage extends StatelessWidget {
  final String name;

  /// Apple advertisement key (Base64), if the tag uses Apple Find My.
  final String? appleKey;

  /// Google advertisement key / EID (hex), if a DIY tag was registered.
  final String? googleEid;

  const TagKeysPage({super.key, required this.name, this.appleKey, this.googleEid});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final args = [
      if (appleKey != null) '--apple-key $appleKey',
      if (googleEid != null) '--google $googleEid',
    ].join(' ');
    return Scaffold(
      appBar: AppBar(title: Text(name)),
      body: ListView(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Space.xl, Space.l, Space.xl, 0),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(Icons.check_circle, color: AppColors.success, size: 40),
                const SizedBox(height: Space.m),
                Text('Your tag is ready', style: theme.textTheme.headlineMedium),
                const SizedBox(height: Space.xs),
                Text(
                  'Flash these keys onto the tag. The tag broadcasts them anyway; the keys that decrypt its locations stay on this phone and in your Google account.',
                  style: theme.textTheme.bodyMedium?.copyWith(color: secondaryLabel(context)),
                ),
              ],
            ),
          ),
          if (appleKey != null)
            GroupedSection(
              header: 'Apple Find My · advertisement key',
              footer: 'Base64, 28 bytes',
              children: [_KeyRow(value: appleKey!)],
            ),
          if (googleEid != null)
            GroupedSection(
              header: 'Google Find Hub · advertisement key',
              footer:
                  'Hex, 20 bytes. Shown only once – copy it now. The endpoint keeps the key announced to Google.',
              children: [_KeyRow(value: googleEid!)],
            ),
          GroupedSection(
            header: 'Flash',
            footer: 'patch_firmware.py is attached to every release. ESP32: "python patch_firmware.py esp32 <same keys> -o keys.bin" and flash keys.bin at 0x110000.',
            children: [
              _KeyRow(value: 'python patch_firmware.py nrf nrf51_firmware.bin $args', mono: true),
              ListTile(
                leading: const Icon(Icons.menu_book_outlined),
                title: const Text('Hardware guides'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => DeploymentInstructions(
                        advertisementKey: appleKey ?? '<ADVERTISEMENT_KEY>'),
                  ),
                ),
              ),
            ],
          ),
          Padding(
            padding: const EdgeInsets.all(Space.l),
            child: FilledButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Done'),
            ),
          ),
        ],
      ),
    );
  }
}

class _KeyRow extends StatelessWidget {
  final String value;
  final bool mono;

  const _KeyRow({required this.value, this.mono = false});

  @override
  Widget build(BuildContext context) {
    return ListTile(
      title: SelectableText(
        value,
        style: TextStyle(
          fontFamily: 'monospace',
          fontSize: mono ? 12 : 14,
          letterSpacing: 0,
          color: Theme.of(context).colorScheme.onSurface,
        ),
      ),
      trailing: IconButton(
        tooltip: 'Copy',
        icon: const Icon(Icons.copy_rounded),
        onPressed: () {
          Clipboard.setData(ClipboardData(text: value));
          HapticFeedback.lightImpact();
          ScaffoldMessenger.of(context)
              .showSnackBar(const SnackBar(content: Text('Copied')));
        },
      ),
    );
  }
}
