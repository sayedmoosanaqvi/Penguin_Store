import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import 'package:penguin_store/core/services/live_camera/live_camera_controller.dart';
import 'package:penguin_store/features/shop/services/visual_search_service.dart';

/// Result of the camera step of Visual Search.
class CameraCaptureResult {
  final PickedSearchImage? image;

  /// User asked for the "Image + voice/text filters" hybrid sheet instead.
  final bool openMultimodal;

  const CameraCaptureResult.image(PickedSearchImage this.image)
      : openMultimodal = false;

  const CameraCaptureResult.multimodal()
      : image = null,
        openMultimodal = true;
}

/// Single entry point used by the Homepage AND Discover search bars.
///
/// * Web (desktop + mobile browsers): immediately opens the live
///   [VisualCameraCaptureModal] viewfinder (NOT a file dialog).
/// * Native Android/iOS: launches `ImageSource.camera` directly, and offers a
///   Gallery option if the user backs out of the camera.
Future<CameraCaptureResult?> openVisualCameraSearch(
  BuildContext context, {
  VisualSearchService? service,
}) async {
  final svc = service ?? VisualSearchService();

  if (LiveCameraController.isSupported) {
    return showDialog<CameraCaptureResult>(
      context: context,
      barrierDismissible: true,
      barrierColor: Colors.black.withValues(alpha: 0.82),
      useRootNavigator: true,
      builder: (_) => VisualCameraCaptureModal(service: svc),
    );
  }

  // ---- Native mobile: straight to the OS camera ----
  final picked = await svc.pickNativeCamera();
  if (picked != null) return CameraCaptureResult.image(picked);
  if (!context.mounted) return null;
  return _showNativeFallbackSheet(context, svc);
}

Future<CameraCaptureResult?> _showNativeFallbackSheet(
  BuildContext context,
  VisualSearchService svc,
) {
  return showModalBottomSheet<CameraCaptureResult>(
    context: context,
    showDragHandle: true,
    backgroundColor: const Color(0xFF121826),
    builder: (sheetCtx) {
      Future<void> pick(Future<PickedSearchImage?> Function() fn) async {
        final p = await fn();
        if (!sheetCtx.mounted) return;
        Navigator.of(sheetCtx).pop(
          p != null ? CameraCaptureResult.image(p) : null,
        );
      }

      return SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(12, 0, 12, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const ListTile(
                title: Text(
                  'Visual Search',
                  style: TextStyle(fontWeight: FontWeight.w800),
                ),
                subtitle: Text('Take a photo or choose one from your gallery.'),
              ),
              ListTile(
                leading: const Icon(Icons.photo_camera_outlined),
                title: const Text('Take a Photo'),
                onTap: () => pick(svc.pickNativeCamera),
              ),
              ListTile(
                leading: const Icon(Icons.photo_library_outlined),
                title: const Text('Upload from Gallery'),
                onTap: () =>
                    pick(() => svc.pickImageForSearch(ImageSource.gallery)),
              ),
              ListTile(
                leading: const Icon(Icons.auto_awesome_rounded),
                title: const Text('Image + Voice/Text Filters'),
                onTap: () => Navigator.of(sheetCtx)
                    .pop(const CameraCaptureResult.multimodal()),
              ),
            ],
          ),
        ),
      );
    },
  );
}

/// Sleek dark live-camera viewfinder (Web). Guarantees the webcam is released on
/// capture, cancel, `Escape`, backdrop tap, and widget `dispose()`.
class VisualCameraCaptureModal extends StatefulWidget {
  final VisualSearchService service;

  const VisualCameraCaptureModal({super.key, required this.service});

  @override
  State<VisualCameraCaptureModal> createState() =>
      _VisualCameraCaptureModalState();
}

class _VisualCameraCaptureModalState extends State<VisualCameraCaptureModal> {
  late final LiveCameraController _camera;
  bool _closing = false;
  bool _snapping = false;
  bool _pickingGallery = false;
  String? _inlineError;

