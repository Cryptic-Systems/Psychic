import 'dart:convert';
import 'dart:ffi';
import 'dart:typed_data';
import 'package:ffi/ffi.dart';

import 'dsp_engine_bindings.dart';
import 'dsp_exception.dart';


/// Stable class IDs used by the schema-v2 bass-character model artifact.
enum BassCharacterModelClass {
  indeterminate,
  deepSubDominant,
  upperBassDominant,
  transientWeighted,
  broadOrBalanced,
}

/// Host-loaded model payload. JSON parsing and artifact signature/hash checks
/// remain host responsibilities; this value is copied into a fixed-size ABI.
class BassCharacterModelPayload {
  final int featureSchemaVersion;
  final List<BassCharacterModelClass> classIds;
  final List<List<double>> weights;
  int get featureCount => featureSchemaVersion == 2 ? 23 : 19;
  final List<double> biases;
  final double temperature;
  final double globalMinimumProbability;
  final List<double> classMinimumProbabilities;

  const BassCharacterModelPayload({
    this.featureSchemaVersion = 1,
    required this.classIds,
    required this.weights,
    required this.biases,
    required this.temperature,
    required this.globalMinimumProbability,
    required this.classMinimumProbabilities,
  });

  /// Parse and validate the experimental schema-v2 trainer artifact.
  /// File integrity/signature verification remains the host's responsibility.
  factory BassCharacterModelPayload.fromArtifactJson(Map<String, dynamic> json) {
    final featureSchemaVersion = json['feature_schema_version'];
    final featureCount = json['feature_count'];
    if (json['model_schema_version'] != 2 ||
        (featureSchemaVersion != 1 && featureSchemaVersion != 2) ||
        featureCount != (featureSchemaVersion == 1 ? 19 : 23) ||
        json['task'] != 'bass_character' ||
        json['model_type'] != 'multinomial_logistic_regression') {
      throw const FormatException('Unsupported Psychic bass model artifact schema');
    }
    const names = <String, BassCharacterModelClass>{
      'indeterminate': BassCharacterModelClass.indeterminate,
      'deep_sub_dominant': BassCharacterModelClass.deepSubDominant,
      'upper_bass_dominant': BassCharacterModelClass.upperBassDominant,
      'transient_weighted': BassCharacterModelClass.transientWeighted,
      'broad_or_balanced': BassCharacterModelClass.broadOrBalanced,
    };
    final rawLabels = json['labels'];
    final rawWeights = json['weights'];
    final rawBiases = json['biases'];
    final calibration = json['calibration'];
    final policy = json['confidence_policy'];
    if (rawLabels is! List || rawLabels.length < 2 || rawLabels.length > 5 ||
        rawWeights is! List || rawBiases is! List ||
        rawWeights.length != rawLabels.length || rawBiases.length != rawLabels.length ||
        calibration is! Map || policy is! Map) {
      throw const FormatException('Malformed Psychic bass model artifact');
    }
    final classIds = <BassCharacterModelClass>[];
    final weights = <List<double>>[];
    final biases = <double>[];
    for (var i = 0; i < rawLabels.length; i++) {
      final name = rawLabels[i];
      final classId = name is String ? names[name] : null;
      if (classId == null || classIds.contains(classId)) {
        throw const FormatException('Unknown or duplicate bass model class');
      }
      classIds.add(classId);
      final row = rawWeights[i];
      if (row is! List || row.length != featureCount) {
        throw FormatException('Bass model weight row must contain $featureCount values');
      }
      weights.add(row.map(_modelNumber).toList(growable: false));
      biases.add(_modelNumber(rawBiases[i]));
    }
    final temperature = _modelNumber(calibration['temperature']);
    final globalThreshold = _modelNumber(policy['global_minimum_probability']);
    final rawThresholds = policy['per_class_minimum_probability'];
    if (rawThresholds is! Map || !temperature.isFinite ||
        temperature < 0.5 || temperature > 3.0 ||
        !globalThreshold.isFinite || globalThreshold < 0 ||
        globalThreshold > 1.00001) {
      throw const FormatException('Invalid bass model calibration or confidence policy');
    }
    final thresholds = <double>[];
    for (var i = 0; i < rawLabels.length; i++) {
      final value = _modelNumber(rawThresholds[rawLabels[i]]);
      if (!value.isFinite || value < 0 || value > 1.00001) {
        throw const FormatException('Invalid per-class bass model threshold');
      }
      thresholds.add(value);
    }
    return BassCharacterModelPayload(
      featureSchemaVersion: featureSchemaVersion as int,
      classIds: classIds,
      weights: weights,
      biases: biases,
      temperature: temperature,
      globalMinimumProbability: globalThreshold,
      classMinimumProbabilities: thresholds,
    );
  }

  static double _modelNumber(dynamic value) {
    if (value is! num) throw const FormatException('Expected numeric bass model value');
    final result = value.toDouble();
    if (!result.isFinite || result.abs() > 64.0) {
      throw const FormatException('Bass model value is outside the supported range');
    }
    return result;
  }
}

class BassCharacterModelPrediction {
  final bool valid;
  final bool accepted;
  final BassCharacterModelClass character;
  final double confidence;

  const BassCharacterModelPrediction({
    required this.valid,
    required this.accepted,
    required this.character,
    required this.confidence,
  });
}


/// Result for one completed scan. The effective character uses the model only
/// when accepted; otherwise it retains the deterministic heuristic fallback.
class BassCharacterScanAssessment {
  final BassCharacterModelPrediction model;
  final BassCharacterModelClass heuristicCharacter;
  final double heuristicConfidence;
  final BassCharacterModelClass effectiveCharacter;
  final double effectiveConfidence;
  final List<double> features;
  final int trackGeneration;

  const BassCharacterScanAssessment({
    required this.model,
    required this.heuristicCharacter,
    required this.heuristicConfidence,
    required this.effectiveCharacter,
    required this.effectiveConfidence,
    required this.features,
    required this.trackGeneration,
  });
}

/// Privacy-safe, host-persisted observation matching the learning-progress
/// JSONL contract. The host supplies opaque IDs and version identifiers; this
/// class never reads file paths, track names, listening history, or PCM.
class LearningProgressObservation {
  final String recordId;
  final String trackId;
  final DateTime observedAt;
  final String modelVersion;
  final String datasetVersion;
  final Map<String, dynamic> predictions;

  const LearningProgressObservation({
    required this.recordId,
    required this.trackId,
    required this.observedAt,
    required this.modelVersion,
    required this.datasetVersion,
    required this.predictions,
  });

  factory LearningProgressObservation.fromBassAssessment({
    required BassCharacterScanAssessment assessment,
    required String recordId,
    required String opaqueTrackId,
    required DateTime observedAt,
    required String modelVersion,
    required String datasetVersion,
  }) {
    for (final entry in <String, String>{
      'recordId': recordId,
      'opaqueTrackId': opaqueTrackId,
      'modelVersion': modelVersion,
      'datasetVersion': datasetVersion,
    }.entries) {
      if (entry.value.trim().isEmpty) {
        throw ArgumentError.value(entry.value, entry.key, 'Must not be empty');
      }
    }
    if (assessment.effectiveCharacter == BassCharacterModelClass.indeterminate ||
        !assessment.effectiveConfidence.isFinite ||
        assessment.effectiveConfidence <= 0 ||
        assessment.effectiveConfidence > 1) {
      return LearningProgressObservation(
        recordId: recordId,
        trackId: opaqueTrackId,
        observedAt: observedAt.toUtc(),
        modelVersion: modelVersion,
        datasetVersion: datasetVersion,
        predictions: const <String, dynamic>{},
      );
    }
    return LearningProgressObservation(
      recordId: recordId,
      trackId: opaqueTrackId,
      observedAt: observedAt.toUtc(),
      modelVersion: modelVersion,
      datasetVersion: datasetVersion,
      predictions: <String, dynamic>{
        'bass_character': <String, dynamic>{
          'label': _bassCharacterLabel(assessment.effectiveCharacter),
          'confidence': assessment.effectiveConfidence,
          'source': 'autonomous_dsp',
          'tier': 'silver',
        },
      },
    );
  }

  Map<String, dynamic> toJson() => <String, dynamic>{
        'record_id': recordId,
        'track_id': trackId,
        'observed_at': observedAt.toUtc().toIso8601String(),
        'model_version': modelVersion,
        'dataset_version': datasetVersion,
        'predictions': predictions,
      };

  String toJsonLine() => jsonEncode(toJson());
}

String _bassCharacterLabel(BassCharacterModelClass value) {
  switch (value) {
    case BassCharacterModelClass.deepSubDominant:
      return 'deep_sub_dominant';
    case BassCharacterModelClass.upperBassDominant:
      return 'upper_bass_dominant';
    case BassCharacterModelClass.transientWeighted:
      return 'transient_weighted';
    case BassCharacterModelClass.broadOrBalanced:
      return 'broad_or_balanced';
    case BassCharacterModelClass.indeterminate:
      return 'indeterminate';
  }
}

/// High-level wrapper around the Psychic C ABI.
class DspEngine {
  DspEngine._(this._b, this._handle);

  final DspEngineBindings _b;
  final Pointer<Void> _handle;
  bool _disposed = false;

  /// Open the native library and create an engine.
  static DspEngine create({
    double sampleRate = 48000,
    int channels = 2,
    int maxBlock = 1024,
    bool enableEq = false,
    bool enableDvc = true,
    bool enableLimiter = false,
    bool enableDither = false,
    DitherMode ditherMode = DitherMode.none,
    double limiterThresholdDb = -1.0,
    double limiterReleaseMs = 50.0,
    DynamicLibrary? lib,
  }) {
    final b = DspEngineBindings(lib ?? DspEngineBindings.openLib());
    final cfg = calloc<DspConfigNative>();
    cfg.ref
      ..sample_rate = sampleRate
      ..channels = channels
      ..max_block = maxBlock
      ..enable_eq = enableEq ? 1 : 0
      ..enable_dvc = enableDvc ? 1 : 0
      ..enable_limiter = enableLimiter ? 1 : 0
      ..enable_dither = enableDither ? 1 : 0
      ..dither_mode = ditherMode.index
      ..limiter_threshold_db = limiterThresholdDb
      ..limiter_release_ms = limiterReleaseMs;
    final h = b.dsp_create(cfg);
    calloc.free(cfg);
    if (h == nullptr) {
      throw DspException('dsp_create failed');
    }
    return DspEngine._(b, h);
  }


