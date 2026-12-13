import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:http/http.dart' as http;
import 'package:url_launcher/url_launcher.dart';

import 'package:penguin_store/config/api_config.dart';
import 'package:penguin_store/core/services/secure_storage_service.dart';

/// Penguin Pro: live plan price, membership status, and Stripe checkout / billing portal.
class PremiumSubscriptionScreen extends StatefulWidget {
  const PremiumSubscriptionScreen({super.key});

  @override
  State<PremiumSubscriptionScreen> createState() =>
      _PremiumSubscriptionScreenState();
}

class _PremiumSubscriptionScreenState extends State<PremiumSubscriptionScreen> {
  static const _perks = [
    (
      Icons.local_shipping_rounded,
      'Priority Express Handling included',
      'The express add-on fee is removed by the server at checkout.',
    ),
    (
      Icons.api_rounded,
      'Enterprise Procurement API',
      '10,000 MCP tool calls a day and the b2b:write scope for wholesale RFQs.',
    ),
    (
      Icons.verified_rounded,
      'Pro buyer badge on B2B quotes',
      'Your wholesale requests are marked as coming from a Pro member.',
    ),
  ];

  Map<String, dynamic>? _plan;
  Map<String, dynamic>? _status;
  bool _signedIn = false;
  bool _loading = true;
  bool _redirecting = false;
  String? _message;

  String get _base => ApiConfig.baseUrl.replaceFirst(RegExp(r'/$'), '');

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<Map<String, dynamic>?> _getJson(
      String path, Map<String, String> headers) async {
    try {
      final res = await http
          .get(Uri.parse('$_base$path'), headers: headers)
          .timeout(const Duration(seconds: 25));
      if (res.statusCode != 200) return null;
      return jsonDecode(res.body) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  Future<void> _load() async {
    final headers = await SecureStorageService.jsonHeaders();
    final signedIn = headers.containsKey('Authorization');
    final results = await Future.wait([
      _getJson('/api/premium-subscriptions/plan', headers),
      signedIn
          ? _getJson('/api/premium-3d/me', headers)
          : Future<Map<String, dynamic>?>.value(null),
    ]);
    if (!mounted) return;
    setState(() {
      _signedIn = signedIn;
      _plan = results[0];
      _status = results[1];
      _loading = false;
    });
  }

  Future<void> _openBilling(String path) async {
    setState(() {
      _redirecting = true;
      _message = null;
    });
    try {
      final res = await http
          .post(
            Uri.parse('$_base$path'),
            headers: await SecureStorageService.jsonHeaders(),
            body: jsonEncode({
              'frontend_origin': kIsWeb ? Uri.base.origin : null,
            }),
          )
          .timeout(const Duration(seconds: 25));
      final body = jsonDecode(res.body) as Map<String, dynamic>;
      final url = Uri.tryParse('${body['url'] ?? ''}');
      if (res.statusCode != 200 ||
          url == null ||
          url.scheme != 'https' ||
          !url.host.endsWith('.stripe.com')) {
        throw Exception(body['detail'] ?? 'Billing is unavailable.');
      }
      await launchUrl(url, webOnlyWindowName: '_self');
    } catch (e) {
      if (mounted) {
        setState(() => _message = e.toString().replaceFirst('Exception: ', ''));
      }
    } finally {
      if (mounted) setState(() => _redirecting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final isMember = _status?['is_premium'] == true;
    final price = _plan?['monthly_price'] as num?;
    final billingReady = _plan?['billing_configured'] == true;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Penguin Pro',
            style: TextStyle(fontWeight: FontWeight.w800)),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_rounded),
          onPressed: () => context.canPop() ? context.pop() : context.go('/'),
        ),
      ),
      body: SafeArea(
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : SingleChildScrollView(
                padding: const EdgeInsets.all(20),
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 640),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          price == null
                              ? 'Monthly membership'
                              : '\$${price.toStringAsFixed(2)} / month',
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                              fontSize: 30, fontWeight: FontWeight.w900),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          isMember
                              ? 'Your membership is active.'
                              : 'Billed securely by Stripe. Cancel any time.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: colors.onSurfaceVariant),
                        ),
                        const SizedBox(height: 20),
                        Card(
                          child: Column(
                            children: [
                              for (final perk in _perks)
                                ListTile(
                                  leading: Icon(perk.$1, color: colors.primary),
                                  title: Text(perk.$2,
                                      style: const TextStyle(
                                          fontWeight: FontWeight.w700)),
                                  subtitle: Text(perk.$3),
                                ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 20),
                        if (!_signedIn)
                          FilledButton(
                            onPressed: () => context.push('/login'),
                            child: const Text('Sign in to subscribe'),
                          )
                        else if (isMember)
                          OutlinedButton(
                            onPressed: _redirecting
                                ? null
                                : () => _openBilling(
                                    '/api/premium-subscriptions/portal'),
                            child: const Text('Manage billing'),
                          )
                        else
                          FilledButton(
                            onPressed: _redirecting || !billingReady
                                ? null
                                : () => _openBilling(
                                    '/api/premium-subscriptions/checkout'),
                            child: Text(billingReady
                                ? 'Subscribe with Stripe'
                                : 'Subscription billing is not configured'),
                          ),
                        if (_message != null)
                          Padding(
                            padding: const EdgeInsets.only(top: 12),
                            child: Text(_message!,
                                textAlign: TextAlign.center,
                                style: TextStyle(color: colors.error)),
                          ),
                      ],
                    ),
                  ),
                ),
              ),
      ),
    );
  }
}