  @override
  void initState() {
    super.initState();
    _camera = LiveCameraController()..onEscape = () => _close();
    _camera.addListener(_onCameraChanged);
    // Start after first frame so the HtmlElementView factory is registered.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) unawaited(_camera.start());
    });
  }

  void _onCameraChanged() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _camera.removeListener(_onCameraChanged);
    _camera.dispose(); // -> stop(): every MediaStreamTrack.stop()
    super.dispose();
  }

  void _close([CameraCaptureResult? result]) {
    if (_closing) return;
    _closing = true;
    _camera.stop(); // webcam light off BEFORE the route animates away
    if (mounted) Navigator.of(context).pop(result);
  }

  Future<void> _snap() async {
    if (_snapping || _closing) return;
    setState(() {
      _snapping = true;
      _inlineError = null;
    });
    try {
      final bytes = await _camera.snapJpeg(quality: 0.85, maxDimension: 1280);
      if (bytes == null || bytes.isEmpty) {
        if (mounted) {
          setState(() {
            _snapping = false;
            _inlineError = 'Camera is still warming up. Try again in a second.';
          });
        }
        return;
      }
      HapticFeedback.mediumImpact();
      _close(
        CameraCaptureResult.image(
          PickedSearchImage(bytes: bytes, filename: 'camera_capture.jpg'),
        ),
      );
    } catch (e) {
      debugPrint('Camera snap failed: $e');
      if (mounted) {
        setState(() {
          _snapping = false;
          _inlineError = 'Could not capture the frame. Please retry.';
        });
      }
    }
  }

  Future<void> _pickFromGallery() async {
    if (_pickingGallery || _closing) return;
    setState(() => _pickingGallery = true);
    // IMPORTANT: invoke the picker synchronously inside this click so the
    // browser's user-activation is not lost; then release the webcam.
    final pending = widget.service.pickImageForSearch(ImageSource.gallery);
    _camera.stop();
    final picked = await pending;
    if (!mounted) return;
    if (picked != null) {
      _close(CameraCaptureResult.image(picked));
      return;
    }
    // User cancelled the file dialog: resume the live preview.
    setState(() => _pickingGallery = false);
    unawaited(_camera.start());
  }

  Future<void> _retry() async {
    setState(() => _inlineError = null);
    await _camera.start();
  }

  @override
  Widget build(BuildContext context) {
    final size = MediaQuery.of(context).size;
    final isNarrow = size.width < 640;
    final status = _camera.status;
    final failed = status == LiveCameraStatus.denied ||
        status == LiveCameraStatus.unavailable ||
        status == LiveCameraStatus.insecure;

    return CallbackShortcuts(
      bindings: {
        const SingleActivator(LogicalKeyboardKey.escape): () => _close(),
      },
      child: Focus(
        autofocus: true,
        child: Dialog(
          backgroundColor: const Color(0xFF0A0E17),
          surfaceTintColor: Colors.transparent,
          insetPadding: EdgeInsets.symmetric(
            horizontal: isNarrow ? 10 : 28,
            vertical: isNarrow ? 12 : 24,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(22),
            side: BorderSide(color: Colors.white.withValues(alpha: 0.14)),
          ),
          child: ConstrainedBox(
            constraints: BoxConstraints(
              maxWidth: 760,
              maxHeight: size.height - 24,
            ),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  _header(),
                  const SizedBox(height: 12),
                  Flexible(
                    child: AspectRatio(
                      aspectRatio: isNarrow ? 3 / 4 : 16 / 10,
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(16),
                        child: Stack(
                          fit: StackFit.expand,
                          children: [
                            const ColoredBox(color: Colors.black),
                            if (!failed &&
                                status != LiveCameraStatus.idle)
                              _camera.buildPreview(),
                            if (status == LiveCameraStatus.ready)
                              const IgnorePointer(child: _FramingReticle()),
                            if (status == LiveCameraStatus.starting)
                              const _CenterMessage(
                                busy: true,
                                title: 'Starting camera…',
                                body:
                                    'Allow camera access when your browser asks.',
                              ),
                            if (failed) _failurePanel(status),
                          ],
                        ),
                      ),
                    ),
                  ),
                  if (_inlineError != null) ...[
                    const SizedBox(height: 8),
                    Text(
                      _inlineError!,
                      textAlign: TextAlign.center,
                      style: const TextStyle(
                        color: Color(0xFFFCA5A5),
                        fontSize: 12.5,
                      ),
                    ),
                  ],
                  const SizedBox(height: 14),
                  _controls(status, failed, isNarrow),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _header() {
    return Row(
      children: [
        const Icon(Icons.photo_camera_rounded, color: Color(0xFF38BDF8)),
        const SizedBox(width: 10),
        const Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Visual Search',
                style: TextStyle(
                  color: Color(0xFFF8FAFC),
                  fontSize: 17,
                  fontWeight: FontWeight.w800,
                ),
              ),
              Text(
                'Point at a product, then Snap & Search.',
                style: TextStyle(color: Color(0xFFCBD5E1), fontSize: 12),
              ),
            ],
          ),
        ),
        IconButton(
          tooltip: 'Close camera',
          onPressed: () => _close(),
          icon: const Icon(Icons.close_rounded, color: Color(0xFFF8FAFC)),
        ),
      ],
    );
  }

  Widget _failurePanel(LiveCameraStatus status) {
    final title = status == LiveCameraStatus.insecure
        ? 'Camera needs a secure connection'
        : 'Camera unavailable or permission denied';
    final body = _camera.errorMessage ??
        'Check your browser permission for this site, then retry.';
    return _CenterMessage(
      title: title,
      body: body,
      icon: Icons.videocam_off_rounded,
      actions: [
        FilledButton.icon(
          onPressed: _retry,
          icon: const Icon(Icons.refresh_rounded, size: 18),
          label: const Text('Retry Camera'),
        ),
        OutlinedButton.icon(
          onPressed: _pickFromGallery,
          style: OutlinedButton.styleFrom(
            foregroundColor: const Color(0xFFF8FAFC),
            side: const BorderSide(color: Color(0xFF8A9BB4)),
          ),
          icon: const Icon(Icons.photo_library_outlined, size: 18),
          label: const Text('Upload Photo from Gallery'),
        ),
      ],
    );
  }

  Widget _controls(LiveCameraStatus status, bool failed, bool isNarrow) {
    final canSnap = status == LiveCameraStatus.ready && !_snapping;

    final gallery = OutlinedButton.icon(
      onPressed: _pickingGallery ? null : _pickFromGallery,
      style: OutlinedButton.styleFrom(
        foregroundColor: const Color(0xFFF8FAFC),
        side: const BorderSide(color: Color(0xFF8A9BB4)),
        minimumSize: const Size(0, 46),
      ),
      icon: const Icon(Icons.photo_library_outlined, size: 18),
      label: Text(isNarrow ? 'Gallery' : 'Upload from Gallery'),
    );

    final shutter = Semantics(
      button: true,
      label: 'Snap and search',
      child: GestureDetector(
        onTap: canSnap ? _snap : null,
        child: AnimatedOpacity(
          duration: const Duration(milliseconds: 150),
          opacity: canSnap ? 1 : 0.45,
          child: Container(
            width: 72,
            height: 72,
            padding: const EdgeInsets.all(5),
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              border: Border.all(color: Colors.white, width: 3),
            ),
            child: Container(
              decoration: const BoxDecoration(
                shape: BoxShape.circle,
                gradient: LinearGradient(
                  colors: [Color(0xFF38BDF8), Color(0xFF1E88E5)],
                ),
              ),
              child: _snapping
                  ? const Padding(
                      padding: EdgeInsets.all(20),
                      child: CircularProgressIndicator(
                        strokeWidth: 3,
                        color: Colors.white,
                      ),
                    )
                  : const Icon(
                      Icons.search_rounded,
                      color: Colors.white,
                      size: 30,
                    ),
            ),
          ),
        ),
      ),
    );

    final switchBtn = _camera.hasMultipleCameras
        ? OutlinedButton.icon(
            onPressed: status == LiveCameraStatus.starting
                ? null
                : () => _camera.switchCamera(),
            style: OutlinedButton.styleFrom(
              foregroundColor: const Color(0xFFF8FAFC),
              side: const BorderSide(color: Color(0xFF8A9BB4)),
              minimumSize: const Size(0, 46),
            ),
            icon: const Icon(Icons.cameraswitch_rounded, size: 18),
            label: Text(isNarrow ? 'Switch' : 'Switch Camera'),
          )
        : const SizedBox(width: 0);

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Expanded(child: Align(alignment: Alignment.centerLeft, child: gallery)),
            Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                shutter,
                const SizedBox(height: 6),
                const Text(
                  'Snap & Search',
                  style: TextStyle(
                    color: Color(0xFFF8FAFC),
                    fontWeight: FontWeight.w800,
                    fontSize: 12.5,
                  ),
                ),
              ],
            ),
            Expanded(child: Align(alignment: Alignment.centerRight, child: switchBtn)),
          ],
        ),
        const SizedBox(height: 6),
        TextButton.icon(
          onPressed: () => _close(const CameraCaptureResult.multimodal()),
          icon: const Icon(Icons.auto_awesome_rounded, size: 16),
          label: const Text('Image + voice/text filters'),
        ),
      ],
    );
  }
}