  /// Run the matching versioned model inference off the audio thread.
  /// If the model abstains, callers should retain the deterministic heuristic.
  BassCharacterModelPrediction predictBassCharacterModel({
    required BassCharacterModelPayload model,
    required List<double> features,
  }) {
    if (model.featureSchemaVersion == 2) {
      return predictBassCharacterModelV2(model: model, features: features);
    }
    _ensure();
    if (model.featureSchemaVersion != 1 || features.length != 19 ||
        model.classIds.length < 2 || model.classIds.length > 5 ||
        model.weights.length != model.classIds.length ||
        model.biases.length != model.classIds.length ||
        model.classMinimumProbabilities.length != model.classIds.length) {
      throw ArgumentError('Invalid schema-v1 bass model or feature dimensions');
    }
    if (model.classIds.toSet().length != model.classIds.length ||
        !model.temperature.isFinite || model.temperature < 0.5 ||
        model.temperature > 3.0 ||
        !model.globalMinimumProbability.isFinite ||
        model.globalMinimumProbability < 0 ||
        model.globalMinimumProbability > 1.00001) {
      throw ArgumentError('Invalid bass model metadata');
    }
    for (final value in features) {
      if (!value.isFinite || value < 0 || value > 1) {
        throw ArgumentError.value(value, 'features', 'Features must be normalized to [0, 1]');
      }
    }
    for (var i = 0; i < model.classIds.length; i++) {
      if (model.weights[i].length != 19 ||
          !model.biases[i].isFinite || model.biases[i].abs() > 64 ||
          !model.classMinimumProbabilities[i].isFinite ||
          model.classMinimumProbabilities[i] < 0 ||
          model.classMinimumProbabilities[i] > 1.00001 ||
          model.weights[i].any((v) => !v.isFinite || v.abs() > 64)) {
        throw ArgumentError('Invalid schema-v1 bass model weights or thresholds');
      }
    }
    final nativeModel = calloc<DspBassCharacterModelNative>();
    final nativeFeatures = calloc<Float>(19);
    final nativeDecision = calloc<DspBassCharacterModelDecisionNative>();
    try {
      nativeModel.ref
        ..model_schema_version = 2
        ..feature_schema_version = 1
        ..feature_count = 19
        ..class_count = model.classIds.length
        ..temperature = model.temperature
        ..global_minimum_probability = model.globalMinimumProbability;
      for (var c = 0; c < model.classIds.length; c++) {
        nativeModel.ref.class_ids[c] = model.classIds[c].index;
        nativeModel.ref.biases[c] = model.biases[c];
        nativeModel.ref.class_minimum_probability[c] = model.classMinimumProbabilities[c];
        for (var k = 0; k < 19; k++) {
          nativeModel.ref.weights[c * 19 + k] = model.weights[c][k];
        }
      }
      for (var k = 0; k < 19; k++) nativeFeatures[k] = features[k];
      _check(_b.dsp_bass_character_model_predict(nativeModel, nativeFeatures, nativeDecision));
      final result = nativeDecision.ref;
      if (result.character >= BassCharacterModelClass.values.length) {
        throw StateError('Native model returned an invalid class ID');
      }
      return BassCharacterModelPrediction(
        valid: result.valid != 0,
        accepted: result.accepted != 0,
        character: BassCharacterModelClass.values[result.character],
        confidence: result.confidence,
      );
    } finally {
      calloc.free(nativeModel);
      calloc.free(nativeFeatures);
      calloc.free(nativeDecision);
    }
  }

  BassCharacterModelPrediction predictBassCharacterModelV2({
    required BassCharacterModelPayload model,
    required List<double> features,
  }) {
    _ensure();
    if (model.featureSchemaVersion != 2 || features.length != 23 ||
        model.classIds.length < 2 || model.classIds.length > 5 ||
        model.weights.length != model.classIds.length ||
        model.biases.length != model.classIds.length ||
        model.classMinimumProbabilities.length != model.classIds.length) {
      throw ArgumentError('Invalid schema-v2 bass model or feature dimensions');
    }
    if (model.classIds.toSet().length != model.classIds.length ||
        !model.temperature.isFinite || model.temperature < 0.5 ||
        model.temperature > 3.0 ||
        !model.globalMinimumProbability.isFinite ||
        model.globalMinimumProbability < 0 ||
        model.globalMinimumProbability > 1.00001) {
      throw ArgumentError('Invalid bass model metadata');
    }
    for (final value in features) {
      if (!value.isFinite || value < 0 || value > 1) {
        throw ArgumentError.value(value, 'features', 'Features must be normalized to [0, 1]');
      }
    }
    for (var i = 0; i < model.classIds.length; i++) {
      if (model.weights[i].length != 23 ||
          !model.biases[i].isFinite || model.biases[i].abs() > 64 ||
          !model.classMinimumProbabilities[i].isFinite ||
          model.classMinimumProbabilities[i] < 0 ||
          model.classMinimumProbabilities[i] > 1.00001 ||
          model.weights[i].any((v) => !v.isFinite || v.abs() > 64)) {
        throw ArgumentError('Invalid schema-v2 bass model weights or thresholds');
      }
    }
    final nativeModel = calloc<DspBassCharacterModelV2Native>();
    final nativeFeatures = calloc<Float>(23);
    final nativeDecision = calloc<DspBassCharacterModelDecisionNative>();
    try {
      nativeModel.ref
        ..model_schema_version = 2
        ..feature_schema_version = 2
        ..feature_count = 23
        ..class_count = model.classIds.length
        ..temperature = model.temperature
        ..global_minimum_probability = model.globalMinimumProbability;
      for (var c = 0; c < model.classIds.length; c++) {
        nativeModel.ref.class_ids[c] = model.classIds[c].index;
        nativeModel.ref.biases[c] = model.biases[c];
        nativeModel.ref.class_minimum_probability[c] = model.classMinimumProbabilities[c];
        for (var k = 0; k < 23; k++) {
          nativeModel.ref.weights[c * 23 + k] = model.weights[c][k];
        }
      }
      for (var k = 0; k < 23; k++) nativeFeatures[k] = features[k];
      _check(_b.dsp_bass_character_model_predict_v2(
          nativeModel, nativeFeatures, nativeDecision));
      final result = nativeDecision.ref;
      if (result.character >= BassCharacterModelClass.values.length) {
        throw StateError('Native schema-v2 model returned an invalid class ID');
      }
      return BassCharacterModelPrediction(
        valid: result.valid != 0,
        accepted: result.accepted != 0,
        character: BassCharacterModelClass.values[result.character],
        confidence: result.confidence,
      );
    } finally {
      calloc.free(nativeModel);
      calloc.free(nativeFeatures);
      calloc.free(nativeDecision);
    }
  }


  String get version {
    final p = _b.dsp_version();
    return p == nullptr ? '' : p.toDartString();
  }

  void reset() => _check(_b.dsp_reset(_handle));

  /// Fade/clear Psychic-owned automatic EQ, bass, virtual bass, preamp and
  /// auto-gain controls before a replacement track is analysed. Manual EQ,
  /// user preamp, limiter configuration and DVC remain untouched.
  void resetAutonomousIntelligenceControls() {
    _ensure();
    _check(_b.dsp_reset_autonomous_intelligence_controls(_handle));
  }

  void setSampleRate(double rate) => _check(_b.dsp_set_sample_rate(_handle, rate));

  void setChannels(int channels) => _check(_b.dsp_set_channels(_handle, channels));

  /// Resolve platform-provided route metadata into Psychic's conservative profile.
  /// Call on a host/control thread, never from the audio callback.
  OutputRouteProfile classifyOutputRoute(OutputRouteEvidence evidence) {
    _ensure();
    final input = calloc<DspOutputRouteEvidenceNative>();
    final output = calloc<DspOutputRouteProfileNative>();
    try {
      input.ref
        ..host_form_factor = evidence.hostFormFactor.index
        ..transport = evidence.transport.index
        ..usage = evidence.usage.index
        ..output_is_sink = evidence.outputIsSink ? 1 : 0
        ..has_media_capability = evidence.hasMediaCapability ? 1 : 0
        ..route_identity = evidence.routeIdentity;
      _check(_b.dsp_classify_output_route(input, output));
      final native = output.ref;
      final kindIndex = native.kind;
      return OutputRouteProfile(
        kind: kindIndex < OutputDeviceKind.values.length
            ? OutputDeviceKind.values[kindIndex]
            : OutputDeviceKind.unknown,
        classificationConfidence: native.classification_confidence,
        maxBassEnhancementDb: native.max_bass_enhancement_db,
        maxTotalAdaptiveBoostDb: native.max_total_adaptive_boost_db,
        bassProtectionStartHz: native.bass_protection_start_hz,
        routeIdentity: native.route_identity,
      );
    } finally {
      calloc.free(input);
      calloc.free(output);
    }
  }


  /// Process [frames] interleaved frames from [input] into [output].
  void processFrames(Float32List input, Float32List output, int frames) {
    _ensure();
    final inPtr = calloc<Float>(input.length);
    final outPtr = calloc<Float>(output.length);
    inPtr.asTypedList(input.length).setAll(0, input);
    _check(_b.dsp_process(_handle, inPtr, outPtr, frames));
    output.setAll(0, outPtr.asTypedList(output.length));
    calloc.free(inPtr);
    calloc.free(outPtr);
  }

  /// Resample then run the full DSP pipeline (EQ → DVC → limiter → dither).
  ///
  /// [ratio] ≈ sourceRate / destRate (`< 1` upsamples, `> 1` downsamples).
  /// [output] must hold at least [maxOutFrames] * channels interleaved samples.
  /// Returns frames written.
  int processSrc(
    Float32List input,
    int inFrames,
    Float32List output,
    int maxOutFrames, {
    required int channels,
    required double ratio,
    SrcQuality quality = SrcQuality.cubic,
  }) {
    _ensure();
    final inPtr = calloc<Float>(input.length);
    final outPtr = calloc<Float>(output.length);
    final outFrames = calloc<Int32>();
    outFrames.value = maxOutFrames;
    inPtr.asTypedList(input.length).setAll(0, input);
    _check(_b.dsp_process_src(
        _handle, inPtr, inFrames, outPtr, outFrames, ratio, quality.index));
    final written = outFrames.value;
    final n = (written * channels).clamp(0, output.length);
    output.setAll(0, outPtr.asTypedList(n));
    calloc.free(inPtr);
    calloc.free(outPtr);
    calloc.free(outFrames);
    return written;
  }

  void setEqEnabled(bool enable) => _check(_b.dsp_eq_enable(_handle, enable ? 1 : 0));

  void setEqBands(List<EqBand> bands) {
    if (bands.isEmpty) {
      _check(_b.dsp_eq_set_bands(_handle, nullptr, 0));
      return;
    }
    final ptr = calloc<DspEqBandNative>(bands.length);
    for (var i = 0; i < bands.length; i++) {
      ptr[i]
        ..freq_hz = bands[i].freqHz
        ..gain_db = bands[i].gainDb
        ..q = bands[i].q
        ..type = bands[i].type.index;
    }
    _check(_b.dsp_eq_set_bands(_handle, ptr, bands.length));
    calloc.free(ptr);
  }

