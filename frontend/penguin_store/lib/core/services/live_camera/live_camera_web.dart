import 'dart:async';
import 'dart:convert';
import 'dart:js_interop';
import 'dart:js_interop_unsafe';
import 'dart:math' as math;
import 'dart:ui_web' as ui_web;

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:web/web.dart' as web;

import 'live_camera_controller.dart';

bool get liveCameraSupported => true;

LiveCameraController createLiveCameraController() =>
    _WebLiveCameraController();

int _viewSeq = 0;

class _WebLiveCameraController extends LiveCameraController {
  _WebLiveCameraController() : super.internal() {
    _viewType = 'penguin-live-camera-${_viewSeq++}';

    final video = web.HTMLVideoElement();
    video
      ..autoplay = true
      ..muted = true
      ..setAttribute('playsinline', 'true')
      ..setAttribute('webkit-playsinline', 'true')
      ..setAttribute('muted', 'true');
    video.style
      ..setProperty('width', '100%')
      ..setProperty('height', '100%')
      ..setProperty('object-fit', 'cover')
      ..setProperty('background', '#000')
      ..setProperty('pointer-events', 'none');
    _video = video;

    ui_web.platformViewRegistry.registerViewFactory(
      _viewType,
      (int _) => _video,
    );

    // `HtmlElementView` can swallow Flutter key events, so listen on the DOM.
    _keyListener = ((web.KeyboardEvent e) {
      if (e.key == 'Escape') onEscape?.call();
    }).toJS;
    web.window.addEventListener('keydown', _keyListener);

    // Turn the webcam light off if the tab is hidden/closed or navigated away.
    _pageHideListener = ((web.Event _) => stop()).toJS;
    web.window.addEventListener('pagehide', _pageHideListener);
  }

  late final String _viewType;
  late final web.HTMLVideoElement _video;
  late final JSFunction _keyListener;
  late final JSFunction _pageHideListener;

  web.MediaStream? _stream;
  LiveCameraStatus _status = LiveCameraStatus.idle;
  String? _error;
  bool _disposed = false;
  bool _mirrored = true;
  int _startToken = 0;

  List<String> _videoDeviceIds = const [];
  String? _currentDeviceId;
  String? _forcedDeviceId;

  @override
  LiveCameraStatus get status => _status;

  @override
  String? get errorMessage => _error;

  @override
  bool get hasMultipleCameras => _videoDeviceIds.length > 1;

  @override
  bool get isMirrored => _mirrored;

  @override
  int get activeTrackCount {
    final s = _stream;
    if (s == null) return 0;
    var n = 0;
    for (final t in s.getTracks().toDart) {
      if (t.readyState == 'live') n++;
    }
    return n;
  }

  void _set(LiveCameraStatus next, [String? error]) {
    _status = next;
    _error = error;
    if (!_disposed) notifyListeners();
  }

  static String _classify(Object e) {
    final t = e.toString().toLowerCase();
    if (t.contains('notallowed') ||
        t.contains('permission') ||
        t.contains('denied') ||
        t.contains('securityerror')) {
      return 'denied';
    }
    return 'unavailable';
  }

  Future<web.MediaStream> _open({String? deviceId, bool simple = false}) {
    final mediaDevices = web.window.navigator.mediaDevices;
    if (simple) {
      return mediaDevices
          .getUserMedia(
            web.MediaStreamConstraints(video: true.toJS, audio: false.toJS),
          )
          .toDart;
    }
    final video = <String, Object>{
      'width': {'ideal': 1280},
      'height': {'ideal': 720},
      if (deviceId != null)
        'deviceId': {'exact': deviceId}
      else
        'facingMode': {'ideal': 'environment'},
    };
    return mediaDevices
        .getUserMedia(
          web.MediaStreamConstraints(
            video: video.jsify()!,
            audio: false.toJS,
          ),
        )
        .toDart;
  }

  void _stopStream(web.MediaStream? s) {
    if (s == null) return;
    for (final t in s.getTracks().toDart) {
      try {
        t.stop();
      } catch (_) {}
    }
  }

