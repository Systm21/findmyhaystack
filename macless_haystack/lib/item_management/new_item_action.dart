import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_model.dart';
import '../accessory/accessory_registry.dart';
import '../deployment/tag_keys_page.dart';
import '../google/google_link_page.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import 'item_creation.dart';
import 'item_file_import.dart';
import 'item_import.dart';

class NewKeyAction extends StatelessWidget {
  /// If the action button is small.
  final bool mini;

  /// Displays a button that opens the "add tag" sheet.
  const NewKeyAction({super.key, this.mini = false});

  /// Shows the ways to add a tag, anchored to the bottom of the screen.
  static void showCreationSheet(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (BuildContext sheetContext) {
        final theme = Theme.of(sheetContext);
        Widget option(IconData icon, Color color, String title, String subtitle,
                VoidCallback onTap) =>
            Pressable(
              onTap: onTap,
              child: ListTile(
                leading: Container(
                  width: 36,
                  height: 36,
                  decoration: BoxDecoration(
                      color: color.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(Radii.s)),
                  child: Icon(icon, color: color, size: 20),
                ),
                title: Text(title),
                subtitle: Text(subtitle),
              ),
            );

        return SafeArea(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(Space.xl, 0, Space.xl, Space.s),
                child: Text('Add tag', style: theme.textTheme.headlineSmall),
              ),
              GroupedSection(children: [
                option(Icons.add_box_outlined, AppColors.accent, 'New tag',
                    'Apple Find My, optionally also Google Find Hub', () {
                  Navigator.pushReplacement(sheetContext,
                      MaterialPageRoute(builder: (_) => const AccessoryGeneration()));
                }),
                option(Icons.link, AppColors.google, 'Link Google tracker',
                    'A tracker or DIY tag in your Google account', () async {
                  final navigator = Navigator.of(sheetContext);
                  final registry =
                      Provider.of<AccessoryRegistry>(sheetContext, listen: false);
                  navigator.pop();
                  await linkGoogleOnly(navigator, registry);
                }),
              ]),
              GroupedSection(header: 'Import', children: [
                option(Icons.description_outlined, AppColors.apple, 'From JSON file',
                    'From FindMyHaystack Studio, this app or generate_keys.py', () async {
                  await _importFile(sheetContext);
                }),
                option(Icons.key_outlined, AppColors.apple, 'Apple private key',
                    'Enter an existing OpenHaystack key', () {
                  Navigator.pushReplacement(sheetContext,
                      MaterialPageRoute(builder: (_) => const AccessoryImport()));
                }),
              ]),
              const SizedBox(height: Space.l),
            ],
          ),
        );
      },
    );
  }

  /// Creates a Google-only accessory from a tracker picked on the [GoogleLinkPage].
  static Future<void> linkGoogleOnly(
      NavigatorState navigator, AccessoryRegistry registry) async {
    final result = await navigator.push<GoogleLinkResult>(
        MaterialPageRoute(builder: (_) => const GoogleLinkPage()));
    if (result == null) return;
    final accessory = Accessory(
      id: 'google-${result.id}',
      name: result.name.isEmpty ? 'Google tracker' : result.name,
      hashedPublicKey: '',
      // Google reports may be older than this moment, so accept all of them
      datePublished: DateTime(1970),
      hashesWithTS: {},
      locationHistory: [],
      lastBatteryStatus: null,
      additionalKeys: List.empty(),
      googleId: result.id,
      googleName: result.name,
      color: AppColors.google,
    );
    registry.addAccessory(accessory);
    if (result.newEid != null) {
      await navigator.push(MaterialPageRoute(
          builder: (_) => TagKeysPage(name: accessory.name, googleEid: result.newEid)));
    }
  }

  static Future<void> _importFile(BuildContext context) async {
    FilePickerResult? result = await FilePicker.platform.pickFiles(
      allowMultiple: false,
      type: FileType.custom,
      allowedExtensions: ['json'],
      dialogTitle: 'Select accessory configuration',
    );
    if (result == null) return;
    var bytes = result.files.single.bytes;
    if (bytes == null && result.paths.isNotEmpty && result.paths[0] != null) {
      bytes = await File(result.paths[0]!).readAsBytes();
    }
    if (bytes != null && context.mounted) {
      final data = bytes;
      Navigator.pushReplacement(
          context, MaterialPageRoute(builder: (_) => ItemFileImport(bytes: data)));
    }
  }

  @override
  Widget build(BuildContext context) {
    return FloatingActionButton(
      mini: mini,
      heroTag: null,
      onPressed: () => showCreationSheet(context),
      tooltip: 'Add tag',
      child: const Icon(Icons.add),
    );
  }
}
