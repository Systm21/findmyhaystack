import 'package:flutter/material.dart';

import '../theme/app_theme.dart';
import '../theme/motion.dart';
import 'accessory_color_selector.dart';
import 'accessory_icon.dart';
import 'accessory_icon_selector.dart';
import 'accessory_model.dart';

/// Large tappable icon of an accessory; tapping it picks icon, then colour.
class AccessoryAppearanceEditor extends StatelessWidget {
  final Accessory accessory;
  final VoidCallback onChanged;

  const AccessoryAppearanceEditor(
      {super.key, required this.accessory, required this.onChanged});

  Future<void> _edit(BuildContext context) async {
    final icon = await AccessoryIconSelector.showIconSelection(
        context, accessory.rawIcon, accessory.color);
    if (icon != null) {
      accessory.setIcon(icon);
      onChanged();
    }
    if (!context.mounted) return;
    final color =
        await AccessoryColorSelector.showColorSelection(context, accessory.color);
    if (color != null) {
      accessory.color = color;
      onChanged();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.only(top: Space.l),
        child: Pressable(
          onTap: () => _edit(context),
          semanticLabel: 'Change icon and colour',
          child: Column(children: [
            AccessoryIcon(icon: accessory.icon, color: accessory.color, size: 48),
            const SizedBox(height: Space.s),
            Text('Edit icon', style: TextStyle(color: AppColors.accent, fontSize: 15)),
          ]),
        ),
      ),
    );
  }
}
