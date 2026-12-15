import 'package:flutter/material.dart';
import 'package:geocoding/geocoding.dart';
import 'package:macless_haystack/accessory/accessory_battery.dart';
import 'package:macless_haystack/accessory/accessory_icon.dart';
import 'package:macless_haystack/accessory/accessory_model.dart';
import 'package:macless_haystack/theme/app_theme.dart';
import 'package:macless_haystack/theme/motion.dart';
import 'package:macless_haystack/theme/network_filter.dart';
import 'package:macless_haystack/util/format.dart';

class AccessoryListItem extends StatefulWidget {
  final Accessory accessory;

  /// Show the position from this network only; null for the newest of both.
  final String? network;
  final String? distance;
  final Placemark? herePlace;
  final VoidCallback onTap;

  const AccessoryListItem({
    super.key,
    required this.accessory,
    required this.onTap,
    this.network,
    this.distance,
    this.herePlace,
  });

  @override
  AccessoryListItemState createState() => AccessoryListItemState();
}

class AccessoryListItemState extends State<AccessoryListItem> {
  bool _highlight = false;

  @override
  Widget build(BuildContext context) {
    final accessory = widget.accessory;
    final fix = accessory.fixFor(widget.network);
    final shown = widget.network ?? accessory.lastNetwork;
    final theme = Theme.of(context);
    if (accessory.hasChangedFlag && !_highlight) {
      // Briefly tint the row when a new location arrived (status feedback)
      _highlight = true;
      Future.delayed(const Duration(milliseconds: 1200), () {
        if (mounted) {
          accessory.hasChangedFlag = false;
          setState(() => _highlight = false);
        }
      });
    }

    return Pressable(
      onTap: widget.onTap,
      semanticLabel: accessory.name,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 400),
        curve: Curves.easeOut,
        margin: const EdgeInsets.symmetric(horizontal: Space.s, vertical: 1),
        padding: const EdgeInsets.symmetric(horizontal: Space.s, vertical: Space.s + 2),
        decoration: BoxDecoration(
          color: _highlight
              ? accessory.color.withValues(alpha: 0.14)
              : Colors.transparent,
          borderRadius: BorderRadius.circular(Radii.m),
        ),
        child: Opacity(
          opacity: accessory.isActive && accessory.uses(widget.network) ? 1 : 0.45,
          child: Row(
            children: [
              AccessoryIcon(icon: accessory.icon, color: accessory.color, size: 22),
              const SizedBox(width: Space.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(children: [
                      Flexible(
                        child: Text(accessory.name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: theme.textTheme.titleMedium),
                      ),
                      const SizedBox(width: Space.xs + 2),
                      BatteryGlyph(status: accessory.lastBatteryStatus),
                    ]),
                    const SizedBox(height: 2),
                    FutureBuilder<Placemark?>(
                      future: accessory.placeFor(widget.network),
                      builder: (context, snapshot) {
                        final subtitle = !accessory.isActive
                            ? 'Paused'
                            : !accessory.uses(widget.network)
                                ? 'Not in ${NetworkFilter.title(widget.network)}'
                                : fix == null
                                    ? relativeTime(null)
                                    : '${placeName(snapshot.data, fix.location, here: widget.herePlace)} · ${relativeTime(fix.time)}';
                        return Text(subtitle,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: theme.textTheme.bodySmall
                                ?.copyWith(color: secondaryLabel(context)));
                      },
                    ),
                  ],
                ),
              ),
              const SizedBox(width: Space.s),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  if (widget.distance != null)
                    Text(widget.distance!,
                        style: theme.textTheme.bodySmall
                            ?.copyWith(color: secondaryLabel(context))),
                  const SizedBox(height: 4),
                  Row(mainAxisSize: MainAxisSize.min, children: [
                    if (accessory.hasApple)
                      NetworkBadge(
                          network: 'apple',
                          dimmed: shown == 'google'),
                    if (accessory.hasApple && accessory.hasGoogle)
                      const SizedBox(width: 4),
                    if (accessory.hasGoogle)
                      NetworkBadge(
                          network: 'google',
                          dimmed: shown != 'google'),
                  ]),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Small battery indicator; empty if the battery status is unknown.
class BatteryGlyph extends StatelessWidget {
  final AccessoryBatteryStatus? status;

  const BatteryGlyph({super.key, this.status});

  @override
  Widget build(BuildContext context) {
    final (IconData? icon, Color color, String label) = switch (status) {
      AccessoryBatteryStatus.ok => (Icons.battery_full, AppColors.success, 'Battery full'),
      AccessoryBatteryStatus.medium => (Icons.battery_4_bar, AppColors.warning, 'Battery medium'),
      AccessoryBatteryStatus.low => (Icons.battery_2_bar, AppColors.danger, 'Battery low'),
      AccessoryBatteryStatus.criticalLow => (Icons.battery_alert, AppColors.danger, 'Battery critically low'),
      _ => (null, Colors.transparent, ''),
    };
    if (icon == null) return const SizedBox.shrink();
    return Semantics(
      label: label,
      child: RotatedBox(quarterTurns: 1, child: Icon(icon, size: 15, color: color)),
    );
  }
}
