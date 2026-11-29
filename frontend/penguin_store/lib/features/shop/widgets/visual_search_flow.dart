import 'package:flutter/material.dart';

import 'package:penguin_store/features/shop/screens/visual_search_results_screen.dart';
import 'package:penguin_store/features/shop/services/visual_search_service.dart';
import 'package:penguin_store/features/shop/widgets/multimodal_search_sheet.dart';
import 'package:penguin_store/features/shop/widgets/visual_camera_capture_modal.dart';

/// Full Camera/Gallery -> Visual Search flow shared by the Homepage and Discover
/// search bars: (1) live camera modal, (2) "Analyzing…" dialog, (3) results screen.
Future<void> launchVisualCameraSearch(
  BuildContext context, {
  VisualSearchService? service,
  String initialQuery = '',
  ValueChanged<bool>? onBusyChanged,
}) async {
  final svc = service ?? VisualSearchService();
  final res = await openVisualCameraSearch(context, service: svc);
  if (!context.mounted || res == null) return;

  if (res.openMultimodal) {
    await showMultimodalSearchSheet(context, initialQuery: initialQuery);
    return;
  }
  final picked = res.image;
  if (picked == null) return;

  onBusyChanged?.call(true);
  try {
    await runVisualSearchFlow(context, picked, service: svc);
  } finally {
    onBusyChanged?.call(false);
  }
}

/// Shows the "Analyzing your photo…" dialog, runs the backend search, and pushes
/// [VisualSearchResultsScreen]. Never throws; failures surface as a SnackBar.
Future<void> runVisualSearchFlow(
  BuildContext context,
  PickedSearchImage picked, {
  VisualSearchService? service,
}) async {
  final svc = service ?? VisualSearchService();
  final navigator = Navigator.of(context, rootNavigator: true);
  final messenger = ScaffoldMessenger.of(context);
  final errorColor = Theme.of(context).colorScheme.error;
  var dialogVisible = true;

  showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (dialogContext) {
      return PopScope(
        canPop: false,
        child: AlertDialog(
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(15),
          ),
          content: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: Image.memory(
                  picked.bytes,
                  width: 46,
                  height: 46,
                  fit: BoxFit.cover,
                ),
              ),
              const SizedBox(width: 14),
              const SizedBox(
                width: 22,
                height: 22,
                child: CircularProgressIndicator(strokeWidth: 2.5),
              ),
              const SizedBox(width: 14),
              const Flexible(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Analyzing your photo...',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    SizedBox(height: 2),
                    Text(
                      'Matching Penguin Store catalog via AI Vision & RRF',
                      style: TextStyle(fontSize: 11),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      );
    },
  ).then((_) => dialogVisible = false);

  void closeDialog() {
    if (dialogVisible) {
      navigator.pop();
      dialogVisible = false;
    }
  }

  try {
    final result = await svc.searchWithImageBytes(
      picked.bytes,
      filename: picked.filename,
    );
    if (!context.mounted) {
      closeDialog();
      return;
    }
    closeDialog();

    if (result.isError) {
      messenger.showSnackBar(
        SnackBar(content: Text(result.message), backgroundColor: errorColor),
      );
      return;
    }

    if (result.matches.isEmpty) {
      messenger.showSnackBar(SnackBar(content: Text(result.message)));
    }

    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => VisualSearchResultsScreen(
          matches: result.matches,
          queryImageBytes: result.queryImageBytes ?? picked.bytes,
          analysis: result.analysis,
          statusMessage: result.message,
        ),
      ),
    );
  } catch (e) {
    closeDialog();
    messenger.showSnackBar(
      SnackBar(
        content: Text('Visual search failed: $e'),
        backgroundColor: errorColor,
      ),
    );
  }
}
