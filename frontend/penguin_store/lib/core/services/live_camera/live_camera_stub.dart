import 'dart:typed_data';

import 'package:flutter/widgets.dart';

import 'live_camera_controller.dart';

bool get liveCameraSupported => false;

LiveCameraController createLiveCameraController() => _StubLiveCameraController();

class _StubLiveCameraController extends LiveCameraController {
  _StubLiveCameraController() : super.internal();

  @override
  LiveCameraStatus get status => LiveCameraStatus.unavailable;

  @override
  String? get errorMessage =>
      'Live camera preview is only available in the web build.';

  @override
  bool get hasMultipleCameras => false;

  @override
  bool get isMirrored => false;

  @override
  int get activeTrackCount => 0;

  @override
  Future<void> start() async {}

  @override
  Future<void> switchCamera() async {}

  @override
  Future<Uint8List?> snapJpeg({
    double quality = 0.85,
    int maxDimension = 1280,
  }) async =>
      null;

  @override
  void stop() {}

  @override
  Widget buildPreview() => const SizedBox.shrink();
}
