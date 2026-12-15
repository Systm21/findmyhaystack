import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_appearance.dart';
import '../accessory/accessory_model.dart';
import '../accessory/accessory_registry.dart';
import '../findMy/find_my_controller.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';

class AccessoryImport extends StatefulWidget {
  /// Adds a tag whose Apple private key is already known.
  const AccessoryImport({super.key});

  @override
  State<AccessoryImport> createState() => _AccessoryImportState();
}

class _AccessoryImportState extends State<AccessoryImport> {
  final Accessory _accessory = Accessory(
      id: '',
      name: '',
      hashedPublicKey: '',
      // The tag may have been seen before this moment
      datePublished: DateTime(1970),
      hashesWithTS: {},
      locationHistory: [],
      lastBatteryStatus: null,
      additionalKeys: List.empty(),
      color: AppColors.accent);

  final _formKey = GlobalKey<FormState>();
  String _privateKey = '';

  /// Keys are often copied from JSON or a terminal, with escapes and line breaks.
  static String _clean(String? value) =>
      (value ?? '').replaceAll(RegExp(r'[\\\s]'), '');

  static String? _validateKey(String? value) {
    final key = _clean(value);
    if (key.isEmpty) return 'Enter the private key';
    try {
      // 28 bytes, or a few less if leading zeros were dropped
      final length = base64Decode(key).length;
      return length >= 24 && length <= 29 ? null : 'A private key has 28 bytes';
    } on FormatException {
      return 'This is not a Base64 key';
    }
  }

  Future<void> _import() async {
    if (!_formKey.currentState!.validate()) return;
    _formKey.currentState!.save();
    try {
      final keyPair = await FindMyController.importKeyPair(_privateKey);
      _accessory.hashedPublicKey = keyPair.hashedPublicKey;
      _accessory.id = keyPair.hashedPublicKey;
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
          content: Text('The key could not be imported. Check that it is the private key.')));
      return;
    }
    if (!mounted) return;
    Provider.of<AccessoryRegistry>(context, listen: false).addAccessory(_accessory);
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Import key')),
      body: Form(
        key: _formKey,
        autovalidateMode: AutovalidateMode.onUnfocus,
        child: ListView(
          children: [
            AccessoryPreview(accessory: _accessory),
            GroupedSection(
              footer: 'The Apple private key of an existing OpenHaystack tag, Base64. '
                  'It stays on this phone.',
              children: [
                Padding(
                  padding: const EdgeInsets.all(Space.m),
                  child: TextFormField(
                    textCapitalization: TextCapitalization.sentences,
                    decoration: const InputDecoration(hintText: 'Name, e.g. Keys'),
                    validator: (value) =>
                        value == null || value.trim().isEmpty || value.length > 30
                            ? 'Enter a name (max. 30 characters)'
                            : null,
                    onSaved: (value) => _accessory.name = value!.trim(),
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.all(Space.m),
                  child: TextFormField(
                    autocorrect: false,
                    enableSuggestions: false,
                    minLines: 1,
                    maxLines: 3,
                    style: const TextStyle(fontFamily: 'monospace', fontSize: 14),
                    decoration: const InputDecoration(hintText: 'Private key'),
                    validator: _validateKey,
                    onSaved: (value) => _privateKey = _clean(value),
                  ),
                ),
              ],
            ),
            AccessoryAppearanceEditor(
                accessory: _accessory, onChanged: () => setState(() {})),
            Padding(
              padding: const EdgeInsets.all(Space.l),
              child: FilledButton(onPressed: _import, child: const Text('Import')),
            ),
          ],
        ),
      ),
    );
  }
}
