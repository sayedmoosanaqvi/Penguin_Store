// ignore_for_file: prefer_const_constructors

import 'package:penguin_store/helpers/shared_preferences.dart';
import 'package:penguin_store/values/colors.dart';
import 'package:flutter/material.dart';

class ThemeProvider extends ChangeNotifier {
  /// Fresh preference key (`v2`): deliberately ignores any legacy `theme_mode`
  /// value so every existing browser boots into Dark Mode on its next visit.
  /// Only an explicit choice made AFTER this release is ever persisted/restored.
  static const String prefKey = 'penguin_theme_mode_v2';

  /// Exact Penguin Store dark scaffold colour (also used by web/index.html).
  static const Color darkScaffold = Color(0xFF0A0E17);
  static const Color darkSurface = Color(0xFF121826);
  static const Color darkSurfaceHigh = Color(0xFF182033);

  ThemeMode _themeMode = ThemeMode.dark;

  ThemeMode get themeMode => _themeMode;
  bool get isDarkMode => _themeMode == ThemeMode.dark;

  ThemeProvider() {
    _loadThemePreference();
  }

  Future<void> _loadThemePreference() async {
    final saved = SharedPreferencesHelper.getString(prefKey);
    if (saved == 'light') {
      _themeMode = ThemeMode.light;
      notifyListeners();
    }
    // `dark`, null (first visit / legacy browsers) and anything else => Dark.
  }

  void toggleTheme() {
    setTheme(_themeMode == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark);
  }

  void setTheme(ThemeMode mode) {
    // The app only exposes Dark / Light; never fall back to ThemeMode.system.
    _themeMode = mode == ThemeMode.light ? ThemeMode.light : ThemeMode.dark;

    // Notify listeners immediately for instant UI update
    notifyListeners();

    // Persist the user's explicit choice (non-blocking)
    SharedPreferencesHelper.setString(
      prefKey,
      _themeMode == ThemeMode.dark ? 'dark' : 'light',
    );
  }