  /// Set the independent 31-band adaptive EQ gain bank.
  ///
  /// This updates only Psychic's adaptive layer; the manual EQ is untouched.
  /// Coefficients are prepared off the audio thread and crossfaded by native
  /// processing. Call from a host/control thread, never the audio callback.
  void setAdaptiveEqGains(List<double> gainsDb) {
    _ensure();
    if (gainsDb.length != 31) {
      throw ArgumentError.value(gainsDb.length, 'gainsDb',
          'Exactly 31 adaptive EQ gains are required');
    }
    for (final gain in gainsDb) {
      if (!gain.isFinite || gain < -12 || gain > 12) {
        throw ArgumentError.value(gain, 'gainsDb',
            'Each gain must be finite and between -12 and +12 dB');
      }
    }
    final ptr = calloc<Float>(31);
    try {
      for (var i = 0; i < 31; i++) {
        ptr[i] = gainsDb[i];
      }
      _check(_b.dsp_adaptive_eq_set_gains(_handle, ptr, 31));
    } finally {
      calloc.free(ptr);
    }
  }

  /// Apply a validated 31-band plan to the independent adaptive layer.
  /// Intended for automatic host orchestration after track analysis; it never
  /// modifies the user's manual EQ bank.
  void applyAdaptiveEqPlan(AdaptiveEqPlan plan) {
    _ensure();
    if (!plan.valid || plan.gainDb.length != 31 || plan.centerHz.length != 31) {
      throw ArgumentError.value(plan, 'plan',
          'A valid 31-band adaptive EQ plan is required');
    }
    final nativePlan = calloc<DspAdaptiveEqPlanNative>();
    try {
      nativePlan.ref
        ..band_count = 31
        ..confidence = plan.confidence
        ..positive_gain_sum_db = plan.positiveGainSumDb
        ..available_boost_budget_db = plan.availableBoostBudgetDb
        ..status = plan.status
        ..valid = 1;
      for (var i = 0; i < 31; i++) {
        nativePlan.ref.center_hz[i] = plan.centerHz[i];
        nativePlan.ref.gain_db[i] = plan.gainDb[i];
      }
      _check(_b.dsp_adaptive_eq_apply_plan(_handle, nativePlan));
    } finally {
      calloc.free(nativePlan);
    }
  }

  void setAdaptiveEqEnabled(bool enable) {
    _ensure();
    _check(_b.dsp_adaptive_eq_enable(_handle, enable ? 1 : 0));
  }

  bool get adaptiveEqEnabled => _b.dsp_adaptive_eq_is_enabled(_handle) != 0;

  /// Configure plan/enable crossfade duration in the inclusive range 0–500 ms.
  void setAdaptiveEqTransitionMs(double milliseconds) {
    _ensure();
    if (!milliseconds.isFinite || milliseconds < 0 || milliseconds > 500) {
      throw ArgumentError.value(milliseconds, 'milliseconds',
          'Transition duration must be between 0 and 500 ms');
    }
    _check(_b.dsp_adaptive_eq_set_transition_ms(_handle, milliseconds));
  }

  double get adaptiveEqTransitionMs =>
      _b.dsp_adaptive_eq_get_transition_ms(_handle);

  void setEqBand(int index, EqBand band) {
    final ptr = calloc<DspEqBandNative>();
    ptr.ref
      ..freq_hz = band.freqHz
      ..gain_db = band.gainDb
      ..q = band.q
      ..type = band.type.index;
    _check(_b.dsp_eq_set_band(_handle, index, ptr));
    calloc.free(ptr);
  }

  int get eqBandCount => _b.dsp_eq_band_count(_handle);

  void setDvcGainDb(double db) => _check(_b.dsp_dvc_set_gain_db(_handle, db));

  double get dvcGainDb => _b.dsp_dvc_get_gain_db(_handle);

  void setDvcEnabled(bool enable) => _check(_b.dsp_dvc_enable(_handle, enable ? 1 : 0));

  void setLimiterEnabled(bool enable) =>
      _check(_b.dsp_limiter_enable(_handle, enable ? 1 : 0));

  void setLimiterThresholdDb(double db) =>
      _check(_b.dsp_limiter_set_threshold(_handle, db));

  void setLimiterReleaseMs(double ms) =>
      _check(_b.dsp_limiter_set_release(_handle, ms));

  double get limiterThresholdDb => _b.dsp_limiter_get_threshold(_handle);
  double get limiterReleaseMs => _b.dsp_limiter_get_release(_handle);
  bool get limiterEnabled => _b.dsp_limiter_is_enabled(_handle) != 0;

  void setDitherEnabled(bool enable) =>
      _check(_b.dsp_dither_enable(_handle, enable ? 1 : 0));

  void setDitherMode(DitherMode mode) =>
      _check(_b.dsp_dither_set_mode(_handle, mode.index));

  DitherMode get ditherMode {
    final i = _b.dsp_dither_get_mode(_handle);
    if (i < 0 || i >= DitherMode.values.length) return DitherMode.none;
    return DitherMode.values[i];
  }

  bool get ditherEnabled => _b.dsp_dither_is_enabled(_handle) != 0;

  /// Raise the current thread toward real-time priority. Returns true on success.
  bool setRealtimePriority(int priority) =>
      _b.dsp_set_realtime_priority(_handle, priority) != 0;

  void dispose() {
    if (_disposed) return;
    _b.dsp_destroy(_handle);
    _disposed = true;
  }

  void _ensure() {
    if (_disposed) throw StateError('DspEngine disposed');
  }

  void _check(int code) {
    if (code != 0) throw DspException('DSP error $code');
  }
}

/// Platform audio output backend (AAudio / WASAPI / Core Audio / ALSA / null).
class DspBackend {
  DspBackend._(this._b, this._handle);

  final DspEngineBindings _b;
  final Pointer<Void> _handle;
  bool _disposed = false;
  NativeCallable<Void Function(Pointer<Void>, Pointer<Float>, Int32)>? _renderCallable;

  static DspBackend create({DynamicLibrary? lib}) {
    final b = DspEngineBindings(lib ?? DspEngineBindings.openLib());
    final h = b.dsp_backend_create();
    if (h == nullptr) throw DspException('dsp_backend_create failed');
    return DspBackend._(b, h);
  }

  void open({
    int sampleRate = 48000,
    int channels = 2,
    int bufferFrames = 256,
    bool exclusive = true,
    int deviceId = 0,
  }) {
    _ensure();
    final cfg = calloc<DspBackendConfigNative>();
    cfg.ref
      ..sample_rate = sampleRate
      ..channels = channels
      ..buffer_frames = bufferFrames
      ..exclusive = exclusive ? 1 : 0
      ..device_id = deviceId;
    final err = _b.dsp_backend_open(_handle, cfg);
    calloc.free(cfg);
    _check(err);
  }

  void close() {
    if (!_disposed) _b.dsp_backend_close(_handle);
  }

  /// Start playback. [onRender] receives interleaved floats on the audio thread.
  /// Keep it realtime-safe (no Dart heap alloc / locks / async).
  void start(void Function(Pointer<Float> out, int frames) onRender) {
    _ensure();
    _renderCallable?.close();
    _renderCallable =
        NativeCallable<Void Function(Pointer<Void>, Pointer<Float>, Int32)>.listener(
      (Pointer<Void> user, Pointer<Float> out, int frames) {
        onRender(out, frames);
      },
    );
    _check(_b.dsp_backend_start(_handle, _renderCallable!.nativeFunction, nullptr));
  }

  /// Start with a raw native function pointer.
  void startNative(
    Pointer<NativeFunction<Void Function(Pointer<Void>, Pointer<Float>, Int32)>> cb,
    Pointer<Void> user,
  ) {
    _ensure();
    _check(_b.dsp_backend_start(_handle, cb, user));
  }

  void stop() => _check(_b.dsp_backend_stop(_handle));

  bool get isRunning => _b.dsp_backend_is_running(_handle) != 0;
  int get xrunCount => _b.dsp_backend_xrun_count(_handle);
  int get actualRate => _b.dsp_backend_actual_rate(_handle);
  int get actualChannels => _b.dsp_backend_actual_channels(_handle);
  int get actualBufferFrames => _b.dsp_backend_actual_buffer_frames(_handle);

  void dispose() {
    if (_disposed) return;
    try {
      stop();
    } catch (_) {}
    _renderCallable?.close();
    _renderCallable = null;
    _b.dsp_backend_close(_handle);
    _b.dsp_backend_destroy(_handle);
    _disposed = true;
  }

  void _ensure() {
    if (_disposed) throw StateError('DspBackend disposed');
  }

  void _check(int code) {
    if (code != 0) throw DspException('DSP backend error $code');
  }
}

/// A measurement-derived eight-band acoustic correction profile.
class AcousticCalibrationProfile {
  final List<double> correctionDb;
  final double confidence;
  final int measurementCount;
  final int routeIdentity;

  const AcousticCalibrationProfile({
    required this.correctionDb,
    required this.confidence,
    required this.measurementCount,
    required this.routeIdentity,
  });
}

/// Fixed-capacity host-side acoustic calibration session.
///
/// Add at least three consistent eight-band sweeps, then finalize against a
/// target response and the stable identity of the output route being measured.
/// Microphone capture and microphone-response correction remain host duties.
class DspAcousticCalibrationSession {
  DspAcousticCalibrationSession._(this._bindings, this._handle);

  static const int bandCount = 8;
  final DspEngineBindings _bindings;
  final Pointer<DspAcousticCalibrationSessionNative> _handle;
  bool _disposed = false;

  static DspAcousticCalibrationSession create({DynamicLibrary? lib}) {
    final bindings = DspEngineBindings(lib ?? DspEngineBindings.openLib());
    final handle = bindings.dsp_acoustic_calibration_create();
    if (handle == nullptr) {
      throw DspException('dsp_acoustic_calibration_create failed');
    }
    return DspAcousticCalibrationSession._(bindings, handle);
  }

  void addMeasurement(
    List<double> measuredBandDb, {
    required double confidence,
    required int routeIdentity,
  }) {
    _ensure();
    if (measuredBandDb.length != bandCount) {
      throw ArgumentError.value(measuredBandDb.length, 'measuredBandDb',
          'Exactly $bandCount band measurements are required');
    }
    final native = calloc<DspAcousticCalibrationMeasurementNative>();
    try {
      for (var i = 0; i < bandCount; i++) {
        native.ref.measured_band_db[i] = measuredBandDb[i];
      }
      native.ref.confidence = confidence;
      native.ref.route_identity = routeIdentity;
      _check(_bindings.dsp_acoustic_calibration_add_measurement(_handle, native));
    } finally {
      calloc.free(native);
    }
  }

  AcousticCalibrationProfile finalize({
    required List<double> targetBandDb,
    required int routeIdentity,
  }) {
    _ensure();
    if (targetBandDb.length != bandCount) {
      throw ArgumentError.value(targetBandDb.length, 'targetBandDb',
          'Exactly $bandCount target values are required');
    }
    final target = calloc<Float>(bandCount);
    final output = calloc<DspDeviceAcousticCalibrationNative>();
    try {
      for (var i = 0; i < bandCount; i++) {
        target[i] = targetBandDb[i];
      }
      _check(_bindings.dsp_acoustic_calibration_finalize(
          _handle, target, routeIdentity, output));
      return AcousticCalibrationProfile(
        correctionDb: List<double>.generate(
            bandCount, (i) => output.ref.correction_db[i]),
        confidence: output.ref.confidence,
        measurementCount: output.ref.measurement_count,
        routeIdentity: output.ref.route_identity,
      );
    } finally {
      calloc.free(target);
      calloc.free(output);
    }
  }

