import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../accessory/accessory_appearance.dart';
import '../accessory/accessory_model.dart';
import '../accessory/accessory_registry.dart';
import '../deployment/tag_keys_page.dart';
import '../findMy/find_my_controller.dart';
import '../google/google_find_hub.dart';
import '../theme/app_theme.dart';
import '../theme/motion.dart';

class AccessoryGeneration extends StatefulWidget {
  /// Creates a new tag: an Apple Find My key pair and, optionally, a DIY
  /// tracker in Google Find Hub – one tag in both networks.
  const AccessoryGeneration({super.key});

  @override
  State<StatefulWidget> createState() => _AccessoryGenerationState();
}

class _AccessoryGenerationState extends State<AccessoryGeneration> {
  Accessory newAccessory = Accessory(
      id: '',
      name: '',
      hashedPublicKey: '',
      datePublished: DateTime.now(),
      hashesWithTS: {},
      locationHistory: [],
      lastBatteryStatus: null,
      additionalKeys: List.empty(),
      color: AppColors.accent);

  final _formKey = GlobalKey<FormState>();
  late final Future<GoogleStatus?> _googleStatus =
      GoogleFindHub.status().then<GoogleStatus?>((s) => s).catchError((_) => null);
  bool? _registerGoogle;
  bool _busy = false;

  Future<void> _create() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    _formKey.currentState!.save();
    setState(() => _busy = true);

    final keyPair = await FindMyController.generateKeyPair();
    newAccessory.hashedPublicKey = keyPair.hashedPublicKey;
    newAccessory.id = keyPair.hashedPublicKey;
    String? eid;
    String? googleError;
    if (_registerGoogle == true) {
      try {
        final registration = await GoogleFindHub.register(newAccessory.name);
        eid = registration.eid;
        newAccessory.googleId = registration.id;
        newAccessory.googleName = registration.name;
        if (registration.id == null) {
          googleError = 'Registered, but not listed by Google yet. Link it later under Edit.';
        }
      } catch (e) {
        googleError = e.toString();
      }
    }
    if (!mounted) return;
    Provider.of<AccessoryRegistry>(context, listen: false).addAccessory(newAccessory);
    if (googleError != null) {
      ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Google Find Hub: $googleError')));
    }
    Navigator.pushReplacement(
      context,
      MaterialPageRoute(
        builder: (_) => TagKeysPage(
          name: newAccessory.name,
          appleKey: keyPair.getBase64AdvertisementKey(),
          googleEid: eid,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('New tag')),
      body: Form(
        key: _formKey,
        child: ListView(
          children: [
            AccessoryPreview(accessory: newAccessory),
            GroupedSection(children: [
              Padding(
                padding: const EdgeInsets.all(Space.m),
                child: TextFormField(
                  autofocus: true,
                  textCapitalization: TextCapitalization.sentences,
                  decoration: const InputDecoration(hintText: 'Name, e.g. Keys'),
                  validator: (value) => value == null || value.trim().isEmpty || value.length > 30
                      ? 'Enter a name (max. 30 characters)'
                      : null,
                  onSaved: (value) => newAccessory.name = value!.trim(),
                ),
              ),
            ]),
            AccessoryAppearanceEditor(
                accessory: newAccessory, onChanged: () => setState(() {})),
            FutureBuilder<GoogleStatus?>(
              future: _googleStatus,
              builder: (context, snapshot) {
                final status = snapshot.data;
                final checking = snapshot.connectionState != ConnectionState.done;
                final available = status?.configured ?? false;
                _registerGoogle ??= available ? true : null;
                return GroupedSection(
                  header: 'Networks',
                  footer: checking
                      ? 'Checking the endpoint …'
                      : available
                          ? 'The tag sends to both networks in turn. Phones of both worlds can then find it.'
                          : 'Google Find Hub is not set up on your endpoint (see README). You can link it later.',
                  children: [
                    const ListTile(
                      leading: Icon(Icons.check_circle, color: AppColors.success),
                      title: Text('Apple Find My'),
                      subtitle: Text('A new key pair is created on this phone'),
                    ),
                    SwitchListTile(
                      secondary: const Icon(Icons.travel_explore, color: AppColors.google),
                      title: const Text('Google Find Hub'),
                      subtitle: Text(status?.account != null
                          ? 'Register as DIY tag in ${status!.account}'
                          : 'Register as DIY tag in your Google account'),
                      value: _registerGoogle == true,
                      onChanged: available && !_busy
                          ? (value) => setState(() => _registerGoogle = value)
                          : null,
                    ),
                  ],
                );
              },
            ),
            Padding(
              padding: const EdgeInsets.all(Space.l),
              child: FilledButton(
                onPressed: _busy ? null : _create,
                child: _busy
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                    : const Text('Create tag'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
