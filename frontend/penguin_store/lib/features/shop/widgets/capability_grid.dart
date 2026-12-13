import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

/// Home entry points to the platform's engineering features.
class CapabilityGrid extends StatelessWidget {
  const CapabilityGrid({
    super.key,
    required this.onVisualSearch,
    required this.onVoice,
  });

  final VoidCallback onVisualSearch;
  final VoidCallback onVoice;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final items = <(IconData, String, String, VoidCallback)>[
      (
        Icons.center_focus_strong_rounded,
        'Visual Search',
        'Point your camera',
        onVisualSearch
      ),
      (Icons.mic_rounded, 'Voice Concierge', 'Speak to shop', onVoice),
      (
        Icons.smart_toy_rounded,
        'CTRL-X Agent',
        'Tool-traced answers',
        () => context.push('/ctrlx')
      ),
      (
        Icons.view_in_ar_rounded,
        '3D Showcase',
        'Rotate .glb models',
        () => context.push('/showcase-3d')
      ),
      (
        Icons.request_quote_rounded,
        'B2B Bulk & RFQ',
        'Up to 22% off at volume',
        () => context.push('/product/144')
      ),
      (
        Icons.verified_user_rounded,
        'Review Trust',
        'Fake-review scoring',
        () => context.push('/product/144')
      ),
      (
        Icons.hub_rounded,
        'MCP Agent Hub',
        'JSON-RPC 2.0 API',
        () => context.push('/mcp-hub')
      ),
      (
        Icons.workspace_premium_rounded,
        'Penguin Pro',
        'Perks and API plans',
        () => context.push('/premium')
      ),
    ];

    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final columns = constraints.maxWidth >= 720 ? 4 : 2;
          final width = (constraints.maxWidth - (columns - 1) * 8) / columns;
          return Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final item in items)
                SizedBox(
                  width: width,
                  child: Material(
                    color: colors.surface,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                      side: BorderSide(
                          color: colors.primary.withValues(alpha: 0.18)),
                    ),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(12),
                      onTap: item.$4,
                      child: Padding(
                        padding: const EdgeInsets.all(10),
                        child: Row(
                          children: [
                            Icon(item.$1, size: 20, color: colors.primary),
                            const SizedBox(width: 9),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    item.$2,
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: TextStyle(
                                      fontSize: 12,
                                      fontWeight: FontWeight.w800,
                                      color: colors.onSurface,
                                    ),
                                  ),
                                  Text(
                                    item.$3,
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: TextStyle(
                                      fontSize: 10,
                                      color: colors.onSurfaceVariant,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}