  bool validateProfile(
    AcousticCalibrationProfile profile, {
    required int currentRouteIdentity,
  }) {
    _ensure();
    if (profile.correctionDb.length != bandCount) return false;
    final native = calloc<DspDeviceAcousticCalibrationNative>();
    try {
      for (var i = 0; i < bandCount; i++) {
        native.ref.correction_db[i] = profile.correctionDb[i];
      }
      native.ref.confidence = profile.confidence;
      native.ref.measurement_count = profile.measurementCount;
      native.ref.route_identity = profile.routeIdentity;
      native.ref.valid = 1;
      return _bindings.dsp_device_acoustic_calibration_validate(
              native, currentRouteIdentity) ==
          0;
    } finally {
      calloc.free(native);
    }
  }

  void reset() {
    _ensure();
    _check(_bindings.dsp_acoustic_calibration_reset(_handle));
  }

  void dispose() {
    if (_disposed) return;
    _bindings.dsp_acoustic_calibration_destroy(_handle);
    _disposed = true;
  }

  void _ensure() {
    if (_disposed) throw StateError('DspAcousticCalibrationSession disposed');
  }

  void _check(int code) {
    if (code != 0) throw DspException('Acoustic calibration error $code');
  }
}

/// State of a host-side whole-track analysis session.
enum TrackScanState { idle, scanning, completed, cancelled }

class TrackScanFinding {
  final int trait;
  final double confidence;
  final double primaryEvidence;
  final double secondaryEvidence;
  const TrackScanFinding(this.trait, this.confidence, this.primaryEvidence,
      this.secondaryEvidence);
}

class TrackScanAdvice {
  final int recommendation;
  final double confidence;
  final int supportingTrait;
  const TrackScanAdvice(this.recommendation, this.confidence,
      this.supportingTrait);
}

class TrackScanSnapshot {
  final TrackScanState state;
  final double expectedDurationSeconds;
  final double processedDurationSeconds;
  final double progress;
  final bool reportReady;
  final Map<String, double> metrics;
  final List<double> bandRmsDb;
  final List<double> bandProminenceDb;
  final bool sufficientData;
  final List<TrackScanFinding> findings;
  final List<TrackScanAdvice> recommendations;

  const TrackScanSnapshot({
    required this.state,
    required this.expectedDurationSeconds,
    required this.processedDurationSeconds,
    required this.progress,
    required this.reportReady,
    required this.metrics,
    required this.bandRmsDb,
    required this.bandProminenceDb,
    required this.sufficientData,
    required this.findings,
    required this.recommendations,
  });
}


/// Host/device facts supplied by Android or another platform audio API.
enum HostFormFactor { unknown, phone, tablet, laptop, desktop }
enum RouteTransport { unknown, builtIn, wired, bluetooth, usb, network }
enum RouteUsage { media, communications, explicitCarAudio }

class OutputRouteEvidence {
  final HostFormFactor hostFormFactor;
  final RouteTransport transport;
  final RouteUsage usage;
  final bool outputIsSink;
  final bool hasMediaCapability;
  final int routeIdentity;

  const OutputRouteEvidence({
    this.hostFormFactor = HostFormFactor.unknown,
    this.transport = RouteTransport.unknown,
    this.usage = RouteUsage.media,
    this.outputIsSink = true,
    this.hasMediaCapability = true,
    this.routeIdentity = 0,
  });
}

class OutputRouteProfile {
  final OutputDeviceKind kind;
  final double classificationConfidence;
  final double maxBassEnhancementDb;
  final double maxTotalAdaptiveBoostDb;
  final double bassProtectionStartHz;
  final int routeIdentity;

  const OutputRouteProfile({
    required this.kind,
    required this.classificationConfidence,
    required this.maxBassEnhancementDb,
    required this.maxTotalAdaptiveBoostDb,
    required this.bassProtectionStartHz,
    required this.routeIdentity,
  });
}

/// Output-route classification used when requesting an adaptive EQ proposal.
enum OutputDeviceKind {
  unknown, phoneSpeaker, tabletSpeaker, laptopSpeaker, headphones,
  wiredHeadphones, bluetoothHeadphones, usbDac, carAudio, homeStereo, custom
}

/// User-selected shaping mode for an advisory 31-band adaptive EQ plan.
enum AdaptiveEqMode {
  balanced, maximumBass, maximumMids, maximumTreble, maximumLoudness, custom
}

class AdaptiveEqPlanRequest {
  final OutputDeviceKind deviceKind;
  final double detectionConfidence;
  final OutputDeviceKind? manualDeviceKind;
  final int routeIdentity;
  final AcousticCalibrationProfile? calibration;
  final AdaptiveEqMode mode;
  final double availableHeadroomDb;
  final double safetyMarginDb;
  final List<double> customPriority;
  final double preferenceBassDb;
  final double preferenceMidsDb;
  final double preferenceTrebleDb;
  final double preferenceLoudnessDb;
  final double preferenceConfidence;
  final int preferenceObservations;
  final bool enabled;

  const AdaptiveEqPlanRequest({
    this.deviceKind = OutputDeviceKind.unknown,
    this.detectionConfidence = 0,
    this.manualDeviceKind,
    this.routeIdentity = 0,
    this.calibration,
    this.mode = AdaptiveEqMode.balanced,
    this.availableHeadroomDb = 0,
    this.safetyMarginDb = 1,
    this.customPriority = const [0.5, 0.5, 0.5],
    this.preferenceBassDb = 0,
    this.preferenceMidsDb = 0,
    this.preferenceTrebleDb = 0,
    this.preferenceLoudnessDb = 0,
    this.preferenceConfidence = 0,
    this.preferenceObservations = 0,
    this.enabled = true,
  });
}

/// Inputs to the unified control-thread intelligence coordinator.
class AutonomousIntelligenceRequest {
  final OutputRouteProfile device;
  final int routeIdentity;
  final AcousticCalibrationProfile? calibration;
  final AdaptiveEqMode eqMode;
  final List<double> customPriority;
  final List<double> requestedHeadroomDb;
  final List<double> headroomWeights;
  final double availableHeadroomDb;
  final double requiredPeakReductionDb;
  final double safetyMarginDb;
  final double virtualBassRequestedAmount;
  final double outputLowFrequencyCapability;
  final double preferenceBassDb;
  final double preferenceMidsDb;
  final double preferenceTrebleDb;
  final double preferenceLoudnessDb;
  final double preferenceConfidence;
  final int preferenceObservations;
  final bool adaptiveEqEnabled;
  final bool virtualBassEnabled;
  final bool enableAutoBass;
  final bool enableAutoPreamp;
  final bool enableAutoGain;
  final BassCharacterModelClass? modelBassCharacter;
  final bool modelBassCharacterAccepted;
  final double modelBassCharacterConfidence;
  final int trackGeneration;
  final int modelAssessmentGeneration;

  const AutonomousIntelligenceRequest({
    required this.device,
    required this.routeIdentity,
    this.calibration,
    this.eqMode = AdaptiveEqMode.balanced,
    this.customPriority = const [0.5, 0.5, 0.5],
    this.requestedHeadroomDb = const [2, 2, 1, 1],
    this.headroomWeights = const [1, 1, 1, 1],
    this.availableHeadroomDb = 6,
    this.requiredPeakReductionDb = 0,
    this.safetyMarginDb = 1,
    this.virtualBassRequestedAmount = 0,
    this.outputLowFrequencyCapability = 0.5,
    this.preferenceBassDb = 0,
    this.preferenceMidsDb = 0,
    this.preferenceTrebleDb = 0,
    this.preferenceLoudnessDb = 0,
    this.preferenceConfidence = 0,
    this.preferenceObservations = 0,
    this.adaptiveEqEnabled = true,
    this.virtualBassEnabled = false,
    this.enableAutoBass = true,
    this.enableAutoPreamp = false,
    this.enableAutoGain = false,
    this.modelBassCharacter,
    this.modelBassCharacterAccepted = false,
    this.modelBassCharacterConfidence = 0,
    this.trackGeneration = 0,
    this.modelAssessmentGeneration = 0,
  });

  /// Copy this request with the assessment from the same completed scan.
  /// Abstentions deliberately pass no accepted model evidence.
  AutonomousIntelligenceRequest withBassCharacterAssessment(
      BassCharacterScanAssessment assessment) {
    final accepted = assessment.model.valid && assessment.model.accepted;
    return AutonomousIntelligenceRequest(
      device: device,
      routeIdentity: routeIdentity,
      calibration: calibration,
      eqMode: eqMode,
      customPriority: customPriority,
      requestedHeadroomDb: requestedHeadroomDb,
      headroomWeights: headroomWeights,
      availableHeadroomDb: availableHeadroomDb,
      requiredPeakReductionDb: requiredPeakReductionDb,
      safetyMarginDb: safetyMarginDb,
      virtualBassRequestedAmount: virtualBassRequestedAmount,
      outputLowFrequencyCapability: outputLowFrequencyCapability,
      preferenceBassDb: preferenceBassDb,
      preferenceMidsDb: preferenceMidsDb,
      preferenceTrebleDb: preferenceTrebleDb,
      preferenceLoudnessDb: preferenceLoudnessDb,
      preferenceConfidence: preferenceConfidence,
      preferenceObservations: preferenceObservations,
      adaptiveEqEnabled: adaptiveEqEnabled,
      virtualBassEnabled: virtualBassEnabled,
      enableAutoBass: enableAutoBass,
      enableAutoPreamp: enableAutoPreamp,
      enableAutoGain: enableAutoGain,
      modelBassCharacter: accepted ? assessment.model.character : null,
      modelBassCharacterAccepted: accepted,
      modelBassCharacterConfidence: assessment.model.confidence,
      trackGeneration: trackGeneration,
      modelAssessmentGeneration: accepted ? assessment.trackGeneration : 0,
    );
  }

}

/// Combined decision returned by Psychic. Headroom grants are ordered:
/// adaptive EQ, bass enhancement, auto-preamp, auto-gain.
class AutonomousIntelligenceDecision {
  final bool valid;
  final int status;
  final int routeIdentity;
  final int trackGeneration;
  final AdaptiveEqPlan adaptiveEq;
  final bool bassValid;
  final double bassTargetBoostDb;
  final double bassConfidence;
  final int bassReasons;
  final int bassStrategy;
  final List<double> grantedHeadroomDb;
  final double totalAvailableHeadroomDb;
  final double reservedPeakReductionDb;
  final double reservedSafetyMarginDb;
  final double remainingHeadroomDb;
  final bool virtualBassEnabled;
  final double virtualBassAmount;
  final double virtualBassConfidence;
  final int virtualBassReason;
  final double virtualBassReservedHeadroomDb;
  final bool adaptiveEqEnabled;
  final bool enableAutoBass;
  final bool enableAutoPreamp;
  final bool enableAutoGain;

