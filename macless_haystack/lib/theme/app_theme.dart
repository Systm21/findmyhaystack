import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Design tokens of findmyhaystack.
///
/// Calm, system-like palette: grouped backgrounds, one accent colour, and
/// one colour per finding network so people always know where a location
/// came from.
class AppColors {
  static const accent = Color(0xFF0A84FF);
  static const apple = Color(0xFF8E8E93);
  static const google = Color(0xFF34A853);
  static const success = Color(0xFF30D158);
  static const warning = Color(0xFFFF9F0A);
  static const danger = Color(0xFFFF453A);

  static const groupedLight = Color(0xFFF2F2F7);
  static const groupedDark = Color(0xFF000000);
  static const cardLight = Color(0xFFFFFFFF);
  static const cardDark = Color(0xFF1C1C1E);
}

/// Spacing scale (multiples of 4) – every spacing value in the app comes from here.
class Space {
  static const double xs = 4;
  static const double s = 8;
  static const double m = 12;
  static const double l = 16;
  static const double xl = 24;
  static const double xxl = 32;
}

class Radii {
  static const double s = 10;
  static const double m = 14;
  static const double l = 20;
  static const double sheet = 28;
}

class AppTheme {
  static ThemeData light() => _build(Brightness.light);

  static ThemeData dark() => _build(Brightness.dark);

  static ThemeData _build(Brightness brightness) {
    final isDark = brightness == Brightness.dark;
    final scheme = ColorScheme.fromSeed(
      seedColor: AppColors.accent,
      brightness: brightness,
    ).copyWith(
      primary: AppColors.accent,
      onPrimary: Colors.white,
      error: AppColors.danger,
      surface: isDark ? AppColors.cardDark : AppColors.cardLight,
      surfaceContainerLowest:
          isDark ? AppColors.groupedDark : AppColors.groupedLight,
    );

    final base = ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      brightness: brightness,
      scaffoldBackgroundColor:
          isDark ? AppColors.groupedDark : AppColors.groupedLight,
      splashFactory: NoSplash.splashFactory,
      highlightColor: Colors.transparent,
    );

    return base.copyWith(
      textTheme: _textTheme(base.textTheme, scheme),
      appBarTheme: AppBarTheme(
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: true,
        foregroundColor: scheme.onSurface,
        // Not guessed from the background, which is transparent
        systemOverlayStyle:
            isDark ? SystemUiOverlayStyle.light : SystemUiOverlayStyle.dark,
        titleTextStyle: TextStyle(
          fontSize: 17,
          fontWeight: FontWeight.w600,
          letterSpacing: -0.2,
          color: scheme.onSurface,
        ),
      ),
      listTileTheme: ListTileThemeData(
        contentPadding: const EdgeInsets.symmetric(horizontal: Space.l),
        iconColor: scheme.onSurfaceVariant,
        titleTextStyle: TextStyle(
            fontSize: 16, letterSpacing: -0.2, color: scheme.onSurface),
        subtitleTextStyle: TextStyle(
            fontSize: 13, letterSpacing: -0.05, color: scheme.onSurfaceVariant),
      ),
      dividerTheme: DividerThemeData(
        color: scheme.outlineVariant.withValues(alpha: 0.5),
        thickness: 0.5,
        space: 0.5,
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size.fromHeight(50),
          shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(Radii.m)),
          textStyle: const TextStyle(
              fontSize: 16, fontWeight: FontWeight.w600, letterSpacing: -0.2),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size.fromHeight(50),
          shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(Radii.m)),
          side: BorderSide(color: scheme.outlineVariant),
          textStyle: const TextStyle(
              fontSize: 16, fontWeight: FontWeight.w600, letterSpacing: -0.2),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          textStyle: const TextStyle(
              fontSize: 16, fontWeight: FontWeight.w500, letterSpacing: -0.2),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: isDark ? const Color(0xFF2C2C2E) : const Color(0xFFF2F2F7),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(Radii.s),
          borderSide: BorderSide.none,
        ),
        contentPadding: const EdgeInsets.symmetric(
            horizontal: Space.m, vertical: Space.m),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: isDark ? const Color(0xFF2C2C2E) : const Color(0xFF1C1C1E),
        contentTextStyle: const TextStyle(color: Colors.white, fontSize: 14),
        shape:
            RoundedRectangleBorder(borderRadius: BorderRadius.circular(Radii.m)),
        insetPadding: const EdgeInsets.fromLTRB(Space.l, 0, Space.l, Space.l),
      ),
      switchTheme: SwitchThemeData(
        trackOutlineColor: WidgetStateProperty.all(Colors.transparent),
        thumbColor: WidgetStateProperty.all(Colors.white),
        trackColor: WidgetStateProperty.resolveWith((states) =>
            states.contains(WidgetState.selected)
                ? AppColors.success
                : (isDark ? const Color(0xFF39393D) : const Color(0xFFE9E9EA))),
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: isDark ? AppColors.cardDark : AppColors.groupedLight,
        surfaceTintColor: Colors.transparent,
        showDragHandle: true,
        shape: const RoundedRectangleBorder(
            borderRadius: BorderRadius.vertical(top: Radius.circular(Radii.sheet))),
      ),
      dialogTheme: DialogThemeData(
        shape:
            RoundedRectangleBorder(borderRadius: BorderRadius.circular(Radii.l)),
      ),
      pageTransitionsTheme: const PageTransitionsTheme(builders: {
        TargetPlatform.android: CupertinoPageTransitionsBuilder(),
        TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
        TargetPlatform.linux: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.windows: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.macOS: CupertinoPageTransitionsBuilder(),
      }),
    );
  }

  /// Size-specific tracking: large text is tightened, small text slightly opened.
  static TextTheme _textTheme(TextTheme base, ColorScheme scheme) {
    TextStyle? t(TextStyle? s, double size, FontWeight w, double tracking,
            double height) =>
        s?.copyWith(
          fontSize: size,
          fontWeight: w,
          letterSpacing: tracking,
          height: height,
          color: scheme.onSurface,
        );
    return base.copyWith(
      displaySmall: t(base.displaySmall, 34, FontWeight.w700, -0.8, 1.1),
      headlineMedium: t(base.headlineMedium, 28, FontWeight.w700, -0.6, 1.15),
      headlineSmall: t(base.headlineSmall, 22, FontWeight.w700, -0.4, 1.2),
      titleLarge: t(base.titleLarge, 20, FontWeight.w600, -0.35, 1.25),
      titleMedium: t(base.titleMedium, 17, FontWeight.w600, -0.25, 1.3),
      titleSmall: t(base.titleSmall, 15, FontWeight.w600, -0.15, 1.3),
      bodyLarge: t(base.bodyLarge, 17, FontWeight.w400, -0.25, 1.4),
      bodyMedium: t(base.bodyMedium, 15, FontWeight.w400, -0.15, 1.4),
      bodySmall: t(base.bodySmall, 13, FontWeight.w400, -0.05, 1.35),
      labelLarge: t(base.labelLarge, 15, FontWeight.w600, -0.1, 1.2),
      labelMedium: t(base.labelMedium, 12, FontWeight.w600, 0.1, 1.2),
      labelSmall: t(base.labelSmall, 11, FontWeight.w600, 0.3, 1.2),
    );
  }
}

/// Secondary text colour that stays legible on translucent material.
Color secondaryLabel(BuildContext context) =>
    Theme.of(context).colorScheme.onSurface.withValues(alpha: 0.6);
