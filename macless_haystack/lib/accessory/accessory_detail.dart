import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../deployment/tag_keys_page.dart';
import '../google/google_link_page.dart';
import '../item_management/item_export.dart';
import '../left_behind/left_behind_section.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';
import 'accessory_appearance.dart';
import 'accessory_model.dart';
import 'accessory_registry.dart';

class AccessoryDetail extends StatefulWidget {
  final Accessory accessory;

  /// Settings of one tag. Changes are applied immediately.
  const AccessoryDetail({super.key, required this.accessory});

  @override
  State<StatefulWidget> createState() => _AccessoryDetailState();
}

class _AccessoryDetailState extends State<AccessoryDetail> {
  late Accessory edited = widget.accessory.clone();

  AccessoryRegistry get _registry =>
      Provider.of<AccessoryRegistry>(context, listen: false);

  void _apply() {
    _registry.editAccessory(widget.accessory, edited);
    setState(() {});
  }

  Future<void> _linkGoogle() async {
    final result = await Navigator.push<GoogleLinkResult>(
      context,
      MaterialPageRoute(builder: (_) => GoogleLinkPage(suggestedName: edited.name)),
    );
    if (result == null || !mounted) return;
    edited.googleId = result.id;
    edited.googleName = result.name;
    _apply();
    if (result.newEid != null) {
      await Navigator.push(
          context,
          MaterialPageRoute(
              builder: (_) => TagKeysPage(name: edited.name, googleEid: result.newEid)));
    }
  }

  void _unlinkGoogle() {
    edited.googleId = null;
    edited.googleName = null;
    _apply();
  }

  Future<bool> _confirm(String title, String message, String action) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(title),
        content: Text(message),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            style: TextButton.styleFrom(foregroundColor: AppColors.danger),
            child: Text(action),
          ),
        ],
      ),
    );
    return ok ?? false;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Edit tag')),
      body: ListView(
        children: [
          AccessoryPreview(accessory: edited),
          GroupedSection(children: [
            Padding(
              padding: const EdgeInsets.all(Space.m),
              child: TextFormField(
                initialValue: edited.name,
                textCapitalization: TextCapitalization.sentences,
                autovalidateMode: AutovalidateMode.onUserInteraction,
                decoration: const InputDecoration(hintText: 'Name'),
                validator: (value) => value == null || value.trim().isEmpty || value.length > 30
                    ? 'Enter a name (max. 30 characters)'
                    : null,
                onChanged: (value) {
                  if (value.trim().isNotEmpty && value.length <= 30) {
                    edited.name = value.trim();
                    _apply();
                  }
                },
              ),
            ),
            SwitchListTile(
              title: const Text('Track this tag'),
              subtitle: const Text('Paused tags are not refreshed'),
              value: edited.isActive,
              onChanged: (value) {
                edited.isActive = value;
                _apply();
              },
            ),
          ]),
          LeftBehindSection(
            accessory: widget.accessory,
            onChanged: () => setState(() {
              edited.notifyLeftBehind = widget.accessory.notifyLeftBehind;
              edited.shareNearby = widget.accessory.shareNearby;
            }),
          ),
          AccessoryAppearanceEditor(accessory: edited, onChanged: _apply),
          GroupedSection(
            header: 'Networks',
            footer:
                'One tag can send to both networks. Locations from both appear together, or separately with the All, Apple and Google switch.',
            children: [
              ListTile(
                leading: Icon(Icons.apple,
                    color: edited.hasApple ? theme.colorScheme.onSurface : AppColors.apple),
                title: const Text('Apple Find My'),
                subtitle: Text(edited.hasApple
                    ? 'Key pair stored on this phone'
                    : 'Not used by this tag'),
                trailing: edited.hasApple ? ItemExportMenu(accessory: widget.accessory) : null,
              ),
              if (edited.hasGoogle)
                ListTile(
                  leading: const Icon(Icons.travel_explore, color: AppColors.google),
                  title: const Text('Google Find Hub'),
                  subtitle: Text(edited.googleName?.isNotEmpty == true
                      ? 'Linked to “${edited.googleName}”'
                      : 'Linked'),
                  trailing: TextButton(
                    onPressed: edited.hasApple ? _unlinkGoogle : null,
                    child: const Text('Unlink'),
                  ),
                )
              else
                ListTile(
                  leading: const Icon(Icons.add_link, color: AppColors.google),
                  title: const Text('Add Google Find Hub'),
                  subtitle: const Text('Link a tracker or register this tag'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: _linkGoogle,
                ),
            ],
          ),
          GroupedSection(
            footer: 'Deleting removes the tag and its private key from this phone. '
                'Export it first if you want to keep it.',
            children: [
              ListTile(
                title: const Text('Clear location history',
                    style: TextStyle(color: AppColors.danger)),
                onTap: () async {
                  if (await _confirm('Clear location history?',
                      'All current and past locations of this tag are removed from this phone.',
                      'Clear')) {
                    _registry.deleteData(widget.accessory);
                    if (context.mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('Location history cleared')));
                    }
                  }
                },
              ),
              ListTile(
                title: const Text('Delete tag', style: TextStyle(color: AppColors.danger)),
                onTap: () async {
                  if (await _confirm('Delete “${edited.name}”?',
                      'This cannot be undone. Without its private key, the tag can no longer be located in Apple Find My.',
                      'Delete')) {
                    _registry.removeAccessory(widget.accessory);
                    if (context.mounted) Navigator.pop(context);
                  }
                },
              ),
            ],
          ),
          const SizedBox(height: Space.xxl),
        ],
      ),
    );
  }
}
