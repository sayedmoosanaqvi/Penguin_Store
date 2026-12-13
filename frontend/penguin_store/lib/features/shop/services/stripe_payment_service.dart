import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import 'package:penguin_store/config/api_config.dart';
import 'package:penguin_store/core/services/secure_storage_service.dart';

class StripePaymentService {
  static const String _pendingSessionKey = 'pending_stripe_session_id';
  static const String _pendingOrderKey = 'pending_stripe_order_id';
  static const String _pendingReceiptKey = 'pending_stripe_receipt_token';

  static String get _baseUrl =>
      ApiConfig.baseUrl.replaceFirst(RegExp(r'/$'), '');

  /// Resolves the current frontend origin + base-href path (e.g. `/Penguin_Store` on GitHub Pages)
  /// so Stripe redirects back to the exact app URL.
  static String _resolveFrontendOrigin() {
    if (!kIsWeb) return 'http://localhost:8080';
    final origin = Uri.base.origin;
    final path = Uri.base.path.replaceAll(RegExp(r'/$'), '');
    if (path.isNotEmpty && path != '/') {
      return '$origin$path';
    }
    return origin;
  }

  /// Extracts `session_id`, `order_id`, and `receipt_token` from GoRouter state,
  /// browser `Uri.base.queryParameters`, or hash fragment query parameters.
  static ({String? sessionId, int? orderId, String? receiptToken})
      extractRedirectParams({
    String? routeSessionId,
    int? routeOrderId,
    String? routeReceiptToken,
  }) {
    String? sid =
        (routeSessionId != null && routeSessionId.trim().isNotEmpty)
            ? routeSessionId.trim()
            : null;
    int? oid = routeOrderId;
    String? rtok =
        (routeReceiptToken != null && routeReceiptToken.trim().isNotEmpty)
            ? routeReceiptToken.trim()
            : null;

    if (kIsWeb) {
      final baseParams = Uri.base.queryParameters;
      sid ??= baseParams['session_id']?.trim();
      oid ??= int.tryParse(baseParams['order_id'] ?? '');
      rtok ??= baseParams['receipt_token']?.trim();

      final frag = Uri.base.fragment;
      final qIdx = frag.indexOf('?');
      if (qIdx != -1 && qIdx + 1 < frag.length) {
        final fragParams = Uri.splitQueryString(frag.substring(qIdx + 1));
        sid ??= fragParams['session_id']?.trim();
        oid ??= int.tryParse(fragParams['order_id'] ?? '');
        rtok ??= fragParams['receipt_token']?.trim();
      }
    }

    if (sid != null && (sid.isEmpty || sid.contains('CHECKOUT_SESSION_ID'))) {
      sid = null;
    }
    return (sessionId: sid, orderId: oid, receiptToken: rtok);
  }