  const AutonomousIntelligenceDecision({
    required this.valid,
    required this.status,
    required this.routeIdentity,
    required this.trackGeneration,
    required this.adaptiveEq,
    required this.bassValid,
    required this.bassTargetBoostDb,
    required this.bassConfidence,
    required this.bassReasons,
    required this.bassStrategy,
    required this.grantedHeadroomDb,
    required this.totalAvailableHeadroomDb,
    required this.reservedPeakReductionDb,
    required this.reservedSafetyMarginDb,
    required this.remainingHeadroomDb,
    required this.virtualBassEnabled,
    required this.virtualBassAmount,
    required this.virtualBassConfidence,
    required this.virtualBassReason,
    required this.virtualBassReservedHeadroomDb,
    required this.adaptiveEqEnabled,
    required this.enableAutoBass,
    required this.enableAutoPreamp,
    required this.enableAutoGain,
  });
}

class AdaptiveEqPlan {
  final List<double> centerHz;
  final List<double> gainDb;
  final double confidence;
  final double positiveGainSumDb;
  final double availableBoostBudgetDb;
  final int status;
  final bool valid;

  const AdaptiveEqPlan({
    required this.centerHz,
    required this.gainDb,
    required this.confidence,
    required this.positiveGainSumDb,
    required this.availableBoostBudgetDb,
    required this.status,
    required this.valid,
  });
}

/// Background-only incremental whole-track analysis session.
///
/// The host owns decoding, worker scheduling, file access, and persistence.
/// Never call this API from an audio callback. PCM blocks are copied to native
/// memory for the duration of each call and are not retained by Psychic.
class DspTrackScanSession {
  DspTrackScanSession._(this._bindings, this._handle);

  final DspEngineBindings _bindings;
  final Pointer<DspTrackScanSessionNative> _handle;
  bool _disposed = false;

  static DspTrackScanSession create({DynamicLibrary? lib}) {
    final bindings = DspEngineBindings(lib ?? DspEngineBindings.openLib());
    final handle = bindings.dsp_track_scan_create();
    if (handle == nullptr) {
      throw DspException('dsp_track_scan_create failed');
    }
    return DspTrackScanSession._(bindings, handle);
  }

  void begin({double expectedDurationSeconds = 0}) {
    _ensure();
    _check(_bindings.dsp_track_scan_begin(_handle, expectedDurationSeconds));
  }

  void addAudioBlock(
    Float32List interleaved, {
    required int frames,
    required int channels,
    required double sampleRate,
  }) {
    _ensure();
    if (frames <= 0 || channels < 1 || channels > 8 ||
        interleaved.length < frames * channels) {
      throw ArgumentError('Invalid interleaved PCM dimensions');
    }
    final native = calloc<Float>(frames * channels);
    try {
      native.asTypedList(frames * channels).setAll(
          0, interleaved.take(frames * channels));
      _check(_bindings.dsp_track_scan_add_audio_block(
          _handle, native, frames, channels, sampleRate));
    } finally {
      calloc.free(native);
    }
  }

  void addMeasurements({
    required double rmsDb,
    required double peakDb,
    required double bassRmsDb,
    required double durationSeconds,
    int transition = 0,
    double transitionConfidence = 0,
  }) {
    _ensure();
    _check(_bindings.dsp_track_scan_add_block(
        _handle, rmsDb, peakDb, bassRmsDb, durationSeconds,
        transition, transitionConfidence));
  }

  void finalize() {
    _ensure();
    _check(_bindings.dsp_track_scan_finalize(_handle));
  }

  void cancel() {
    _ensure();
    _check(_bindings.dsp_track_scan_cancel(_handle));
  }

  TrackScanSnapshot get snapshot {
    _ensure();
    final native = calloc<DspTrackScanSnapshotNative>();
    try {
      _check(_bindings.dsp_track_scan_get_snapshot(_handle, native));
      final s = native.ref;
      final stateIndex = s.state.clamp(0, TrackScanState.values.length - 1).toInt();
      final a = s.analysis;
      final report = s.intelligence;
      final findings = <TrackScanFinding>[];
      final findingCount = report.finding_count.clamp(0, 6);
      for (var i = 0; i < findingCount; i++) {
        final f = report.findings[i];
        findings.add(TrackScanFinding(
            f.trait, f.confidence, f.primary_evidence, f.secondary_evidence));
      }
      final advice = <TrackScanAdvice>[];
      final adviceCount = report.recommendation_count.clamp(0, 6);
      for (var i = 0; i < adviceCount; i++) {
        final item = report.recommendations[i];
        advice.add(TrackScanAdvice(
            item.recommendation, item.confidence, item.supporting_trait));
      }
      return TrackScanSnapshot(
        state: TrackScanState.values[stateIndex],
        expectedDurationSeconds: s.expected_duration_seconds,
        processedDurationSeconds: s.processed_duration_seconds,
        progress: s.progress,
        reportReady: s.report_ready != 0,
        metrics: {
          'integratedRmsDb': a.integrated_rms_db,
          'bassRmsDb': a.bass_rms_db,
          'bassProminenceDb': a.bass_prominence_db,
          'spectralConfidence': a.spectral_confidence,
          'samplePeakDb': a.sample_peak_db,
          'requiredSamplePeakReductionDb': a.required_sample_peak_reduction_db,
          'truePeakDb': a.true_peak_db,
          'requiredTruePeakReductionDb': a.required_true_peak_reduction_db,
          'truePeakConfidence': a.true_peak_confidence,
          'requiredOutputReductionDb': a.required_output_reduction_db,
          'meanCrestDb': a.mean_crest_db,
          'maxCrestDb': a.max_crest_db,
          'crestP90Db': a.crest_p90_db,
          'highCrestSecondsRatio': a.high_crest_seconds_ratio,
          'loudnessP10Db': a.loudness_p10_db,
          'loudnessP50Db': a.loudness_p50_db,
          'loudnessP95Db': a.loudness_p95_db,
          'loudnessRangeDb': a.loudness_range_db,
          'risingSeconds': a.rising_seconds,
          'fallingSeconds': a.falling_seconds,
          'transitionSeconds': a.transition_seconds,
          'activeSeconds': a.active_seconds,
          'silenceSeconds': a.silence_seconds,
        },
        bandRmsDb: List<double>.generate(8, (i) => a.band_rms_db[i]),
        bandProminenceDb:
            List<double>.generate(8, (i) => a.band_prominence_db[i]),
        sufficientData: report.sufficient_data != 0,
        findings: findings,
        recommendations: advice,
      );
    } finally {
      calloc.free(native);
    }
  }



  /// Run the same versioned feature extractor used by the offline training
  /// pipeline, compare the model with Psychic's heuristic on this scan, and
  /// select the model only when its calibrated policy accepts the prediction.
  /// Host/control-thread only; never call from the render callback.
  BassCharacterScanAssessment assessBassCharacterModel(
      BassCharacterModelPayload model, {required int trackGeneration}) {
    if (model.featureSchemaVersion == 2) {
      return assessBassCharacterModelV2(model, trackGeneration: trackGeneration);
    }

    _ensure();
    if (trackGeneration <= 0) {
      throw ArgumentError.value(trackGeneration, 'trackGeneration',
          'Must be a positive track generation');
    }
    final nativeFeatures = calloc<Float>(19);
    final heuristicClass = calloc<Uint32>();
    final heuristicConfidence = calloc<Float>();
    final nativeModel = calloc<DspBassCharacterModelNative>();
    final nativeDecision = calloc<DspBassCharacterModelDecisionNative>();
    try {
      _check(_bindings.dsp_track_scan_extract_content_features(
          _handle, nativeFeatures, heuristicClass, heuristicConfidence));
      nativeModel.ref
        ..model_schema_version = 2
        ..feature_schema_version = 1
        ..feature_count = 19
        ..class_count = model.classIds.length
        ..temperature = model.temperature
        ..global_minimum_probability = model.globalMinimumProbability;
      if (model.classIds.length < 2 || model.classIds.length > 5 ||
          model.weights.length != model.classIds.length ||
          model.biases.length != model.classIds.length ||
          model.classMinimumProbabilities.length != model.classIds.length) {
        throw ArgumentError('Invalid bass model dimensions');
      }
      for (var c = 0; c < model.classIds.length; c++) {
        if (model.weights[c].length != 19) {
          throw ArgumentError('Bass model weight rows must contain 19 values');
        }
        nativeModel.ref.class_ids[c] = model.classIds[c].index;
        nativeModel.ref.biases[c] = model.biases[c];
        nativeModel.ref.class_minimum_probability[c] =
            model.classMinimumProbabilities[c];
        for (var k = 0; k < 19; k++) {
          nativeModel.ref.weights[c * 19 + k] = model.weights[c][k];
        }
      }
      _check(_bindings.dsp_bass_character_model_predict(
          nativeModel, nativeFeatures, nativeDecision));
      final result = nativeDecision.ref;
      final heuristicId = heuristicClass.value;
      if (result.character >= BassCharacterModelClass.values.length ||
          heuristicId >= BassCharacterModelClass.values.length) {
        throw StateError('Native bass classifier returned an invalid class');
      }
      final heuristic = BassCharacterModelClass.values[heuristicId];
      final modelPrediction = BassCharacterModelPrediction(
        valid: result.valid != 0,
        accepted: result.accepted != 0,
        character: BassCharacterModelClass.values[result.character],
        confidence: result.confidence,
      );
      final useModel = modelPrediction.valid && modelPrediction.accepted;
      return BassCharacterScanAssessment(
        model: modelPrediction,
        heuristicCharacter: heuristic,
        heuristicConfidence: heuristicConfidence.value,
        effectiveCharacter: useModel ? modelPrediction.character : heuristic,
        effectiveConfidence: useModel
            ? modelPrediction.confidence : heuristicConfidence.value,
        features: List<double>.generate(19, (i) => nativeFeatures[i]),
        trackGeneration: trackGeneration,
      );
    } finally {
      calloc.free(nativeFeatures);
      calloc.free(heuristicClass);
      calloc.free(heuristicConfidence);
      calloc.free(nativeModel);
      calloc.free(nativeDecision);
    }
  }

