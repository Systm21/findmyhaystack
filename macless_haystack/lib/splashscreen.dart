import 'package:flutter/material.dart';

import 'theme/app_theme.dart';

class Splashscreen extends StatelessWidget {
  /// Fullscreen splash screen that covers loading times.
  const Splashscreen({super.key});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final size = MediaQuery.sizeOf(context).shortestSide * 0.28;
    return Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(size * 0.225),
              child: Image(
                width: size,
                height: size,
                image: const AssetImage('assets/OpenHaystackIcon.png'),
              ),
            ),
            const SizedBox(height: Space.l),
            Text('FindMyHaystack', style: theme.textTheme.titleMedium),
          ],
        ),
      ),
    );
  }
}
