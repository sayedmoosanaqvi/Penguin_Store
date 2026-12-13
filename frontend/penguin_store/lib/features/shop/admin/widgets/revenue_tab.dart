import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:penguin_store/config/api_config.dart';
import 'package:penguin_store/core/services/secure_storage_service.dart';

/// Revenue streams and unit economics, read from `/api/v1/admin/revenue`.
class AdminRevenueTab extends StatefulWidget {
  const AdminRevenueTab({super.key});

  @override
  State<AdminRevenueTab> createState() => _AdminRevenueTabState();
}

class _AdminRevenueTabState extends State<AdminRevenueTab> {
  Map<String, dynamic>? _data;
  String? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final base = ApiConfig.baseUrl.replaceFirst(RegExp(r'/$'), '');
      final res = await http
          .get(Uri.parse('$base/api/v1/admin/revenue'),
              headers: await SecureStorageService.jsonHeaders())
          .timeout(const Duration(seconds: 40));
      if (res.statusCode != 200) {
        throw Exception('HTTP ${res.statusCode}');
      }
      if (!mounted) return;
      setState(() => _data = jsonDecode(res.body) as Map<String, dynamic>);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Could not load revenue data. $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Map<String, dynamic> _map(Object? value) =>
      value is Map ? Map<String, dynamic>.from(value) : <String, dynamic>{};

  String _money(Object? value) =>
      value is num ? '\$${value.toStringAsFixed(2)}' : 'n/a';

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    final data = _data;
    if (data == null) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(_error ?? 'No data.'),
            const SizedBox(height: 12),
            FilledButton(onPressed: _load, child: const Text('Retry')),
          ],
        ),
      );
    }

    final colors = Theme.of(context).colorScheme;
    final streams = _map(data['streams']);
    final split = _map(data['payment_split']);
    final stripe = _map(split['STRIPE']);
    final cod = _map(split['COD']);
    final pipeline = _map(data['rfq_pipeline']);
    final subs = _map(data['subscriptions']);
    final mcp = _map(data['mcp_api']);
    final unavailable = (data['unavailable_sources'] as List?) ?? const [];

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1120),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Expanded(
                      child: Text(
                        'Revenue & Monetization Overview',
                        style: TextStyle(
                            fontSize: 20, fontWeight: FontWeight.w800),
                      ),
                    ),
                    IconButton(
                      tooltip: 'Refresh',
                      onPressed: _load,
                      icon: const Icon(Icons.refresh_rounded),
                    ),
                  ],
                ),
                Text(
                  'Live Supabase rows · paid and confirmed orders only · Stripe mode: ${data['stripe_mode']}',
                  style: TextStyle(
                      fontSize: 12.5, color: colors.onSurfaceVariant),
                ),
                if (unavailable.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text(
                      'Unavailable right now: ${unavailable.join(', ')}',
                      style: TextStyle(color: colors.error, fontSize: 12.5),
                    ),
                  ),
                const SizedBox(height: 16),
                _grid(colors, [
                  ('Gross merchandise value', _money(data['gmv'])),
                  ('Paid orders', '${data['paid_orders']}'),
                  ('Average order value', _money(data['average_order_value'])),
                  (
                    'Stripe (${stripe['orders'] ?? 0} orders)',
                    _money(stripe['revenue'])
                  ),
                  (
                    'Cash on delivery (${cod['orders'] ?? 0} orders)',
                    _money(cod['revenue'])
                  ),
                ]),
                _title('Revenue streams'),
                _grid(colors, [
                  ('B2C retail merchandise', _money(streams['b2c_merchandise'])),
                  (
                    'B2B bulk merchandise (10+ units)',
                    _money(streams['b2b_bulk_merchandise'])
                  ),
                  ('Add-on upsells', _money(streams['addon_upsells'])),
                  (
                    'Active Pro subscriptions',
                    '${subs['active'] ?? 0}'
                  ),
                  (
                    'Monthly recurring revenue',
                    subs['monthly_recurring_revenue'] == null
                        ? 'Price not set'
                        : _money(subs['monthly_recurring_revenue'])
                  ),
                ]),
                _title('B2B quote (RFQ) pipeline'),
                _grid(colors, [
                  for (final status in const [
                    'Pending',
                    'Quoted',
                    'Approved',
                    'Rejected'
                  ])
                    (
                      '$status · ${_map(pipeline[status])['count'] ?? 0} quotes',
                      _money(_map(pipeline[status])['value'])
                    ),
                ]),
                _title('Metered MCP API (tool calls)'),
                _grid(colors, [
                  ('Last 24 hours', '${mcp['tool_calls_24h'] ?? 0}'),
                  ('Last 30 days', '${mcp['tool_calls_30d'] ?? 0}'),
                  ('All time', '${mcp['tool_calls_total'] ?? 0}'),
                ]),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Widget _title(String text) => Padding(
        padding: const EdgeInsets.only(top: 22, bottom: 10),
        child: Text(text,
            style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
      );

  Widget _grid(ColorScheme colors, List<(String, String)> items) {
    return Wrap(
      spacing: 14,
      runSpacing: 14,
      children: [
        for (final item in items)
          Container(
            width: 260,
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: colors.surfaceContainerLowest,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(
                  color: colors.outlineVariant.withValues(alpha: 0.5)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(item.$2,
                    style: const TextStyle(
                        fontSize: 22, fontWeight: FontWeight.w900)),
                const SizedBox(height: 4),
                Text(item.$1,
                    style: TextStyle(
                        fontSize: 12.5, color: colors.onSurfaceVariant)),
              ],
            ),
          ),
      ],
    );
  }
}