  BassCharacterScanAssessment assessBassCharacterModelV2(
      BassCharacterModelPayload model, {required int trackGeneration}) {
    _ensure();
    if (model.featureSchemaVersion != 2) {
      throw ArgumentError('Schema-v2 scan assessment requires a schema-v2 model');
    }
    if (trackGeneration <= 0) {
      throw ArgumentError.value(trackGeneration, 'trackGeneration',
          'Must be a positive track generation');
    }
    final nativeFeatures = calloc<Float>(23);
    final heuristicClass = calloc<Uint32>();
    final heuristicConfidence = calloc<Float>();
    final nativeModel = calloc<DspBassCharacterModelV2Native>();
    final nativeDecision = calloc<DspBassCharacterModelDecisionNative>();
    try {
      _check(_bindings.dsp_track_scan_extract_content_features_v2(
          _handle, nativeFeatures, heuristicClass, heuristicConfidence));
      nativeModel.ref
        ..model_schema_version = 2
        ..feature_schema_version = 2
        ..feature_count = 23
        ..class_count = model.classIds.length
        ..temperature = model.temperature
        ..global_minimum_probability = model.globalMinimumProbability;
      if (model.classIds.length < 2 || model.classIds.length > 5 ||
          model.weights.length != model.classIds.length ||
          model.biases.length != model.classIds.length ||
          model.classMinimumProbabilities.length != model.classIds.length) {
        throw ArgumentError('Invalid bass model dimensions');
      }
      for (var c = 0; c < model.classIds.length; c++) {
        if (model.weights[c].length != 23) {
          throw ArgumentError('Bass model weight rows must contain 23 values');
        }
        nativeModel.ref.class_ids[c] = model.classIds[c].index;
        nativeModel.ref.biases[c] = model.biases[c];
        nativeModel.ref.class_minimum_probability[c] =
            model.classMinimumProbabilities[c];
        for (var k = 0; k < 23; k++) {
          nativeModel.ref.weights[c * 23 + k] = model.weights[c][k];
        }
      }
      _check(_bindings.dsp_bass_character_model_predict_v2(
          nativeModel, nativeFeatures, nativeDecision));
      final result = nativeDecision.ref;
      final heuristicId = heuristicClass.value;
      if (result.character >= BassCharacterModelClass.values.length ||
          heuristicId >= BassCharacterModelClass.values.length) {
        throw StateError('Native bass classifier returned an invalid class');
      }
      final heuristic = BassCharacterModelClass.values[heuristicId];
      final modelPrediction = BassCharacterModelPrediction(
        valid: result.valid != 0,
        accepted: result.accepted != 0,
        character: BassCharacterModelClass.values[result.character],
        confidence: result.confidence,
      );
      final useModel = modelPrediction.valid && modelPrediction.accepted;
      return BassCharacterScanAssessment(
        model: modelPrediction,
        heuristicCharacter: heuristic,
        heuristicConfidence: heuristicConfidence.value,
        effectiveCharacter: useModel ? modelPrediction.character : heuristic,
        effectiveConfidence: useModel
            ? modelPrediction.confidence : heuristicConfidence.value,
        features: List<double>.generate(23, (i) => nativeFeatures[i]),
        trackGeneration: trackGeneration,
      );
    } finally {
      calloc.free(nativeFeatures);
      calloc.free(heuristicClass);
      calloc.free(heuristicConfidence);
      calloc.free(nativeModel);
      calloc.free(nativeDecision);
    }
  }

  /// Build a unified autonomous decision from this completed scan.
  /// This computes policy only; it does not mutate a live engine.
  AutonomousIntelligenceDecision decideAutonomousIntelligence(
      AutonomousIntelligenceRequest request) {
    _ensure();
    if (request.customPriority.length != 3 ||
        request.requestedHeadroomDb.length != 4 ||
        request.headroomWeights.length != 4) {
      throw ArgumentError('Autonomous intelligence requires 3 EQ priorities and 4 headroom demands/weights');
    }
    final nativeRequest = calloc<DspAutonomousIntelligenceRequestNative>();
    final nativeDecision = calloc<DspAutonomousIntelligenceDecisionNative>();
    try {
      final device = nativeRequest.ref.device;
      device
        ..kind = request.device.kind.index
        ..classification_confidence = request.device.classificationConfidence
        ..max_bass_enhancement_db = request.device.maxBassEnhancementDb
        ..max_total_adaptive_boost_db = request.device.maxTotalAdaptiveBoostDb
        ..bass_protection_start_hz = request.device.bassProtectionStartHz
        ..route_identity = request.device.routeIdentity;
      final calibration = request.calibration;
      if (calibration != null) {
        if (calibration.correctionDb.length != 8) {
          throw ArgumentError.value(calibration.correctionDb.length,
              'calibration.correctionDb', 'Exactly eight values are required');
        }
        for (var i = 0; i < 8; i++) {
          nativeRequest.ref.calibration.correction_db[i] =
              calibration.correctionDb[i];
        }
        nativeRequest.ref.calibration
          ..confidence = calibration.confidence
          ..measurement_count = calibration.measurementCount
          ..route_identity = calibration.routeIdentity
          ..valid = 1;
      }
      nativeRequest.ref
        ..route_identity = request.routeIdentity
        ..eq_mode = request.eqMode.index
        ..available_headroom_db = request.availableHeadroomDb
        ..required_peak_reduction_db = request.requiredPeakReductionDb
        ..safety_margin_db = request.safetyMarginDb
        ..virtual_bass_requested_amount = request.virtualBassRequestedAmount
        ..output_low_frequency_capability = request.outputLowFrequencyCapability
        ..adaptive_eq_enabled = request.adaptiveEqEnabled ? 1 : 0
        ..virtual_bass_enabled = request.virtualBassEnabled ? 1 : 0
        ..enable_auto_bass = request.enableAutoBass ? 1 : 0
        ..enable_auto_preamp = request.enableAutoPreamp ? 1 : 0
        ..enable_auto_gain = request.enableAutoGain ? 1 : 0
        ..model_bass_character_valid = request.modelBassCharacter == null ? 0 : 1
        ..model_bass_character_accepted = request.modelBassCharacterAccepted ? 1 : 0
        ..model_bass_character = request.modelBassCharacter?.index ?? 0
        ..model_bass_character_confidence = request.modelBassCharacterConfidence
        ..track_generation = request.trackGeneration
        ..model_assessment_generation = request.modelAssessmentGeneration;
      for (var i = 0; i < 3; i++) {
        nativeRequest.ref.custom_priority[i] = request.customPriority[i];
      }
      for (var i = 0; i < 4; i++) {
        nativeRequest.ref.requested_headroom_db[i] =
            request.requestedHeadroomDb[i];
        nativeRequest.ref.headroom_weight[i] = request.headroomWeights[i];
      }
      nativeRequest.ref.listener_preferences
        ..bass_db = request.preferenceBassDb
        ..mids_db = request.preferenceMidsDb
        ..treble_db = request.preferenceTrebleDb
        ..loudness_db = request.preferenceLoudnessDb
        ..confidence = request.preferenceConfidence
        ..observations = request.preferenceObservations;
      _check(_bindings.dsp_autonomous_intelligence_decide(
          _handle, nativeRequest, nativeDecision));
      return _readAutonomousIntelligenceDecision(nativeDecision.ref);
    } finally {
      calloc.free(nativeRequest);
      calloc.free(nativeDecision);
    }
  }

  /// Compute and publish a unified decision to the existing live engine
  /// controls. Run on a host/control thread, never from the render callback.
  /// Manual EQ is not touched.
  AutonomousIntelligenceDecision decideAndApplyAutonomousIntelligence(
      DspEngine engine, AutonomousIntelligenceRequest request) {
    _ensure();
    engine._ensure();
    if (request.trackGeneration <= 0) {
      throw ArgumentError.value(request.trackGeneration, 'trackGeneration',
          'Generation-checked publication requires a positive current track generation');
    }
    if (request.customPriority.length != 3 ||
        request.requestedHeadroomDb.length != 4 ||
        request.headroomWeights.length != 4) {
      throw ArgumentError('Autonomous intelligence requires 3 EQ priorities and 4 headroom demands/weights');
    }
    final nativeRequest = calloc<DspAutonomousIntelligenceRequestNative>();
    final nativeDecision = calloc<DspAutonomousIntelligenceDecisionNative>();
    try {
      final device = nativeRequest.ref.device;
      device
        ..kind = request.device.kind.index
        ..classification_confidence = request.device.classificationConfidence
        ..max_bass_enhancement_db = request.device.maxBassEnhancementDb
        ..max_total_adaptive_boost_db = request.device.maxTotalAdaptiveBoostDb
        ..bass_protection_start_hz = request.device.bassProtectionStartHz
        ..route_identity = request.device.routeIdentity;
      final calibration = request.calibration;
      if (calibration != null) {
        if (calibration.correctionDb.length != 8) {
          throw ArgumentError.value(calibration.correctionDb.length,
              'calibration.correctionDb', 'Exactly eight values are required');
        }
        for (var i = 0; i < 8; i++) {
          nativeRequest.ref.calibration.correction_db[i] =
              calibration.correctionDb[i];
        }
        nativeRequest.ref.calibration
          ..confidence = calibration.confidence
          ..measurement_count = calibration.measurementCount
          ..route_identity = calibration.routeIdentity
          ..valid = 1;
      }
      nativeRequest.ref
        ..route_identity = request.routeIdentity
        ..eq_mode = request.eqMode.index
        ..available_headroom_db = request.availableHeadroomDb
        ..required_peak_reduction_db = request.requiredPeakReductionDb
        ..safety_margin_db = request.safetyMarginDb
        ..virtual_bass_requested_amount = request.virtualBassRequestedAmount
        ..output_low_frequency_capability = request.outputLowFrequencyCapability
        ..adaptive_eq_enabled = request.adaptiveEqEnabled ? 1 : 0
        ..virtual_bass_enabled = request.virtualBassEnabled ? 1 : 0
        ..enable_auto_bass = request.enableAutoBass ? 1 : 0
        ..enable_auto_preamp = request.enableAutoPreamp ? 1 : 0
        ..enable_auto_gain = request.enableAutoGain ? 1 : 0;
      for (var i = 0; i < 3; i++) {
        nativeRequest.ref.custom_priority[i] = request.customPriority[i];
      }
      for (var i = 0; i < 4; i++) {
        nativeRequest.ref.requested_headroom_db[i] =
            request.requestedHeadroomDb[i];
        nativeRequest.ref.headroom_weight[i] = request.headroomWeights[i];
      }
      nativeRequest.ref.listener_preferences
        ..bass_db = request.preferenceBassDb
        ..mids_db = request.preferenceMidsDb
        ..treble_db = request.preferenceTrebleDb
        ..loudness_db = request.preferenceLoudnessDb
        ..confidence = request.preferenceConfidence
        ..observations = request.preferenceObservations;
      _check(_bindings.dsp_autonomous_intelligence_decide(
          _handle, nativeRequest, nativeDecision));
      if (nativeDecision.ref.valid == 0) {
        return _readAutonomousIntelligenceDecision(nativeDecision.ref);
      }
      _check(_bindings.dsp_apply_autonomous_intelligence_decision_for_generation(
          engine._handle, nativeDecision, request.trackGeneration));
      return _readAutonomousIntelligenceDecision(nativeDecision.ref);
    } finally {
      calloc.free(nativeRequest);
      calloc.free(nativeDecision);
    }
  }

