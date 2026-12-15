import 'dart:ui';

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/physics.dart';

import 'app_theme.dart';

/// Springs described like Apple does: damping ratio (1.0 = no overshoot)
/// and response (how quickly the value gets there, in seconds).
SpringDescription spring({double damping = 1.0, double response = 0.35}) {
  const mass = 1.0;
  final stiffness = (2 * 3.141592653589793 / response) *
      (2 * 3.141592653589793 / response) *
      mass;
  final dampingCoefficient = 4 * 3.141592653589793 * damping * mass / response;
  return SpringDescription(
      mass: mass, stiffness: stiffness, damping: dampingCoefficient);
}

/// [inner], one frame ahead. An animation shows its start again on its first
/// frame; after a drag that would be a short stop under the released finger.
class HandoverSimulation extends Simulation {
  final Simulation inner;

  HandoverSimulation(this.inner) : super(tolerance: inner.tolerance);

  static const _frame = 1 / 60;

  @override
  double x(double time) => inner.x(time + _frame);

  @override
  double dx(double time) => inner.dx(time + _frame);

  @override
  bool isDone(double time) => inner.isDone(time + _frame);
}

/// How far a movement would still go at [velocity] if it slowed down like
/// scrolling does (pixels, pixels per second).
double projectFling(double velocity, {double decelerationRate = 0.998}) =>
    velocity / 1000 * decelerationRate / (1 - decelerationRate);

/// True when the user asked the system to reduce motion.
bool reduceMotion(BuildContext context) =>
    MediaQuery.maybeDisableAnimationsOf(context) ?? false;

/// Gives instant feedback on touch-down (scale to 0.97) and springs back on
/// release from wherever the animation currently is – fully interruptible.
class Pressable extends StatefulWidget {
  final Widget child;
  final VoidCallback? onTap;
  final VoidCallback? onLongPress;
  final double pressedScale;
  final String? semanticLabel;

  const Pressable({
    super.key,
    required this.child,
    this.onTap,
    this.onLongPress,
    this.pressedScale = 0.97,
    this.semanticLabel,
  });

  @override
  State<Pressable> createState() => _PressableState();
}

class _PressableState extends State<Pressable>
    with SingleTickerProviderStateMixin {
  late final AnimationController _scale =
      AnimationController.unbounded(vsync: this, value: 1.0);

  Offset? _downAt;

  /// A finger that moves on is scrolling or dragging, not pressing.
  void _onMove(PointerMoveEvent event) {
    if (_downAt == null || (event.position - _downAt!).distance < kTouchSlop) return;
    _release();
  }

  void _release() {
    if (_downAt == null) return;
    _downAt = null;
    _animateTo(1.0);
  }

  void _animateTo(double target, {double response = 0.3}) {
    if (reduceMotion(context)) {
      _scale.value = 1.0;
      return;
    }
    // Starts from the current (presentation) value and keeps its velocity.
    _scale.animateWith(SpringSimulation(
      spring(damping: 1.0, response: response),
      _scale.value,
      target,
      _scale.velocity,
    ));
  }

  @override
  void dispose() {
    _scale.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final enabled = widget.onTap != null || widget.onLongPress != null;
    return Semantics(
      button: enabled,
      label: widget.semanticLabel,
      child: Listener(
        onPointerDown: enabled
            ? (event) {
                _downAt = event.position;
                _scale.stop();
                _scale.value = widget.pressedScale; // instant, no latency
              }
            : null,
        onPointerMove: enabled ? _onMove : null,
        onPointerUp: enabled ? (_) => _release() : null,
        onPointerCancel: enabled ? (_) => _release() : null,
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTap: widget.onTap,
          onLongPress: widget.onLongPress,
          child: AnimatedBuilder(
            animation: _scale,
            builder: (context, child) =>
                Transform.scale(scale: _scale.value, child: child),
            child: widget.child,
          ),
        ),
      ),
    );
  }
}

/// A translucent material layer: blurred backdrop, semi-transparent fill and
/// a bright top edge. Falls back to a solid surface in high-contrast mode.
class GlassSurface extends StatelessWidget {
  final Widget child;
  final BorderRadius borderRadius;
  final double blur;
  final EdgeInsetsGeometry? padding;
  final bool thick;