  static Future<void> _savePendingSessionPrefs({
    required String sessionId,
    required int orderId,
    String? receiptToken,
  }) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_pendingSessionKey, sessionId);
      await prefs.setInt(_pendingOrderKey, orderId);
      if (receiptToken != null && receiptToken.isNotEmpty) {
        await prefs.setString(_pendingReceiptKey, receiptToken);
      }
    } catch (_) {}
  }

  static Future<void> clearPendingSessionPrefs() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove(_pendingSessionKey);
      await prefs.remove(_pendingOrderKey);
      await prefs.remove(_pendingReceiptKey);
    } catch (_) {}
  }

  static Future<({String? sessionId, int? orderId, String? receiptToken})>
      getSavedPendingSessionPrefs() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final sid = prefs.getString(_pendingSessionKey)?.trim();
      final oid = prefs.getInt(_pendingOrderKey);
      final rtok = prefs.getString(_pendingReceiptKey)?.trim();
      return (
        sessionId: (sid != null && sid.isNotEmpty) ? sid : null,
        orderId: oid,
        receiptToken: (rtok != null && rtok.isNotEmpty) ? rtok : null,
      );
    } catch (_) {
      return (sessionId: null, orderId: null, receiptToken: null);
    }
  }

  /// Auto-recovers any unverified `pending_stripe_session_id` if the customer
  /// closed the tab during redirect and later opened Home or Order Tracking.
  static Future<Map<String, dynamic>?> recoverPendingSessionIfAny() async {
    final saved = await getSavedPendingSessionPrefs();
    final sid = saved.sessionId;
    if (sid == null || sid.isEmpty) return null;
    try {
      final res = await verifyCheckoutSession(
        sessionId: sid,
        orderId: saved.orderId,
      );
      if (res['paid'] == true ||
          res['checkout_status'] == 'expired' ||
          res['payment_status'] == 'cancelled') {
        await clearPendingSessionPrefs();
      }
      return res;
    } catch (_) {
      return null;
    }
  }

  /// Creates a Stripe Checkout Session for [orderId] and redirects the browser
  /// (or opens the external browser on mobile) to Stripe's hosted payment page.
  static String _receiptKey(int orderId) => 'order_receipt_token_$orderId';

  /// Kept per order so a signed-out buyer can still cancel or retry their own payment.
  static Future<String?> _rememberedReceipt(int orderId) async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_receiptKey(orderId));
  }

  static Future<void> startCheckout({
    required int orderId,
    String currency = 'usd',
    String? idempotencyKey,
    String? receiptToken,
  }) async {
    final prefs = await SharedPreferences.getInstance();
    if (receiptToken != null && receiptToken.isNotEmpty) {
      await prefs.setString(_receiptKey(orderId), receiptToken);
    }
    final ownershipToken = await _rememberedReceipt(orderId);
    final idem = (idempotencyKey != null && idempotencyKey.trim().isNotEmpty)
        ? idempotencyKey.trim()
        : 'order-session-$orderId-${DateTime.now().millisecondsSinceEpoch ~/ 5000}';
    final token = (await SecureStorageService.getToken())?.trim();
    final response = await http
        .post(
          Uri.parse('$_baseUrl/api/v1/stripe/create-checkout-session'),
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Idempotency-Key': idem,
            if (token != null && token.isNotEmpty)
              'Authorization': 'Bearer $token',
          },
          body: jsonEncode({
            'order_id': orderId,
            'currency': currency,
            'receipt_token': ?ownershipToken,
            'frontend_origin': _resolveFrontendOrigin(),
          }),
        )
        .timeout(const Duration(seconds: 25));

    if (response.statusCode != 200) {
      String detail = 'Unable to create Stripe Checkout Session.';
      try {
        final decoded = jsonDecode(response.body);
        if (decoded is Map && decoded['detail'] is String) {
          detail = decoded['detail'] as String;
        }
      } catch (_) {}
      throw Exception(detail);
    }

    final data = jsonDecode(response.body);
    if (data is! Map) {
      throw Exception('Invalid Stripe checkout response.');
    }

    final sessionId = (data['session_id'] ?? '').toString().trim();
    final sessionReceipt = (data['receipt_token'] ?? '').toString().trim();
    if (sessionId.isNotEmpty) {
      await _savePendingSessionPrefs(
        sessionId: sessionId,
        orderId: orderId,
        receiptToken: sessionReceipt,
      );
    }

    final checkoutUrl =
        (data['checkout_url'] ?? data['url'] ?? '').toString().trim();
    final uri = Uri.tryParse(checkoutUrl);

    if (uri == null ||
        uri.scheme != 'https' ||
        !(uri.host == 'checkout.stripe.com' ||
            uri.host.endsWith('.checkout.stripe.com'))) {
      throw Exception('Invalid Stripe Checkout URL.');
    }

    final launched = await launchUrl(
      uri,
      mode: kIsWeb
          ? LaunchMode.platformDefault
          : LaunchMode.externalApplication,
      webOnlyWindowName: '_self',
    );

    if (!launched) {
      throw Exception('Unable to open Stripe Checkout.');
    }
  }

  /// Calls the backend to verify a completed Stripe Checkout Session,
  /// triggering idempotent order fulfillment, stock deduction, cart clear, and email.
  static Future<Map<String, dynamic>> verifyCheckoutSession({
    required String sessionId,
    int? orderId,
  }) async {
    final token = (await SecureStorageService.getToken())?.trim();
    final headers = <String, String>{
      'Accept': 'application/json',
      'Content-Type': 'application/json',
      if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
    };

    final uri = Uri.parse(
      '$_baseUrl/api/v1/stripe/verify-session/${Uri.encodeComponent(sessionId)}'
      '${orderId != null ? '?order_id=$orderId' : ''}',
    );
    http.Response res = await http
        .post(
          uri,
          headers: headers,
          body: jsonEncode({
            'session_id': sessionId,
            'order_id': ?orderId,
          }),
        )
        .timeout(const Duration(seconds: 25));

    if (res.statusCode == 405 || res.statusCode == 404) {
      res = await http
          .get(uri, headers: headers)
          .timeout(const Duration(seconds: 25));
    }

    if (res.statusCode != 200) {
      throw Exception('Unable to verify Stripe payment session.');
    }
    final decoded = Map<String, dynamic>.from(jsonDecode(res.body) as Map);
    if (decoded['paid'] == true) {
      await clearPendingSessionPrefs();
    }
    return decoded;
  }

  /// Marks an unpaid `pending_payment` Stripe draft as `cancelled` without clearing the cart.
  static Future<void> cancelPendingOrder(int orderId) async {
    await clearPendingSessionPrefs();
    if (orderId <= 0) return;
    try {
      final token = (await SecureStorageService.getToken())?.trim();
      final receipt = await _rememberedReceipt(orderId);
      await http
          .post(
            Uri.parse('$_baseUrl/api/v1/stripe/cancel-order/$orderId').replace(
              queryParameters: receipt == null ? null : {'receipt_token': receipt},
            ),
            headers: {
              'Accept': 'application/json',
              if (token != null && token.isNotEmpty)
                'Authorization': 'Bearer $token',
            },
          )
          .timeout(const Duration(seconds: 12));
    } catch (_) {}
  }

  /// Fetches an order record directly by ID using anti-IDOR JWT + receipt_token.
  static Future<Map<String, dynamic>?> fetchOrderDetail(
    int orderId, {
    String? receiptToken,
  }) async {
    try {
      final token = (await SecureStorageService.getToken())?.trim();
      final headers = <String, String>{
        'Accept': 'application/json',
        if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
      };
      final cleanReceipt = receiptToken?.trim() ?? '';
      final uri = Uri.parse('$_baseUrl/api/orders/detail/$orderId').replace(
        queryParameters: cleanReceipt.isNotEmpty
            ? {'receipt_token': cleanReceipt}
            : null,
      );
      final res = await http
          .get(uri, headers: headers)
          .timeout(const Duration(seconds: 15));
      if (res.statusCode != 200) return null;
      final data = jsonDecode(res.body);
      if (data is Map && data['order'] is Map) {
        return Map<String, dynamic>.from(data['order'] as Map);
      }
    } catch (_) {}
    return null;
  }
}