  AutonomousIntelligenceDecision _readAutonomousIntelligenceDecision(
      DspAutonomousIntelligenceDecisionNative native) {
    final plan = native.adaptive_eq;
    final count = plan.band_count.clamp(0, 31).toInt();
    return AutonomousIntelligenceDecision(
      valid: native.valid != 0,
      status: native.status,
      routeIdentity: native.route_identity,
      trackGeneration: native.track_generation,
      adaptiveEq: AdaptiveEqPlan(
        centerHz: List<double>.generate(count, (i) => plan.center_hz[i]),
        gainDb: List<double>.generate(count, (i) => plan.gain_db[i]),
        confidence: plan.confidence,
        positiveGainSumDb: plan.positive_gain_sum_db,
        availableBoostBudgetDb: plan.available_boost_budget_db,
        status: plan.status,
        valid: plan.valid != 0,
      ),
      bassValid: native.bass_valid != 0,
      bassTargetBoostDb: native.bass_target_boost_db,
      bassConfidence: native.bass_confidence,
      bassReasons: native.bass_reasons,
      bassStrategy: native.bass_strategy,
      grantedHeadroomDb:
          List<double>.generate(4, (i) => native.granted_headroom_db[i]),
      totalAvailableHeadroomDb: native.total_available_headroom_db,
      reservedPeakReductionDb: native.reserved_peak_reduction_db,
      reservedSafetyMarginDb: native.reserved_safety_margin_db,
      remainingHeadroomDb: native.remaining_headroom_db,
      virtualBassEnabled: native.virtual_bass_enabled != 0,
      virtualBassAmount: native.virtual_bass_amount,
      virtualBassConfidence: native.virtual_bass_confidence,
      virtualBassReason: native.virtual_bass_reason,
      virtualBassReservedHeadroomDb: native.virtual_bass_reserved_headroom_db,
      adaptiveEqEnabled: native.adaptive_eq_enabled != 0,
      enableAutoBass: native.enable_auto_bass != 0,
      enableAutoPreamp: native.enable_auto_preamp != 0,
      enableAutoGain: native.enable_auto_gain != 0,
    );
  }

  /// Build a host-reviewable adaptive EQ proposal from this completed scan.
  /// This does not apply or enable EQ; the host must explicitly approve and
  /// pass the selected gains to DspEngine's adaptive EQ controls.
  AdaptiveEqPlan buildAdaptiveEqPlan(AdaptiveEqPlanRequest request) {
    _ensure();
    if (request.customPriority.length != 3) {
      throw ArgumentError.value(request.customPriority.length,
          'customPriority', 'Exactly three priority weights are required');
    }
    final nativeRequest = calloc<DspAdaptiveEqRequestNative>();
    final nativePlan = calloc<DspAdaptiveEqPlanNative>();
    try {
      nativeRequest.ref
        ..detected_device_kind = request.deviceKind.index
        ..detection_confidence = request.detectionConfidence
        ..has_manual_override = request.manualDeviceKind == null ? 0 : 1
        ..manual_device_kind = request.manualDeviceKind?.index ?? 0
        ..route_identity = request.routeIdentity
        ..mode = request.mode.index
        ..available_headroom_db = request.availableHeadroomDb
        ..safety_margin_db = request.safetyMarginDb
        ..enabled = request.enabled ? 1 : 0;
      for (var i = 0; i < 3; i++) {
        nativeRequest.ref.custom_priority[i] = request.customPriority[i];
      }
      final calibration = request.calibration;
      if (calibration != null) {
        if (calibration.correctionDb.length != 8) {
          throw ArgumentError.value(calibration.correctionDb.length,
              'calibration.correctionDb', 'Exactly eight values are required');
        }
        for (var i = 0; i < 8; i++) {
          nativeRequest.ref.calibration.correction_db[i] =
              calibration.correctionDb[i];
        }
        nativeRequest.ref.calibration
          ..confidence = calibration.confidence
          ..measurement_count = calibration.measurementCount
          ..route_identity = calibration.routeIdentity
          ..valid = 1;
      }
      nativeRequest.ref.listener_preferences
        ..bass_db = request.preferenceBassDb
        ..mids_db = request.preferenceMidsDb
        ..treble_db = request.preferenceTrebleDb
        ..loudness_db = request.preferenceLoudnessDb
        ..confidence = request.preferenceConfidence
        ..observations = request.preferenceObservations;
      _check(_bindings.dsp_track_scan_build_adaptive_eq_plan(
          _handle, nativeRequest, nativePlan));
      final result = nativePlan.ref;
      final count = result.band_count.clamp(0, 31).toInt();
      return AdaptiveEqPlan(
        centerHz: List<double>.generate(count, (i) => result.center_hz[i]),
        gainDb: List<double>.generate(count, (i) => result.gain_db[i]),
        confidence: result.confidence,
        positiveGainSumDb: result.positive_gain_sum_db,
        availableBoostBudgetDb: result.available_boost_budget_db,
        status: result.status,
        valid: result.valid != 0,
      );
    } finally {
      calloc.free(nativeRequest);
      calloc.free(nativePlan);
    }
  }

  /// Build and apply a completed scan's adaptive plan in one native call.
  /// This is the autonomous path: disabling the request clears and disables
  /// only the adaptive bank. The engine's manual EQ is never modified.
  AdaptiveEqPlan buildAndApplyAdaptiveEqPlan(
      DspEngine engine, AdaptiveEqPlanRequest request) {
    _ensure();
    if (request.customPriority.length != 3) {
      throw ArgumentError.value(request.customPriority.length,
          'customPriority', 'Exactly three priority weights are required');
    }
    final nativeRequest = calloc<DspAdaptiveEqRequestNative>();
    final nativePlan = calloc<DspAdaptiveEqPlanNative>();
    try {
      nativeRequest.ref
        ..detected_device_kind = request.deviceKind.index
        ..detection_confidence = request.detectionConfidence
        ..has_manual_override = request.manualDeviceKind == null ? 0 : 1
        ..manual_device_kind = request.manualDeviceKind?.index ?? 0
        ..route_identity = request.routeIdentity
        ..mode = request.mode.index
        ..available_headroom_db = request.availableHeadroomDb
        ..safety_margin_db = request.safetyMarginDb
        ..enabled = request.enabled ? 1 : 0;
      for (var i = 0; i < 3; i++) {
        nativeRequest.ref.custom_priority[i] = request.customPriority[i];
      }
      final calibration = request.calibration;
      if (calibration != null) {
        if (calibration.correctionDb.length != 8) {
          throw ArgumentError.value(calibration.correctionDb.length,
              'calibration.correctionDb', 'Exactly eight values are required');
        }
        for (var i = 0; i < 8; i++) {
          nativeRequest.ref.calibration.correction_db[i] =
              calibration.correctionDb[i];
        }
        nativeRequest.ref.calibration
          ..confidence = calibration.confidence
          ..measurement_count = calibration.measurementCount
          ..route_identity = calibration.routeIdentity
          ..valid = 1;
      }
      nativeRequest.ref.listener_preferences
        ..bass_db = request.preferenceBassDb
        ..mids_db = request.preferenceMidsDb
        ..treble_db = request.preferenceTrebleDb
        ..loudness_db = request.preferenceLoudnessDb
        ..confidence = request.preferenceConfidence
        ..observations = request.preferenceObservations;
      _check(_bindings.dsp_track_scan_build_and_apply_adaptive_eq_plan(
          engine._handle, _handle, nativeRequest, nativePlan));
      final result = nativePlan.ref;
      final count = result.band_count.clamp(0, 31).toInt();
      return AdaptiveEqPlan(
        centerHz: List<double>.generate(count, (i) => result.center_hz[i]),
        gainDb: List<double>.generate(count, (i) => result.gain_db[i]),
        confidence: result.confidence,
        positiveGainSumDb: result.positive_gain_sum_db,
        availableBoostBudgetDb: result.available_boost_budget_db,
        status: result.status,
        valid: result.valid != 0,
      );
    } finally {
      calloc.free(nativeRequest);
      calloc.free(nativePlan);
    }
  }

  void dispose() {
    if (_disposed) return;
    _bindings.dsp_track_scan_destroy(_handle);
    _disposed = true;
  }

  void _ensure() {
    if (_disposed) throw StateError('DspTrackScanSession disposed');
  }

  void _check(int code) {
    if (code != 0) throw DspException('Track scan error $code');
  }
}


/// Coordinates independent active/incoming deck scans and adaptive EQ plans.
///
/// The host decoder feeds PCM on a worker thread through [addAudioBlock].
/// [finalizeAndApply] and all engine mutations must run on a host/control
/// thread, never from the audio render callback. Each deck has its own scan,
/// engine, and generation. Replacing a track or changing the output route
/// invalidates older work so a late scan cannot update the wrong deck/route.
class DspAdaptiveEqDeckCoordinator {
  DspAdaptiveEqDeckCoordinator({int routeIdentity = 0})
      : _routeIdentity = routeIdentity;

  int _routeIdentity;
  int _generation = 0;
  bool _disposed = false;
  final Map<String, _AdaptiveEqDeckWork> _decks = {};

  int get routeIdentity => _routeIdentity;

  /// Start or replace a deck's scan. Returns its generation token.
  int beginTrack(
    String deckId,
    DspEngine engine,
    AdaptiveEqPlanRequest request, {
    double expectedDurationSeconds = 0,
    DynamicLibrary? lib,
  }) {
    _ensure();
    if (deckId.isEmpty) throw ArgumentError.value(deckId, 'deckId');
    if (request.routeIdentity != _routeIdentity) {
      throw ArgumentError('Request route identity does not match coordinator route');
    }
    for (final entry in _decks.entries) {
      if (entry.key != deckId && identical(entry.value.engine, engine)) {
        throw ArgumentError('Each deck must use its own DspEngine instance');
      }
    }
    _invalidateDeck(deckId);
    // Never let the previous track's plan color a newly loaded track while
    // its scan is still running.
    engine.setAdaptiveEqGains(List<double>.filled(31, 0));
    engine.setAdaptiveEqEnabled(false);
    final scan = DspTrackScanSession.create(lib: lib);
    scan.begin(expectedDurationSeconds: expectedDurationSeconds);
    final token = ++_generation;
    _decks[deckId] = _AdaptiveEqDeckWork(
      engine: engine,
      scan: scan,
      generation: token,
      routeIdentity: _routeIdentity,
      request: request,
    );
    return token;
  }

  /// Feed decoded PCM for the currently registered deck scan.
  void addAudioBlock(
    String deckId,
    Float32List interleaved, {
    required int frames,
    required int channels,
    required double sampleRate,
  }) {
    final work = _workFor(deckId);
    if (work.completed) throw StateError('Deck scan is already completed');
    work.scan.addAudioBlock(interleaved,
        frames: frames, channels: channels, sampleRate: sampleRate);
  }