  // Light Theme (WCAG 2.1 AA High-Contrast + Visible Keyboard Focus + 48dp Touch Targets)
  static ThemeData lightTheme() {
    return ThemeData(
      useMaterial3: true,
      materialTapTargetSize: MaterialTapTargetSize.padded,
      visualDensity: VisualDensity.standard,
      focusColor: PRIMARY_BLUE.withValues(alpha: 0.22),
      hoverColor: PRIMARY_BLUE.withValues(alpha: 0.08),
      pageTransitionsTheme: const PageTransitionsTheme(
        builders: {
          TargetPlatform.android: ZoomPageTransitionsBuilder(),
          TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
          TargetPlatform.windows: ZoomPageTransitionsBuilder(),
          TargetPlatform.macOS: CupertinoPageTransitionsBuilder(),
          TargetPlatform.linux: ZoomPageTransitionsBuilder(),
        },
      ),
      brightness: Brightness.light,
      primaryColor: PRIMARY_BLUE,
      scaffoldBackgroundColor: Color(0xFFF5F9FE),
      fontFamily: 'Poppins',
      colorScheme: ColorScheme.light(
        primary: PRIMARY_BLUE,
        secondary: ACCENT_TEAL,
        tertiary: GRADIENT_INDIGO,
        surface: WHITE,
        onSurface: Color(0xFF0F172A),
        onSurfaceVariant: Color(0xFF475569), // 7.5:1 contrast on white
        outline: Color(0xFF64748B),          // >= 3:1 UI component contrast
        outlineVariant: Color(0xFFCBD5E1),
        error: Color(0xFFB91C1C),            // 6.4:1 contrast on white
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: WHITE,
        foregroundColor: PRIMARY_BLUE,
        elevation: 0,
        centerTitle: true,
        titleTextStyle: TextStyle(
          fontFamily: 'Poppins',
          fontSize: 18,
          fontWeight: FontWeight.w600,
          color: PRIMARY_BLUE,
        ),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: ButtonStyle(
          minimumSize: WidgetStatePropertyAll(Size(44, 44)),
          overlayColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.focused)) {
              return PRIMARY_BLUE.withValues(alpha: 0.24);
            }
            return null;
          }),
          side: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.focused)) {
              return BorderSide(color: PRIMARY_BLUE, width: 2);
            }
            return null;
          }),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          foregroundColor: WHITE,
          backgroundColor: PRIMARY_BLUE,
          minimumSize: Size(48, 44),
          elevation: 4,
          shadowColor: PRIMARY_BLUE.withValues(alpha: 0.4),
          padding: EdgeInsets.symmetric(horizontal: 24, vertical: 14),
          textStyle: TextStyle(
            fontFamily: 'Poppins',
            fontWeight: FontWeight.bold,
            letterSpacing: 0.5,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(30),
          ),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: Color(0xFF0D47A1),
          minimumSize: Size(48, 44),
          padding: EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          textStyle: TextStyle(
            fontFamily: 'Poppins',
            fontWeight: FontWeight.w600,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: Color(0xFFFAFAFA),
        contentPadding: EdgeInsets.symmetric(horizontal: 20, vertical: 16),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: BorderSide(color: Color(0xFF94A3B8)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: BorderSide(color: Color(0xFFCBD5E1)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: BorderSide(color: PRIMARY_BLUE, width: 2.2),
        ),
        labelStyle: TextStyle(
          fontFamily: 'Poppins',
          color: Color(0xFF334155), // 9.7:1 contrast
        ),
        hintStyle: TextStyle(
          fontFamily: 'Poppins',
          color: Color(0xFF475569), // 7.2:1 contrast (WCAG AA >= 4.5:1)
        ),
      ),
      cardTheme: CardThemeData(
        color: WHITE,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: Colors.grey.withValues(alpha: 0.16), width: 1),
        ),
      ),
    );
  }

  // Dark Theme - WCAG 2.1 AA High-Contrast + Visible Keyboard Focus
  static ThemeData darkTheme() {
    return ThemeData(
      useMaterial3: true,
      materialTapTargetSize: MaterialTapTargetSize.padded,
      visualDensity: VisualDensity.standard,
      focusColor: Color(0xFF38BDF8).withValues(alpha: 0.28),
      hoverColor: Color(0xFF38BDF8).withValues(alpha: 0.10),
      pageTransitionsTheme: const PageTransitionsTheme(
        builders: {
          TargetPlatform.android: ZoomPageTransitionsBuilder(),
          TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
          TargetPlatform.windows: ZoomPageTransitionsBuilder(),
          TargetPlatform.macOS: CupertinoPageTransitionsBuilder(),
          TargetPlatform.linux: ZoomPageTransitionsBuilder(),
        },
      ),
      brightness: Brightness.dark,
      primaryColor: PRIMARY_BLUE,
      scaffoldBackgroundColor: darkScaffold,
      fontFamily: 'Poppins',
      colorScheme: ColorScheme.dark(
        primary: Color(0xFF38BDF8),          // High-contrast icy sky on dark surface
        onPrimary: Color(0xFF04121F),
        secondary: ACCENT_TEAL,
        tertiary: GRADIENT_INDIGO,
        surface: darkSurface,
        surfaceContainerLowest: Color(0xFF0E1420),
        surfaceContainerLow: darkSurface,
        surfaceContainer: Color(0xFF151D2E),
        surfaceContainerHigh: darkSurfaceHigh,
        surfaceContainerHighest: Color(0xFF1E283D),
        error: Color(0xFFF87171),
        onSurface: Color(0xFFF8FAFC),        // ~17:1 contrast on #0A0E17
        onSurfaceVariant: Color(0xFFCBD5E1), // ~11:1 contrast (WCAG AAA)
        outline: Color(0xFF8A9BB4),          // >= 4.5:1 UI border contrast
        outlineVariant: Color(0xFF2A364D),
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: darkScaffold,
        foregroundColor: Color(0xFFF8FAFC),
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: true,
        titleTextStyle: TextStyle(
          fontFamily: 'Poppins',
          fontSize: 18,
          fontWeight: FontWeight.w600,
          color: Color(0xFFF8FAFC),
        ),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: ButtonStyle(
          minimumSize: WidgetStatePropertyAll(Size(44, 44)),
          overlayColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.focused)) {
              return Color(0xFF38BDF8).withValues(alpha: 0.28);
            }
            return null;
          }),
          side: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.focused)) {
              return BorderSide(color: Color(0xFF38BDF8), width: 2);
            }
            return null;
          }),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          foregroundColor: WHITE,
          backgroundColor: PRIMARY_BLUE,
          minimumSize: Size(48, 44),
          elevation: 4,
          shadowColor: PRIMARY_BLUE.withValues(alpha: 0.3),
          padding: EdgeInsets.symmetric(horizontal: 24, vertical: 14),
          textStyle: TextStyle(
            fontFamily: 'Poppins',
            fontWeight: FontWeight.bold,
            letterSpacing: 0.5,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(30),
          ),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: Color(0xFF38BDF8),
          minimumSize: Size(48, 44),
          padding: EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          textStyle: TextStyle(
            fontFamily: 'Poppins',
            fontWeight: FontWeight.w600,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: darkSurface,
        contentPadding: EdgeInsets.symmetric(horizontal: 20, vertical: 16),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: BorderSide(color: Color(0xFF475569)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: BorderSide(color: Color(0xFF3A4863)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: BorderSide(color: Color(0xFF38BDF8), width: 2.2),
        ),
        labelStyle: TextStyle(
          fontFamily: 'Poppins',
          color: Color(0xFFCBD5E1), // ~11:1 contrast
        ),
        hintStyle: TextStyle(
          fontFamily: 'Poppins',
          color: Color(0xFF9AA9C0), // ~7:1 contrast on #121826 (WCAG AA >= 4.5:1)
        ),
      ),
      dropdownMenuTheme: DropdownMenuThemeData(
        menuStyle: MenuStyle(
          backgroundColor: WidgetStatePropertyAll(darkSurfaceHigh),
        ),
      ),
      popupMenuTheme: PopupMenuThemeData(
        color: darkSurfaceHigh,
        textStyle: TextStyle(color: Color(0xFFF8FAFC), fontFamily: 'Poppins'),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: darkSurfaceHigh,
        surfaceTintColor: Colors.transparent,
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: darkSurface,
        surfaceTintColor: Colors.transparent,
        modalBackgroundColor: darkSurface,
      ),
      snackBarTheme: SnackBarThemeData(
        backgroundColor: Color(0xFF1E283D),
        contentTextStyle: TextStyle(color: Color(0xFFF8FAFC)),
        behavior: SnackBarBehavior.floating,
      ),
      dividerTheme: DividerThemeData(color: Color(0xFF2A364D), thickness: 1),
      cardTheme: CardThemeData(
        color: darkSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: Colors.white.withValues(alpha: 0.12), width: 1),
        ),
      ),
      textTheme: TextTheme(
        bodyLarge: TextStyle(color: Color(0xFFF8FAFC)),
        bodyMedium: TextStyle(color: Color(0xFFE2E8F0)),
        bodySmall: TextStyle(color: Color(0xFFCBD5E1)),
        titleLarge: TextStyle(color: Color(0xFFF8FAFC), fontWeight: FontWeight.bold),
        titleMedium: TextStyle(color: Color(0xFFF8FAFC), fontWeight: FontWeight.w600),
        titleSmall: TextStyle(color: Color(0xFFE2E8F0)),
      ),
    );
  }
}