  @override
  Future<void> start() async {
    if (_disposed) return;
    final token = ++_startToken;
    _stopStream(_stream);
    _stream = null;
    _set(LiveCameraStatus.starting);

    try {
      if (!web.window.isSecureContext) {
        _set(
          LiveCameraStatus.insecure,
          'Camera access requires HTTPS (or localhost).',
        );
        return;
      }
      if (!(web.window.navigator as JSObject)
          .hasProperty('mediaDevices'.toJS)
          .toDart) {
        _set(
          LiveCameraStatus.unavailable,
          'This browser does not support camera access.',
        );
        return;
      }

      web.MediaStream stream;
      try {
        stream = await _open(deviceId: _forcedDeviceId);
      } catch (first) {
        if (_classify(first) == 'denied') rethrow;
        // Overconstrained / unknown device: retry with the simplest constraint.
        _forcedDeviceId = null;
        stream = await _open(simple: true);
      }

      if (_disposed || token != _startToken) {
        _stopStream(stream); // superseded by stop()/dispose()/another start()
        return;
      }

      _stream = stream;
      _video.srcObject = stream;
      try {
        await _video.play().toDart;
      } catch (_) {
        // Autoplay can reject while the frame still renders; ignore.
      }
      await _refreshDevices();

      if (_disposed || token != _startToken) {
        _stopStream(stream);
        if (identical(_stream, stream)) _stream = null;
        return;
      }
      _set(LiveCameraStatus.ready);
    } catch (e) {
      if (_disposed || token != _startToken) return;
      final kind = _classify(e);
      _set(
        kind == 'denied'
            ? LiveCameraStatus.denied
            : LiveCameraStatus.unavailable,
        kind == 'denied'
            ? 'Camera permission was denied.'
            : 'No camera was found, or it is in use by another app.',
      );
    }
  }

  Future<void> _refreshDevices() async {
    try {
      final devices =
          (await web.window.navigator.mediaDevices.enumerateDevices().toDart)
              .toDart;
      _videoDeviceIds = [
        for (final d in devices)
          if (d.kind == 'videoinput' && d.deviceId.isNotEmpty) d.deviceId,
      ];
    } catch (_) {
      _videoDeviceIds = const [];
    }

    _currentDeviceId = null;
    _mirrored = true;
    try {
      final tracks = _stream?.getVideoTracks().toDart ?? const [];
      if (tracks.isNotEmpty) {
        final settings = tracks.first.getSettings();
        _currentDeviceId = settings.deviceId;
        _mirrored = settings.facingMode != 'environment';
      }
    } catch (_) {}

    _video.style.setProperty(
      'transform',
      _mirrored ? 'scaleX(-1)' : 'none',
    );
  }

  @override
  Future<void> switchCamera() async {
    if (_disposed || _videoDeviceIds.length < 2) return;
    final idx = _currentDeviceId == null
        ? -1
        : _videoDeviceIds.indexOf(_currentDeviceId!);
    _forcedDeviceId = _videoDeviceIds[(idx + 1) % _videoDeviceIds.length];
    await start();
  }

  @override
  Future<Uint8List?> snapJpeg({
    double quality = 0.85,
    int maxDimension = 1280,
  }) async {
    if (_disposed || _status != LiveCameraStatus.ready) return null;
    final vw = _video.videoWidth;
    final vh = _video.videoHeight;
    if (vw <= 0 || vh <= 0 || _video.readyState < 2) return null;

    final scale = math.min(1.0, maxDimension / math.max(vw, vh));
    final w = math.max(1, (vw * scale).round());
    final h = math.max(1, (vh * scale).round());

    final canvas = web.HTMLCanvasElement()
      ..width = w
      ..height = h;
    final ctx = canvas.getContext('2d')! as web.CanvasRenderingContext2D;
    // JPEG has no alpha: paint white first so nothing ever turns black.
    ctx.fillStyle = '#ffffff'.toJS;
    ctx.fillRect(0, 0, w.toDouble(), h.toDouble());
    ctx.drawImage(_video, 0, 0, w.toDouble(), h.toDouble());

    final dataUrl = canvas.toDataURL('image/jpeg', quality.toJS);
    final comma = dataUrl.indexOf(',');
    if (comma < 0) return null;
    final bytes = base64Decode(dataUrl.substring(comma + 1));
    return bytes.isEmpty ? null : Uint8List.fromList(bytes);
  }

  @override
  void stop() {
    _startToken++; // invalidate any in-flight start()
    final s = _stream;
    _stream = null;
    _stopStream(s);
    try {
      _video.pause();
      _video.srcObject = null;
    } catch (_) {}
    if (!_disposed &&
        (_status == LiveCameraStatus.ready ||
            _status == LiveCameraStatus.starting)) {
      _set(LiveCameraStatus.idle);
    }
  }

  @override
  Widget buildPreview() {
    return HtmlElementView(
      key: ValueKey(_viewType),
      viewType: _viewType,
    );
  }

  @override
  void dispose() {
    if (_disposed) return;
    stop();
    _disposed = true;
    onEscape = null;
    web.window.removeEventListener('keydown', _keyListener);
    web.window.removeEventListener('pagehide', _pageHideListener);
    super.dispose();
  }

  @visibleForTesting
  String get debugViewType => _viewType;
}
