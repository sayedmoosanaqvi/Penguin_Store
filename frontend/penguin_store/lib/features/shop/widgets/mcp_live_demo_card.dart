import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:penguin_store/config/api_config.dart';
import 'package:penguin_store/core/services/secure_storage_service.dart';

class _DemoStep {
  final String title;
  final String detail;
  final int? latencyMs;
  final bool ok;

  const _DemoStep(this.title, this.detail, {this.latencyMs, this.ok = true});
}

/// One-click walkthrough of the MCP server: discovery, a tool call with a freshly
/// minted SHA-256 hashed key, and the resulting audit log row.
class McpLiveDemoCard extends StatefulWidget {
  const McpLiveDemoCard({super.key, this.onFinished});

  final VoidCallback? onFinished;

  @override
  State<McpLiveDemoCard> createState() => _McpLiveDemoCardState();
}

class _McpLiveDemoCardState extends State<McpLiveDemoCard> {
  static const _timeout = Duration(seconds: 25);

  final List<_DemoStep> _steps = [];
  bool _running = false;

  String get _base => ApiConfig.baseUrl.replaceFirst(RegExp(r'/$'), '');

  void _add(_DemoStep step) {
    if (mounted) setState(() => _steps.add(step));
  }

  Future<(http.Response, int)> _rpc(
    String method,
    Map<String, dynamic>? params, {
    String? bearer,
  }) async {
    final watch = Stopwatch()..start();
    final response = await http
        .post(
          Uri.parse('$_base/mcp'),
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'MCP-Protocol-Version': '2026-07-28',
            if (bearer != null) 'Authorization': 'Bearer $bearer',
          },
          body: jsonEncode({
            'jsonrpc': '2.0',
            'id': 'demo-${watch.hashCode}',
            'method': method,
            'params': ?params,
          }),
        )
        .timeout(_timeout);
    return (response, watch.elapsedMilliseconds);
  }

  Future<void> _run() async {
    setState(() {
      _running = true;
      _steps.clear();
    });

    int? keyId;
    try {
      final (listRes, listMs) = await _rpc('tools/list', null);
      final tools = (jsonDecode(listRes.body)['result']?['tools'] as List?) ?? [];
      _add(_DemoStep(
        'tools/list',
        '${tools.length} tools advertised with JSON Schema inputs',
        latencyMs: listMs,
        ok: listRes.statusCode == 200,
      ));

      final headers = await SecureStorageService.jsonHeaders();
      String? apiKey;
      if (headers.containsKey('Authorization')) {
        final watch = Stopwatch()..start();
        final keyRes = await http
            .post(
              Uri.parse('$_base/api/v1/mcp/keys'),
              headers: headers,
              body: jsonEncode({
                'name': 'Live demo (auto-revoked)',
                'scopes': ['catalog:read'],
                'expires_in_days': 1,
              }),
            )
            .timeout(_timeout);
        final body = jsonDecode(keyRes.body) as Map<String, dynamic>;
        if (keyRes.statusCode == 201) {
          apiKey = body['key'] as String?;
          keyId = body['id'] as int?;
          _add(_DemoStep(
            'Scoped API key minted',
            '${body['prefix']}… · scope catalog:read · only its SHA-256 hash is stored',
            latencyMs: watch.elapsedMilliseconds,
          ));
        } else {
          _add(_DemoStep('Scoped API key', '${body['detail']}', ok: false));
        }
      } else {
        _add(const _DemoStep(
          'Scoped API key',
          'Sign in to include key minting. Running the call anonymously.',
        ));
      }

      final (callRes, callMs) = await _rpc(
        'tools/call',
        {
          'name': 'search_catalog',
          'arguments': {'query': 'headphones', 'limit': 3},
        },
        bearer: apiKey,
      );
      final decoded = jsonDecode(callRes.body) as Map<String, dynamic>;
      final products =
          (decoded['result']?['structuredContent']?['products'] as List?) ?? [];
      _add(_DemoStep(
        'tools/call search_catalog',
        decoded['error'] != null
            ? '${decoded['error']['message']}'
            : products.map((p) => '${p['name']} (\$${p['price']})').join(' · '),
        latencyMs: callMs,
        ok: callRes.statusCode == 200 && decoded['error'] == null,
      ));

      final watch = Stopwatch()..start();
      final audit = await http
          .get(Uri.parse('$_base/api/v1/mcp/telemetry'), headers: headers)
          .timeout(_timeout);
      final rows =
          (jsonDecode(audit.body)['recent_invocations'] as List?) ?? [];
      final latest = rows.cast<Map>().firstWhere(
            (r) => r['tool_name'] == 'search_catalog',
            orElse: () => const {},
          );
      _add(_DemoStep(
        'mcp_audit_logs',
        latest.isEmpty
            ? 'The audit row is written in the background; refresh telemetry.'
            : '${latest['tool_name']} · ${latest['principal_type']} · '
                'server ${latest['latency_ms']} ms · success ${latest['success']}',
        latencyMs: watch.elapsedMilliseconds,
      ));
    } catch (_) {
      _add(const _DemoStep(
        'Demo interrupted',
        'The server did not answer in time. It may be waking up; try again.',
        ok: false,
      ));
    } finally {
      if (keyId != null) {
        try {
          await http
              .delete(
                Uri.parse('$_base/api/v1/mcp/keys/$keyId'),
                headers: await SecureStorageService.jsonHeaders(),
              )
              .timeout(_timeout);
          _add(const _DemoStep('Demo key revoked', 'It can no longer be used.'));
        } catch (_) {
          _add(const _DemoStep(
              'Demo key', 'Could not revoke it; it expires in one day.',
              ok: false));
        }
      }
      if (mounted) {
        setState(() => _running = false);
        widget.onFinished?.call();
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: colors.surfaceContainerLowest,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: colors.primary.withValues(alpha: 0.35)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 12,
            runSpacing: 10,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              FilledButton.icon(
                onPressed: _running ? null : _run,
                icon: _running
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.play_circle_fill_rounded),
                label: const Text('Run Live Demo Query'),
              ),
              Text(
                'tools/list → scoped key → tools/call → audit log, against the live database.',
                style: TextStyle(fontSize: 12.5, color: colors.onSurfaceVariant),
              ),
            ],
          ),
          for (final step in _steps)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    step.ok ? Icons.check_circle_rounded : Icons.error_rounded,
                    size: 18,
                    color: step.ok ? const Color(0xFF16A34A) : colors.error,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          step.latencyMs == null
                              ? step.title
                              : '${step.title} · ${step.latencyMs} ms',
                          style: const TextStyle(
                              fontWeight: FontWeight.w800, fontSize: 13),
                        ),
                        SelectableText(
                          step.detail,
                          style: TextStyle(
                              fontSize: 12, color: colors.onSurfaceVariant),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