class _CenterMessage extends StatelessWidget {
  final String title;
  final String body;
  final bool busy;
  final IconData? icon;
  final List<Widget> actions;

  const _CenterMessage({
    required this.title,
    required this.body,
    this.busy = false,
    this.icon,
    this.actions = const [],
  });

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: const Color(0xFF0E1420),
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (busy)
                const SizedBox(
                  width: 34,
                  height: 34,
                  child: CircularProgressIndicator(strokeWidth: 3),
                )
              else
                Icon(icon ?? Icons.info_outline, size: 40, color: const Color(0xFF8A9BB4)),
              const SizedBox(height: 14),
              Text(
                title,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  color: Color(0xFFF8FAFC),
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                body,
                textAlign: TextAlign.center,
                style: const TextStyle(color: Color(0xFFCBD5E1), fontSize: 12.5),
              ),
              if (actions.isNotEmpty) ...[
                const SizedBox(height: 16),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  alignment: WrapAlignment.center,
                  children: actions,
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Subtle corner-bracket framing reticle.
class _FramingReticle extends StatelessWidget {
  const _FramingReticle();

  @override
  Widget build(BuildContext context) {
    return CustomPaint(painter: _ReticlePainter());
  }
}

class _ReticlePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final rect = Rect.fromCenter(
      center: size.center(Offset.zero),
      width: size.width * 0.62,
      height: size.height * 0.62,
    );
    final p = Paint()
      ..color = Colors.white.withValues(alpha: 0.85)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round;
    const len = 26.0;
    for (final corner in [
      [rect.topLeft, const Offset(1, 0), const Offset(0, 1)],
      [rect.topRight, const Offset(-1, 0), const Offset(0, 1)],
      [rect.bottomLeft, const Offset(1, 0), const Offset(0, -1)],
      [rect.bottomRight, const Offset(-1, 0), const Offset(0, -1)],
    ]) {
      final o = corner[0];
      final h = corner[1];
      final v = corner[2];
      canvas.drawLine(o, o + h * len, p);
      canvas.drawLine(o, o + v * len, p);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