  /// Finalize the scan and autonomously apply its plan if the generation and
  /// route are still current. Returns null for stale work, otherwise the plan.
  AdaptiveEqPlan? finalizeAndApply(String deckId, int generation) {
    final work = _decks[deckId];
    if (work == null || work.generation != generation ||
        work.routeIdentity != _routeIdentity) {
      return null;
    }
    if (work.completed) throw StateError('Deck scan already finalized');
    work.scan.finalize();
    final snapshot = work.scan.snapshot;
    if (snapshot.state != TrackScanState.completed || !snapshot.reportReady) {
      throw StateError('Track scan did not produce a completed report');
    }
    final plan = work.scan.buildAndApplyAdaptiveEqPlan(
        work.engine, work.request);
    if (!plan.valid) throw StateError('Adaptive EQ planner returned an invalid plan');
    work.completed = true;
    return plan;
  }

  /// Re-plan a completed deck after mode, preference, headroom, or calibration
  /// settings change. The request must still refer to the current route.
  AdaptiveEqPlan reapply(String deckId, AdaptiveEqPlanRequest request) {
    final work = _workFor(deckId);
    if (!work.completed) throw StateError('Deck scan is not completed');
    if (request.routeIdentity != _routeIdentity ||
        work.routeIdentity != _routeIdentity) {
      throw StateError('Cannot apply a plan for a stale output route');
    }
    final plan = work.scan.buildAndApplyAdaptiveEqPlan(work.engine, request);
    if (!plan.valid) throw StateError('Adaptive EQ planner returned an invalid plan');
    work.request = request;
    return plan;
  }

  /// Change route identity. In-flight scans are cancelled and every registered
  /// deck's adaptive bank is cleared; manual EQ is left untouched.
  void updateRoute(int nextRouteIdentity) {
    _ensure();
    if (nextRouteIdentity == _routeIdentity) return;
    _routeIdentity = nextRouteIdentity;
    for (final work in _decks.values) {
      if (!work.completed) {
        try { work.scan.cancel(); } catch (_) {}
      }
      work.engine.setAdaptiveEqGains(List<double>.filled(31, 0));
      work.engine.setAdaptiveEqEnabled(false);
      work.scan.dispose();
    }
    _decks.clear();
  }

  /// Disable adaptive EQ on all decks without changing manual EQ. Re-enable
  /// and re-plan with [reapply] after the host supplies current settings.
  void disableAll() {
    _ensure();
    for (final work in _decks.values) {
      work.engine.setAdaptiveEqGains(List<double>.filled(31, 0));
      work.engine.setAdaptiveEqEnabled(false);
    }
  }

  void cancelTrack(String deckId) {
    final work = _decks.remove(deckId);
    if (work == null) return;
    if (!work.completed) {
      try { work.scan.cancel(); } catch (_) {}
    }
    work.scan.dispose();
  }

  TrackScanSnapshot snapshot(String deckId) => _workFor(deckId).scan.snapshot;

  void dispose() {
    if (_disposed) return;
    for (final deckId in _decks.keys.toList()) {
      cancelTrack(deckId);
    }
    _disposed = true;
  }

  _AdaptiveEqDeckWork _workFor(String deckId) {
    _ensure();
    final work = _decks[deckId];
    if (work == null) throw StateError('No active scan for deck "$deckId"');
    if (work.routeIdentity != _routeIdentity) {
      throw StateError('Deck scan belongs to a stale output route');
    }
    return work;
  }

  void _invalidateDeck(String deckId) {
    final previous = _decks.remove(deckId);
    if (previous == null) return;
    if (!previous.completed) {
      try { previous.scan.cancel(); } catch (_) {}
    }
    previous.scan.dispose();
  }

  void _ensure() {
    if (_disposed) throw StateError('DspAdaptiveEqDeckCoordinator disposed');
  }
}


/// Owns the complete unified-intelligence lifecycle for simultaneous decks.
///
/// Each active/incoming deck owns a distinct engine and scan. Decoded PCM is
/// supplied off the render callback; finalization, re-planning, and engine
/// publication are host/control-thread operations. Generations and route
/// identities prevent a late scan from publishing onto a replacement track.
class DspAutonomousIntelligenceDeckCoordinator {
  DspAutonomousIntelligenceDeckCoordinator({int routeIdentity = 0})
      : _routeIdentity = routeIdentity;

  int _routeIdentity;
  int _generation = 0;
  bool _disposed = false;
  final Map<String, _AutonomousIntelligenceDeckWork> _decks = {};

  int get routeIdentity => _routeIdentity;

  int beginTrack(
    String deckId,
    DspEngine engine,
    AutonomousIntelligenceRequest request, {
    double expectedDurationSeconds = 0,
    DynamicLibrary? lib,
  }) {
    _ensure();
    if (deckId.isEmpty) throw ArgumentError.value(deckId, 'deckId');
    _validateRequestRoute(request);
    for (final entry in _decks.entries) {
      if (entry.key != deckId && identical(entry.value.engine, engine)) {
        throw ArgumentError('Each simultaneous deck must own a distinct DspEngine');
      }
    }
    _invalidateDeck(deckId);
    // Clear the previous track's complete autonomous state before scanning.
    // This is control-thread work and does not touch the manual EQ bank.
    engine.resetAutonomousIntelligenceControls();
    final scan = DspTrackScanSession.create(lib: lib);
    try {
      scan.begin(expectedDurationSeconds: expectedDurationSeconds);
    } catch (_) {
      scan.dispose();
      rethrow;
    }
    final token = ++_generation;
    _decks[deckId] = _AutonomousIntelligenceDeckWork(
      engine: engine,
      scan: scan,
      generation: token,
      routeIdentity: _routeIdentity,
      request: request,
    );
    return token;
  }

  void addAudioBlock(
    String deckId,
    Float32List interleaved, {
    required int frames,
    required int channels,
    required double sampleRate,
  }) {
    final work = _workFor(deckId);
    if (work.completed) throw StateError('Deck scan is already completed');
    work.scan.addAudioBlock(interleaved,
        frames: frames, channels: channels, sampleRate: sampleRate);
  }

  /// Returns null when the token/route is stale. A valid completed scan is
  /// converted into and publishes one unified decision for this deck.
  AutonomousIntelligenceDecision? finalizeAndApply(
      String deckId, int generation) {
    final work = _decks[deckId];
    if (work == null || work.generation != generation ||
        work.routeIdentity != _routeIdentity) {
      return null;
    }
    if (work.completed) throw StateError('Deck scan already finalized');
    work.scan.finalize();
    final snapshot = work.scan.snapshot;
    if (snapshot.state != TrackScanState.completed || !snapshot.reportReady) {
      throw StateError('Track scan did not produce a completed report');
    }
    if (work.request.routeIdentity != _routeIdentity ||
        work.request.device.routeIdentity != _routeIdentity) {
      return null;
    }
    // The scan itself is now reusable even if policy evaluation rejects the
    // current inputs; the host may correct them and call reapply().
    work.completed = true;
    final decision = work.scan.decideAndApplyAutonomousIntelligence(
        work.engine, work.request);
    if (!decision.valid || decision.routeIdentity != _routeIdentity) {
      throw StateError('Autonomous intelligence returned an invalid or stale decision');
    }
    return decision;
  }

  /// Recompute and apply from the retained completed scan after preferences,
  /// mode, calibration, device profile, or headroom inputs change.
  AutonomousIntelligenceDecision reapply(
      String deckId, AutonomousIntelligenceRequest request) {
    final work = _workFor(deckId);
    if (!work.completed) throw StateError('Deck scan is not completed');
    _validateRequestRoute(request);
    final decision = work.scan.decideAndApplyAutonomousIntelligence(
        work.engine, request);
    if (!decision.valid || decision.routeIdentity != _routeIdentity) {
      throw StateError('Autonomous intelligence returned an invalid or stale decision');
    }
    work.request = request;
    return decision;
  }

  /// Route changes invalidate all scan generations and clear every engine's
  /// Psychic-owned automatic controls. Manual EQ and user controls survive.
  void updateRoute(int nextRouteIdentity) {
    _ensure();
    if (nextRouteIdentity == _routeIdentity) return;
    _routeIdentity = nextRouteIdentity;
    for (final work in _decks.values) {
      if (!work.completed) {
        try { work.scan.cancel(); } catch (_) {}
      }
      work.engine.resetAutonomousIntelligenceControls();
      work.scan.dispose();
    }
    _decks.clear();
  }

  void cancelTrack(String deckId) {
    final work = _decks.remove(deckId);
    if (work == null) return;
    if (!work.completed) {
      try { work.scan.cancel(); } catch (_) {}
    }
    work.engine.resetAutonomousIntelligenceControls();
    work.scan.dispose();
  }

  TrackScanSnapshot snapshot(String deckId) => _workFor(deckId).scan.snapshot;

  void dispose() {
    if (_disposed) return;
    for (final deckId in _decks.keys.toList()) {
      cancelTrack(deckId);
    }
    _disposed = true;
  }

  void _validateRequestRoute(AutonomousIntelligenceRequest request) {
    if (request.routeIdentity != _routeIdentity ||
        request.device.routeIdentity != _routeIdentity) {
      throw ArgumentError('Request and device profile must match the current route identity');
    }
  }

  _AutonomousIntelligenceDeckWork _workFor(String deckId) {
    _ensure();
    final work = _decks[deckId];
    if (work == null) throw StateError('No active scan for deck "$deckId"');
    if (work.routeIdentity != _routeIdentity) {
      throw StateError('Deck scan belongs to a stale output route');
    }
    return work;
  }

  void _invalidateDeck(String deckId) {
    final previous = _decks.remove(deckId);
    if (previous == null) return;
    if (!previous.completed) {
      try { previous.scan.cancel(); } catch (_) {}
    }
    previous.engine.resetAutonomousIntelligenceControls();
    previous.scan.dispose();
  }

  void _ensure() {
    if (_disposed) {
      throw StateError('DspAutonomousIntelligenceDeckCoordinator disposed');
    }
  }
}

class _AutonomousIntelligenceDeckWork {
  _AutonomousIntelligenceDeckWork({
    required this.engine,
    required this.scan,
    required this.generation,
    required this.routeIdentity,
    required this.request,
  });

  final DspEngine engine;
  final DspTrackScanSession scan;
  final int generation;
  final int routeIdentity;
  AutonomousIntelligenceRequest request;
  bool completed = false;
}

class _AdaptiveEqDeckWork {
  _AdaptiveEqDeckWork({
    required this.engine,
    required this.scan,
    required this.generation,
    required this.routeIdentity,
    required this.request,
  });

  final DspEngine engine;
  final DspTrackScanSession scan;
  final int generation;
  final int routeIdentity;
  AdaptiveEqPlanRequest request;
  bool completed = false;
}

enum DitherMode { none, tpdf, shaped }

enum SrcQuality { none, linear, cubic, hq }

enum EqType { peak, lowShelf, highShelf, lowPass, highPass }

class EqBand {
  final double freqHz;
  final double gainDb;
  final double q;
  final EqType type;
  const EqBand({
    required this.freqHz,
    required this.gainDb,
    this.q = 1.0,
    this.type = EqType.peak,
  });
}
