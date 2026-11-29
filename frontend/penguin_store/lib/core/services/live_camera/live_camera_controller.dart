import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';

import 'live_camera_stub.dart'
    if (dart.library.js_interop) 'live_camera_web.dart' as impl;

enum LiveCameraStatus {
  idle,
  starting,
  ready,

  /// Browser/OS permission was denied by the user or a policy.
  denied,

  /// No webcam present, camera busy, or API unsupported.
  unavailable,

  /// `getUserMedia` requires HTTPS (or localhost).
  insecure,
}

/// Platform-neutral live camera viewfinder controller.
///
/// * Web: HTML5 `getUserMedia` streamed into a `<video autoplay playsinline muted>`
///   hosted by an `HtmlElementView`.
/// * Non-web: unsupported stub (native apps use `ImageSource.camera` directly).
///
/// Contract: [stop] ALWAYS releases every `MediaStreamTrack` (webcam light off) and is
/// invoked on capture, cancel, Escape, backdrop tap, page hide, and [dispose].
abstract class LiveCameraController extends ChangeNotifier {
  LiveCameraController.internal();

  factory LiveCameraController() => impl.createLiveCameraController();

  /// Whether this platform can render a live in-app viewfinder.
  static bool get isSupported => impl.liveCameraSupported;

  LiveCameraStatus get status;
  String? get errorMessage;
  bool get hasMultipleCameras;
  bool get isMirrored;

  /// Number of active (not yet stopped) camera tracks. Used by tests/diagnostics.
  int get activeTrackCount;

  /// Invoked when the user presses `Escape` anywhere in the document
  /// (platform views can swallow Flutter key events).
  VoidCallback? onEscape;

  Future<void> start();
  Future<void> switchCamera();

  /// Grabs the current video frame, downscales to [maxDimension], and returns
  /// compact JPEG bytes. Returns `null` when no frame is available yet.
  Future<Uint8List?> snapJpeg({double quality = 0.85, int maxDimension = 1280});

  /// Immediately stops every camera track and detaches the stream.
  void stop();

  Widget buildPreview();
}
