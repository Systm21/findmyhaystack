import 'package:flutter/rendering.dart';
import 'package:flutter/widgets.dart';

/// Reports the size of [child] after the layout, at first and whenever it changes.
class SizeReporter extends SingleChildRenderObjectWidget {
  final ValueChanged<Size> onSize;

  const SizeReporter({super.key, required this.onSize, required super.child});

  @override
  RenderObject createRenderObject(BuildContext context) => _RenderSizeReporter(onSize);

  @override
  void updateRenderObject(BuildContext context, covariant RenderObject renderObject) =>
      (renderObject as _RenderSizeReporter).onSize = onSize;
}

class _RenderSizeReporter extends RenderProxyBox {
  ValueChanged<Size> onSize;
  Size? _reported;

  _RenderSizeReporter(this.onSize);

  @override
  void performLayout() {
    super.performLayout();
    if (size == _reported) return;
    final current = _reported = size;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (attached) onSize(current);
    });
  }
}
