import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../theme/app_theme.dart';
import '../theme/motion.dart';
import 'accessory_color_selector.dart';
import 'accessory_icon.dart';
import 'accessory_icon_model.dart';
import 'accessory_model.dart';

/// Large icon of an accessory, as it appears on the map.
class AccessoryPreview extends StatelessWidget {
  final Accessory accessory;

  const AccessoryPreview({super.key, required this.accessory});

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: Space.l),
        child: Center(
          child: ExcludeSemantics(
            child: AccessoryIcon(
                icon: accessory.icon, color: accessory.color, size: 48),
          ),
        ),
      );
}

/// Colours and icons to choose from; changes are applied to [accessory] at once.
class AccessoryAppearanceEditor extends StatelessWidget {
  /// The same colours as in FindMyHaystack Studio.
  static const colors = [
    Color(0xFF0A84FF), Color(0xFF30D158), Color(0xFFFF9F0A), Color(0xFFFF375F),
    Color(0xFFBF5AF2), Color(0xFF64D2FF), Color(0xFFFFD60A), Color(0xFF8E8E93),
  ];
  static const _colorNames = [
    'Blue', 'Green', 'Orange', 'Red', 'Purple', 'Cyan', 'Yellow', 'Grey',
  ];

  final Accessory accessory;
  final VoidCallback onChanged;

  const AccessoryAppearanceEditor(
      {super.key, required this.accessory, required this.onChanged});

  void _setColor(Color color) {
    HapticFeedback.selectionClick();
    accessory.color = color;
    onChanged();
  }

  @override
  Widget build(BuildContext context) {
    final selected = accessory.color.toARGB32();
    // An imported colour can differ from the palette by rounding
    bool same(Color c) =>
        ((c.r - accessory.color.r).abs() < 0.006) &&
        ((c.g - accessory.color.g).abs() < 0.006) &&
        ((c.b - accessory.color.b).abs() < 0.006);
    final custom = !colors.any(same);
    return GroupedSection(header: 'Color and icon', children: [
      Padding(
        padding: const EdgeInsets.all(Space.m),
        child: GridView.extent(
          maxCrossAxisExtent: 60,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          padding: EdgeInsets.zero,
          children: [
            for (var i = 0; i < colors.length; i++)
              _Choice(
                label: _colorNames[i],
                selected: same(colors[i]),
                ring: colors[i],
                onTap: () => _setColor(colors[i]),
                child: _Dot(color: colors[i]),
              ),
            _Choice(
              label: 'Other color',
              selected: custom,
              ring: Color(selected),
              onTap: () async {
                final color = await AccessoryColorSelector.showColorSelection(
                    context, accessory.color);
                if (color != null) _setColor(color);
              },
              child: custom
                  ? _Dot(color: Color(selected))
                  : Icon(Icons.colorize, color: secondaryLabel(context)),
            ),
          ],
        ),
      ),
      Padding(
        padding: const EdgeInsets.all(Space.m),
        child: GridView.extent(
          maxCrossAxisExtent: 60,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          padding: EdgeInsets.zero,
          children: [
            for (final name in AccessoryIconModel.icons)
              _Choice(
                label: AccessoryIconModel.labels[name]!,
                selected: AccessoryIconModel.mapIcon(name) == accessory.icon,
                ring: accessory.color,
                onTap: () {
                  HapticFeedback.selectionClick();
                  accessory.setIcon(name);
                  onChanged();
                },
                child: Icon(AccessoryIconModel.mapIcon(name), size: 24),
              ),
          ],
        ),
      ),
    ]);
  }
}

class _Dot extends StatelessWidget {
  final Color color;

  const _Dot({required this.color});

  @override
  Widget build(BuildContext context) => Container(
      width: 30,
      height: 30,
      decoration: BoxDecoration(color: color, shape: BoxShape.circle));
}

/// One choice in a grid, at least 44 px large; the selected one has a ring.
class _Choice extends StatelessWidget {
  final String label;
  final bool selected;
  final Color ring;
  final VoidCallback onTap;
  final Widget child;

  const _Choice(
      {required this.label,
      required this.selected,
      required this.ring,
      required this.onTap,
      required this.child});

  @override
  Widget build(BuildContext context) => Semantics(
        selected: selected,
        child: Pressable(
          onTap: onTap,
          pressedScale: 0.9,
          semanticLabel: label,
          child: Center(
            child: AnimatedContainer(
              duration: reduceMotion(context)
                  ? Duration.zero
                  : const Duration(milliseconds: 180),
              width: 44,
              height: 44,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: selected ? ring.withValues(alpha: 0.18) : null,
                border: Border.all(
                    color: selected ? ring : Colors.transparent, width: 2.5),
              ),
              child: child,
            ),
          ),
        ),
      );
}