  const GlassSurface({
    super.key,
    required this.child,
    this.borderRadius = const BorderRadius.all(Radius.circular(Radii.l)),
    this.blur = 30,
    this.padding,
    this.thick = false,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final solid = MediaQuery.maybeHighContrastOf(context) ?? false;
    final base = isDark ? const Color(0xFF1C1C1E) : const Color(0xFFF9F9FB);
    final alpha = solid ? 1.0 : (thick ? 0.86 : 0.72);

    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: borderRadius,
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: isDark ? 0.5 : 0.12),
            blurRadius: thick ? 32 : 16,
            offset: Offset(0, thick ? -2 : 4),
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: borderRadius,
        child: BackdropFilter(
          filter: solid
              ? ImageFilter.blur(sigmaX: 0, sigmaY: 0)
              : ImageFilter.blur(sigmaX: blur, sigmaY: blur),
          child: Container(
            padding: padding,
            decoration: BoxDecoration(
              color: base.withValues(alpha: alpha),
              borderRadius: borderRadius,
              // High contrast: a clear edge instead of light on the material
              border: solid
                  ? Border.all(color: Theme.of(context).colorScheme.outline)
                  : Border(
                      top: BorderSide(
                        color: Colors.white.withValues(alpha: isDark ? 0.12 : 0.6),
                        width: 0.5,
                      ),
                    ),
            ),
            child: child,
          ),
        ),
      ),
    );
  }
}

/// Round floating button on translucent material (map controls).
class GlassIconButton extends StatelessWidget {
  final IconData icon;
  final VoidCallback? onPressed;
  final String tooltip;
  final Widget? child;

  const GlassIconButton({
    super.key,
    required this.icon,
    required this.onPressed,
    required this.tooltip,
    this.child,
  });

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: tooltip,
      child: Pressable(
        onTap: onPressed,
        pressedScale: 0.92,
        semanticLabel: tooltip,
        child: GlassSurface(
          borderRadius: BorderRadius.circular(22),
          child: SizedBox(
            width: 44,
            height: 44,
            child: Center(
              child: child ??
                  Icon(icon,
                      size: 21, color: Theme.of(context).colorScheme.onSurface),
            ),
          ),
        ),
      ),
    );
  }
}

/// Grouped, inset list section (settings style).
class GroupedSection extends StatelessWidget {
  final String? header;
  final String? footer;
  final List<Widget> children;

  const GroupedSection(
      {super.key, this.header, this.footer, required this.children});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final rows = <Widget>[];
    for (var i = 0; i < children.length; i++) {
      rows.add(children[i]);
      if (i < children.length - 1) {
        rows.add(const Divider(indent: Space.l));
      }
    }
    return Padding(
      padding: const EdgeInsets.fromLTRB(Space.l, Space.l, Space.l, 0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (header != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(Space.l, 0, Space.l, Space.s),
              child: Text(header!.toUpperCase(),
                  style: theme.textTheme.labelSmall
                      ?.copyWith(color: secondaryLabel(context))),
            ),
          Material(
            color: theme.colorScheme.surface,
            borderRadius: BorderRadius.circular(Radii.m),
            clipBehavior: Clip.antiAlias,
            child: Column(children: rows),
          ),
          if (footer != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(Space.l, Space.s, Space.l, 0),
              child: Text(footer!,
                  style: theme.textTheme.bodySmall
                      ?.copyWith(color: secondaryLabel(context))),
            ),
        ],
      ),
    );
  }
}

/// Small pill that names the network a location came from.
class NetworkBadge extends StatelessWidget {
  final String network;
  final bool dimmed;

  const NetworkBadge({super.key, required this.network, this.dimmed = false});

  @override
  Widget build(BuildContext context) {
    final isGoogle = network == 'google';
    final color = isGoogle ? AppColors.google : AppColors.apple;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: dimmed ? 0.08 : 0.16),
        borderRadius: BorderRadius.circular(6),
      ),
      child: Text(
        isGoogle ? 'Google' : 'Apple',
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w600,
          letterSpacing: 0.2,
          color: color.withValues(alpha: dimmed ? 0.5 : 1),
        ),
      ),
    );
  }
}
