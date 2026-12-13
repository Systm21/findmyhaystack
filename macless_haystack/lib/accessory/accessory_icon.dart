import 'package:flutter/material.dart';

class AccessoryIcon extends StatelessWidget {
  /// The icon to display.
  final IconData icon;

  /// The colour of the accessory.
  final Color color;

  /// The size of the glyph; the disc is about 1.75 times larger.
  final double size;

  /// Draws a white ring and a shadow, for use on the map.
  final bool onMap;

  /// Displays the icon on a filled disc in the accessory colour.
  const AccessoryIcon({
    super.key,
    this.icon = Icons.help,
    this.color = Colors.grey,
    this.size = 24,
    this.onMap = false,
  });

  @override
  Widget build(BuildContext context) {
    final disc = size * 1.75;
    // Keep the glyph legible on light accessory colours
    final glyph = ThemeData.estimateBrightnessForColor(color) == Brightness.dark
        ? Colors.white
        : Colors.black87;
    return Container(
      width: disc,
      height: disc,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Color.lerp(color, Colors.white, 0.12)!, color],
        ),
        shape: BoxShape.circle,
        border: onMap ? Border.all(color: Colors.white, width: size / 8) : null,
        boxShadow: onMap
            ? [
                BoxShadow(
                    color: Colors.black.withValues(alpha: 0.25),
                    blurRadius: 8,
                    offset: const Offset(0, 3)),
              ]
            : null,
      ),
      child: Icon(icon, size: size * 0.9, color: glyph),
    );
  }
}
