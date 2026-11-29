
import 'package:flutter/material.dart';
import 'package:penguin_store/core/providers/voice_provider.dart';
import 'package:penguin_store/core/services/app_notifier.dart';
import 'package:penguin_store/features/shop/providers/auth_provider.dart';
import 'package:penguin_store/features/shop/providers/cart_provider.dart';
import 'package:penguin_store/features/shop/providers/currency_provider.dart';
import 'package:penguin_store/features/shop/providers/product_provider.dart';
import 'package:penguin_store/features/shop/providers/shop_state_provider.dart';
import 'package:penguin_store/features/shop/services/stripe_payment_service.dart';
import 'package:penguin_store/features/shop/widgets/voice_concierge_overlay.dart';
import 'package:penguin_store/helpers/shared_preferences.dart';
import 'package:penguin_store/helpers/theme_provider.dart';
import 'package:provider/provider.dart';
import 'package:flutter_stripe/flutter_stripe.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:firebase_core/firebase_core.dart';

import 'core/routing/app_router.dart';
import 'firebase_options.dart';

Future<void> initPush() async {
  try {
    debugPrint('Requesting FCM permissions...');

    await FirebaseMessaging.instance.requestPermission();

    final token = await FirebaseMessaging.instance.getToken(
      vapidKey:
          'BKScsiuuCpC-1sKiMPTAIj9i4OBmGd5qwTgggu4WREUIY1vP6NzVjgmqP6NWR_n1odCauNuSwz5VBCNHzorKOw0',
    );

    debugPrint('FCM Token: $token');
  } catch (e) {
    debugPrint('FCM error: $e');
  }
}

Future<void> _initBackgroundSdkServices() async {
  try {
    await Firebase.initializeApp(
      options: DefaultFirebaseOptions.currentPlatform,
    );
  } catch (e) {
    debugPrint('Firebase init background error: $e');
  }

  try {
    Stripe.publishableKey =
        'pk_test_51TRZQcC2PJj8GFRJu9id3IBbT4rqMSDpGmcCQLRKVO5q1BdkMOXwFuRm9CrsIxfAchZKc6xEKRF3B7P0ByyJbSWe007itj8oW7';
    await Stripe.instance.applySettings();
  } catch (e) {
    debugPrint('Stripe applySettings background error: $e');
  }
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  await SharedPreferencesHelper.init();

  // Launch external SDKs non-blocking so frame 1 paints immediately without jitter
  _initBackgroundSdkServices();

  runApp(
    MultiProvider(
      providers: [
        ChangeNotifierProvider(
          create: (_) => VoiceProvider(),
        ),
        ChangeNotifierProvider(
          create: (_) => CurrencyProvider(),
        ),
        ChangeNotifierProvider(
          create: (_) => ProductProvider(),
        ),
        ChangeNotifierProvider(
          create: (_) => CartProvider(),
        ),
        ChangeNotifierProvider(
          create: (_) => ShopStateProvider(),
        ),
        ChangeNotifierProvider(
          create: (_) => AuthProvider()..tryAutoLogin(),
        ),
        ChangeNotifierProvider(
          create: (_) => ThemeProvider(),
        ),
      ],
      child: const PenguinStoreApp(),
    ),
  );
}

class PenguinStoreApp extends StatelessWidget {
  const PenguinStoreApp({super.key});

  @override
  Widget build(BuildContext context) {
    return _AuthSessionSyncBridge(
      child: Consumer<ThemeProvider>(
        builder: (context, themeProvider, child) {
          return MaterialApp.router(
            title: 'Penguin Store',
            debugShowCheckedModeBanner: false,
            scaffoldMessengerKey: rootScaffoldMessengerKey,
            routerConfig: appRouter,
            theme: ThemeProvider.lightTheme(),
            darkTheme: ThemeProvider.darkTheme(),
            themeMode: themeProvider.themeMode,
            builder: (context, child) {
              return Stack(
                children: [
                  ?child,
                  const GlobalVoiceOverlay(),
                ],
              );
            },
          );
        },
      ),
    );
  }
}

class _AuthSessionSyncBridge extends StatefulWidget {
  final Widget child;
  const _AuthSessionSyncBridge({required this.child});

  @override
  State<_AuthSessionSyncBridge> createState() =>
      _AuthSessionSyncBridgeState();
}

class _AuthSessionSyncBridgeState extends State<_AuthSessionSyncBridge> {
  String? _lastSyncedToken;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final auth = context.watch<AuthProvider>();
    final token = auth.isAuthenticated ? auth.token : null;

    if (token != null && token.isNotEmpty && token != _lastSyncedToken) {
      _lastSyncedToken = token;
      final email = auth.userEmail;
      final mergeGuest = auth.consumeInteractiveLoginFlag();
      Future.microtask(() async {
        if (!mounted) return;
        final recovered = await StripePaymentService.recoverPendingSessionIfAny();
        if (!mounted) return;
        if (recovered != null && recovered['paid'] == true) {
          await context.read<CartProvider>().clearLocalAndSync();
        } else {
          await context.read<CartProvider>().syncWithServer(
                mergeGuestAdditions: mergeGuest,
              );
        }
        if (!mounted) return;
        context.read<ShopStateProvider>().syncFromServer(userEmail: email);
      });
    } else if (!auth.isAuthenticated && _lastSyncedToken != null) {
      _lastSyncedToken = null;
      Future.microtask(() {
        if (!mounted) return;
        context.read<CartProvider>().clearLocalSession();
        context.read<ShopStateProvider>().clearPrivateSessionData();
        context.read<ProductProvider>().clearUserRecommendations();
      });
    }
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
