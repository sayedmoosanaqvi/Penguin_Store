import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:http/http.dart' as http;
import 'package:penguin_store/config/api_config.dart';
import 'package:penguin_store/core/services/secure_storage_service.dart';

/// Metered API plan tiers with the signed-in user's live usage from the audit log.
class McpPlanCard extends StatefulWidget {
  const McpPlanCard({super.key});

  @override
  State<McpPlanCard> createState() => _McpPlanCardState();
}

class _McpPlanCardState extends State<McpPlanCard> {
  static const _tiers = [
    (
      id: 'sandbox',
      name: 'Free Sandbox',
      limit: '100 tool calls / day',
      scopes: 'catalog:read, commerce:write',
      requires: 'Any account',
    ),
    (
      id: 'enterprise',
      name: 'Enterprise Procurement API',
      limit: '10,000 tool calls / day',
      scopes: 'adds b2b:write (file wholesale RFQs)',
      requires: 'Penguin Pro subscription',
    ),
  ];

  Map<String, dynamic>? _usage;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final headers = await SecureStorageService.jsonHeaders();
      if (!headers.containsKey('Authorization')) return;
      final base = ApiConfig.baseUrl.replaceFirst(RegExp(r'/$'), '');
      final res = await http
          .get(Uri.parse('$base/api/v1/mcp/usage'), headers: headers)
          .timeout(const Duration(seconds: 20));
      if (res.statusCode == 200 && mounted) {
        setState(() => _usage = jsonDecode(res.body) as Map<String, dynamic>);
      }
    } catch (_) {
      // Tiers stay visible without usage figures.
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final usage = _usage;
    final used = (usage?['used_today'] as num?)?.toInt() ?? 0;
    final limit = (usage?['daily_limit'] as num?)?.toInt() ?? 0;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('API Plans',
            style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
        const SizedBox(height: 10),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          children: [
            for (final tier in _tiers)
              Container(
                width: 300,
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: colors.surfaceContainerLowest,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    width: usage?['plan'] == tier.id ? 2 : 1,
                    color: usage?['plan'] == tier.id
                        ? colors.primary
                        : colors.outlineVariant,
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      usage?['plan'] == tier.id
                          ? '${tier.name} · your plan'
                          : tier.name,
                      style: const TextStyle(fontWeight: FontWeight.w800),
                    ),
                    const SizedBox(height: 6),
                    Text(tier.limit,
                        style: TextStyle(
                            color: colors.primary,
                            fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Text('${tier.scopes}\n${tier.requires}',
                        style: TextStyle(
                            fontSize: 12, color: colors.onSurfaceVariant)),
                  ],
                ),
              ),
          ],
        ),
        if (usage != null && limit > 0) ...[
          const SizedBox(height: 12),
          Text('Tool calls on your account today: $used (API-key limit $limit)',
              style: const TextStyle(fontSize: 13)),
          const SizedBox(height: 6),
          LinearProgressIndicator(value: (used / limit).clamp(0.0, 1.0)),
        ],
        const SizedBox(height: 8),
        TextButton.icon(
          onPressed: () => context.push('/premium'),
          icon: const Icon(Icons.workspace_premium_rounded, size: 18),
          label: const Text('See Penguin Pro'),
        ),
      ],
    );
  }
}
