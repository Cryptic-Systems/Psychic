import 'dart:ffi';
import 'dart:io';
import 'package:ffi/ffi.dart';

final class DspConfigNative extends Struct {
  @Float() external double sample_rate;
  @Int32() external int channels;
  @Int32() external int max_block;
  @Int32() external int enable_eq;
  @Int32() external int enable_dvc;
  @Int32() external int enable_limiter;
  @Int32() external int enable_dither;
  @Int32() external int dither_mode;
  @Float() external double limiter_threshold_db;
  @Float() external double limiter_release_ms;
}

final class DspOutputRouteEvidenceNative extends Struct {
  @Uint32() external int host_form_factor;
  @Uint32() external int transport;
  @Uint32() external int usage;
  @Int32() external int output_is_sink;
  @Int32() external int has_media_capability;
  @Uint64() external int route_identity;
}

final class DspOutputRouteProfileNative extends Struct {
  @Uint32() external int kind;
  @Float() external double classification_confidence;
  @Float() external double max_bass_enhancement_db;
  @Float() external double max_total_adaptive_boost_db;
  @Float() external double bass_protection_start_hz;
  @Uint64() external int route_identity;
}


final class DspBassCharacterModelNative extends Struct {
  @Uint32() external int model_schema_version;
  @Uint32() external int feature_schema_version;
  @Uint32() external int feature_count;
  @Uint32() external int class_count;
  @Array(5) external Array<Uint32> class_ids;
  @Array(95) external Array<Float> weights;
  @Array(5) external Array<Float> biases;
  @Float() external double temperature;
  @Float() external double global_minimum_probability;
  @Array(5) external Array<Float> class_minimum_probability;
}

final class DspBassCharacterModelV2Native extends Struct {
  @Uint32() external int model_schema_version;
  @Uint32() external int feature_schema_version;
  @Uint32() external int feature_count;
  @Uint32() external int class_count;
  @Array(5) external Array<Uint32> class_ids;
  @Array(115) external Array<Float> weights;
  @Array(5) external Array<Float> biases;
  @Float() external double temperature;
  @Float() external double global_minimum_probability;
  @Array(5) external Array<Float> class_minimum_probability;
}

final class DspBassCharacterModelDecisionNative extends Struct {
  @Int32() external int valid;
  @Int32() external int accepted;
  @Uint32() external int character;
  @Float() external double confidence;
}

final class DspEqBandNative extends Struct {
  @Float() external double freq_hz;
  @Float() external double gain_db;
  @Float() external double q;
  @Int32() external int type;
}

final class DspBackendConfigNative extends Struct {
  @Int32() external int sample_rate;
  @Int32() external int channels;
  @Int32() external int buffer_frames;
  @Int32() external int exclusive;
  @Int32() external int device_id;
}

final class DspAcousticCalibrationSessionNative extends Opaque {}

final class DspAcousticCalibrationMeasurementNative extends Struct {
  @Array(8)
  external Array<Float> measured_band_db;
  @Float() external double confidence;
  @Uint64() external int route_identity;
}

final class DspDeviceAcousticCalibrationNative extends Struct {
  @Array(8)
  external Array<Float> correction_db;
  @Float() external double confidence;
  @Uint32() external int measurement_count;
  @Uint64() external int route_identity;
  @Int32() external int valid;
}

final class DspTrackScanSessionNative extends Opaque {}

final class DspTrackAnalysisSummaryNative extends Struct {
  @Double() external double duration_seconds;
  @Double() external double active_seconds;
  @Double() external double silence_seconds;
  @Float() external double integrated_rms_db;
  @Float() external double bass_rms_db;
  @Float() external double bass_prominence_db;
  @Array(8) external Array<Float> band_rms_db;
  @Array(8) external Array<Float> band_prominence_db;
  @Float() external double spectral_confidence;
  @Float() external double sample_peak_db;
  @Float() external double sample_peak_safety_ceiling_db;
  @Float() external double required_sample_peak_reduction_db;
  @Float() external double true_peak_db;
  @Float() external double true_peak_safety_ceiling_db;
  @Float() external double required_true_peak_reduction_db;
  @Float() external double true_peak_confidence;
  @Float() external double required_output_reduction_db;
  @Float() external double mean_crest_db;
  @Float() external double max_crest_db;
  @Float() external double crest_p90_db;
  @Float() external double high_crest_seconds_ratio;
  @Float() external double loudness_p10_db;
  @Float() external double loudness_p50_db;
  @Float() external double loudness_p95_db;
  @Float() external double loudness_range_db;
  @Double() external double rising_seconds;
  @Double() external double falling_seconds;
  @Double() external double transition_seconds;
}

final class DspTrackIntelligenceFindingNative extends Struct {
  @Uint32() external int trait;
  @Float() external double confidence;
  @Float() external double primary_evidence;
  @Float() external double secondary_evidence;
}

final class DspTrackIntelligenceAdviceNative extends Struct {
  @Uint32() external int recommendation;
  @Float() external double confidence;
  @Uint32() external int supporting_trait;
}

final class DspTrackIntelligenceReportNative extends Struct {
  @Int32() external int sufficient_data;
  @Uint32() external int finding_count;
  @Uint32() external int recommendation_count;
  @Array(6) external Array<DspTrackIntelligenceFindingNative> findings;
  @Array(6) external Array<DspTrackIntelligenceAdviceNative> recommendations;
}

final class DspTrackScanSnapshotNative extends Struct {
  @Uint32() external int state;
  @Double() external double expected_duration_seconds;
  @Double() external double processed_duration_seconds;
  @Float() external double progress;
  @Int32() external int report_ready;
  external DspTrackAnalysisSummaryNative analysis;
  external DspTrackIntelligenceReportNative intelligence;
}


final class DspTrackScanSnapshotV2Native extends Struct {
  external DspTrackScanSnapshotNative base;
  @Array(4) external Array<Float> bounded_bass_band_rms_db;
  @Array(4) external Array<Float> bounded_bass_band_prominence_db;
}

final class DspListenerPreferenceProfileNative extends Struct {
  @Float() external double bass_db;
  @Float() external double mids_db;
  @Float() external double treble_db;
  @Float() external double loudness_db;
  @Float() external double confidence;
  @Uint32() external int observations;
}

final class DspAdaptiveEqRequestNative extends Struct {
  @Uint32() external int detected_device_kind;
  @Float() external double detection_confidence;
  @Int32() external int has_manual_override;
  @Uint32() external int manual_device_kind;
  @Uint64() external int route_identity;
  external DspDeviceAcousticCalibrationNative calibration;
  @Int32() external int mode;
  @Float() external double available_headroom_db;
  @Float() external double safety_margin_db;
  @Array(3) external Array<Float> custom_priority;
  external DspListenerPreferenceProfileNative listener_preferences;
  @Int32() external int enabled;
}

final class DspAdaptiveEqPlanNative extends Struct {
  @Array(31) external Array<Float> center_hz;
  @Array(31) external Array<Float> gain_db;
  @Uint32() external int band_count;
  @Float() external double confidence;
  @Float() external double positive_gain_sum_db;
  @Float() external double available_boost_budget_db;
  @Uint32() external int status;
  @Int32() external int valid;
}

final class DspAutonomousIntelligenceRequestNative extends Struct {
  external DspOutputRouteProfileNative device;
  external DspDeviceAcousticCalibrationNative calibration;
  external DspListenerPreferenceProfileNative listener_preferences;
  @Uint64() external int route_identity;
  @Uint32() external int eq_mode;
  @Array(3) external Array<Float> custom_priority;
  @Array(4) external Array<Float> requested_headroom_db;
  @Array(4) external Array<Float> headroom_weight;
  @Float() external double available_headroom_db;
  @Float() external double required_peak_reduction_db;
  @Float() external double safety_margin_db;
  @Float() external double virtual_bass_requested_amount;
  @Float() external double output_low_frequency_capability;
  @Int32() external int adaptive_eq_enabled;
  @Int32() external int virtual_bass_enabled;
  @Int32() external int enable_auto_bass;
  @Int32() external int enable_auto_preamp;
  @Int32() external int enable_auto_gain;
  @Int32() external int model_bass_character_valid;
  @Int32() external int model_bass_character_accepted;
  @Uint32() external int model_bass_character;
  @Float() external double model_bass_character_confidence;
  @Uint64() external int track_generation;
  @Uint64() external int model_assessment_generation;
}

final class DspAutonomousIntelligenceDecisionNative extends Struct {
  @Int32() external int valid;
  @Uint32() external int status;
  @Uint64() external int route_identity;
  @Uint64() external int track_generation;
  external DspAdaptiveEqPlanNative adaptive_eq;
  @Int32() external int bass_valid;
  @Float() external double bass_target_boost_db;
  @Float() external double bass_confidence;
  @Uint32() external int bass_reasons;
  @Uint32() external int bass_strategy;
  @Array(4) external Array<Float> granted_headroom_db;
  @Float() external double total_available_headroom_db;
  @Float() external double reserved_peak_reduction_db;
  @Float() external double reserved_safety_margin_db;
  @Float() external double remaining_headroom_db;
  @Int32() external int virtual_bass_enabled;
  @Float() external double virtual_bass_amount;
  @Float() external double virtual_bass_confidence;
  @Uint32() external int virtual_bass_reason;
  @Float() external double virtual_bass_reserved_headroom_db;
  @Int32() external int adaptive_eq_enabled;
  @Int32() external int enable_auto_bass;
  @Int32() external int enable_auto_preamp;
  @Int32() external int enable_auto_gain;
}

class DspEngineBindings {
  DspEngineBindings(DynamicLibrary lib) : _lib = lib;
  final DynamicLibrary _lib;

  static DynamicLibrary openLib() {
    if (Platform.isAndroid) return DynamicLibrary.open('libdsp_engine.so');
    if (Platform.isIOS || Platform.isMacOS) {
      return DynamicLibrary.open('dsp_engine.framework/dsp_engine');
    }
    if (Platform.isWindows) return DynamicLibrary.open('dsp_engine.dll');
    if (Platform.isLinux) return DynamicLibrary.open('libdsp_engine.so');
    throw UnsupportedError('Unsupported platform');
  }

  late final Pointer<Utf8> Function() dsp_version =
      _lib.lookupFunction<Pointer<Utf8> Function(), Pointer<Utf8> Function()>('dsp_version');
  late final int Function(Pointer<DspOutputRouteEvidenceNative>,
      Pointer<DspOutputRouteProfileNative>) dsp_classify_output_route =
      _lib.lookupFunction<
          Int32 Function(Pointer<DspOutputRouteEvidenceNative>,
              Pointer<DspOutputRouteProfileNative>),
          int Function(Pointer<DspOutputRouteEvidenceNative>,
              Pointer<DspOutputRouteProfileNative>)>('dsp_classify_output_route');

  late final int Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>,
      Pointer<Uint32>, Pointer<Float>) dsp_track_scan_extract_content_features =
      _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>,
              Pointer<Uint32>, Pointer<Float>),
          int Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>,
              Pointer<Uint32>, Pointer<Float>)>(
          'dsp_track_scan_extract_content_features');
  late final int Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>,
      Pointer<Uint32>, Pointer<Float>) dsp_track_scan_extract_content_features_v2 =
      _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>,
              Pointer<Uint32>, Pointer<Float>),
          int Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>,
              Pointer<Uint32>, Pointer<Float>)>(
          'dsp_track_scan_extract_content_features_v2');
  late final int Function(Pointer<DspBassCharacterModelV2Native>, Pointer<Float>,
      Pointer<DspBassCharacterModelDecisionNative>) dsp_bass_character_model_predict_v2 =
      _lib.lookupFunction<
          Int32 Function(Pointer<DspBassCharacterModelV2Native>, Pointer<Float>,
              Pointer<DspBassCharacterModelDecisionNative>),
          int Function(Pointer<DspBassCharacterModelV2Native>, Pointer<Float>,
              Pointer<DspBassCharacterModelDecisionNative>)>(
          'dsp_bass_character_model_predict_v2');

  late final int Function(Pointer<DspBassCharacterModelNative>, Pointer<Float>,
      Pointer<DspBassCharacterModelDecisionNative>) dsp_bass_character_model_predict =
      _lib.lookupFunction<
          Int32 Function(Pointer<DspBassCharacterModelNative>, Pointer<Float>,
              Pointer<DspBassCharacterModelDecisionNative>),
          int Function(Pointer<DspBassCharacterModelNative>, Pointer<Float>,
              Pointer<DspBassCharacterModelDecisionNative>)>(
          'dsp_bass_character_model_predict');
  late final int Function(Pointer<DspTrackScanSessionNative>,
      Pointer<DspAutonomousIntelligenceRequestNative>,
      Pointer<DspAutonomousIntelligenceDecisionNative>) dsp_autonomous_intelligence_decide =
      _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>,
              Pointer<DspAutonomousIntelligenceRequestNative>,
              Pointer<DspAutonomousIntelligenceDecisionNative>),
          int Function(Pointer<DspTrackScanSessionNative>,
              Pointer<DspAutonomousIntelligenceRequestNative>,
              Pointer<DspAutonomousIntelligenceDecisionNative>)>(
          'dsp_autonomous_intelligence_decide');
  late final int Function(Pointer<Void>,
      Pointer<DspAutonomousIntelligenceDecisionNative>, int)
      dsp_apply_autonomous_intelligence_decision_for_generation =
      _lib.lookupFunction<
          Int32 Function(Pointer<Void>,
              Pointer<DspAutonomousIntelligenceDecisionNative>, Uint64),
          int Function(Pointer<Void>,
              Pointer<DspAutonomousIntelligenceDecisionNative>, int)>(
          'dsp_apply_autonomous_intelligence_decision_for_generation');
  late final int Function(Pointer<Void>,
      Pointer<DspAutonomousIntelligenceDecisionNative>)
      dsp_apply_autonomous_intelligence_decision = _lib.lookupFunction<
          Int32 Function(Pointer<Void>,
              Pointer<DspAutonomousIntelligenceDecisionNative>),
          int Function(Pointer<Void>,
              Pointer<DspAutonomousIntelligenceDecisionNative>)>(
          'dsp_apply_autonomous_intelligence_decision');
  late final int Function(Pointer<Void>) dsp_reset_autonomous_intelligence_controls =
      _lib.lookupFunction<Int32 Function(Pointer<Void>),
          int Function(Pointer<Void>)>(
          'dsp_reset_autonomous_intelligence_controls');
  late final Pointer<Void> Function(Pointer<DspConfigNative>) dsp_create =
      _lib.lookupFunction<Pointer<Void> Function(Pointer<DspConfigNative>),
          Pointer<Void> Function(Pointer<DspConfigNative>)>('dsp_create');
  late final void Function(Pointer<Void>) dsp_destroy =
      _lib.lookupFunction<Void Function(Pointer<Void>), void Function(Pointer<Void>)>('dsp_destroy');
  late final int Function(Pointer<Void>) dsp_reset =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_reset');
  late final int Function(Pointer<Void>, double) dsp_set_sample_rate =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Float), int Function(Pointer<Void>, double)>('dsp_set_sample_rate');
  late final int Function(Pointer<Void>, int) dsp_set_channels =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32), int Function(Pointer<Void>, int)>('dsp_set_channels');
  late final int Function(Pointer<Void>, Pointer<Float>, Pointer<Float>, int) dsp_process =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Pointer<Float>, Pointer<Float>, Int32),
          int Function(Pointer<Void>, Pointer<Float>, Pointer<Float>, int)>('dsp_process');
  late final int Function(Pointer<Void>, Pointer<Float>, int, Pointer<Float>, Pointer<Int32>, double, int)
      dsp_process_src = _lib.lookupFunction<
          Int32 Function(Pointer<Void>, Pointer<Float>, Int32, Pointer<Float>, Pointer<Int32>, Float, Int32),
          int Function(Pointer<Void>, Pointer<Float>, int, Pointer<Float>, Pointer<Int32>, double, int)>('dsp_process_src');
  late final int Function(Pointer<Void>, int) dsp_eq_enable =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32), int Function(Pointer<Void>, int)>('dsp_eq_enable');
  late final int Function(Pointer<Void>, Pointer<Float>, int) dsp_adaptive_eq_set_gains =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Pointer<Float>, Int32),
          int Function(Pointer<Void>, Pointer<Float>, int)>('dsp_adaptive_eq_set_gains');
  late final int Function(Pointer<Void>, Pointer<DspAdaptiveEqPlanNative>)
      dsp_adaptive_eq_apply_plan = _lib.lookupFunction<
          Int32 Function(Pointer<Void>, Pointer<DspAdaptiveEqPlanNative>),
          int Function(Pointer<Void>, Pointer<DspAdaptiveEqPlanNative>)>(
          'dsp_adaptive_eq_apply_plan');
  late final int Function(Pointer<Void>, int) dsp_adaptive_eq_enable =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32),
          int Function(Pointer<Void>, int)>('dsp_adaptive_eq_enable');
  late final int Function(Pointer<Void>) dsp_adaptive_eq_is_enabled =
      _lib.lookupFunction<Int32 Function(Pointer<Void>),
          int Function(Pointer<Void>)>('dsp_adaptive_eq_is_enabled');
  late final int Function(Pointer<Void>, double) dsp_adaptive_eq_set_transition_ms =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Float),
          int Function(Pointer<Void>, double)>('dsp_adaptive_eq_set_transition_ms');
  late final double Function(Pointer<Void>) dsp_adaptive_eq_get_transition_ms =
      _lib.lookupFunction<Float Function(Pointer<Void>),
          double Function(Pointer<Void>)>('dsp_adaptive_eq_get_transition_ms');
  late final int Function(Pointer<Void>, Pointer<DspEqBandNative>, int) dsp_eq_set_bands =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Pointer<DspEqBandNative>, Int32),
          int Function(Pointer<Void>, Pointer<DspEqBandNative>, int)>('dsp_eq_set_bands');
  late final int Function(Pointer<Void>, int, Pointer<DspEqBandNative>) dsp_eq_set_band =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32, Pointer<DspEqBandNative>),
          int Function(Pointer<Void>, int, Pointer<DspEqBandNative>)>('dsp_eq_set_band');
  late final int Function(Pointer<Void>) dsp_eq_band_count =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_eq_band_count');
  late final int Function(Pointer<Void>, double) dsp_dvc_set_gain_db =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Float), int Function(Pointer<Void>, double)>('dsp_dvc_set_gain_db');
  late final double Function(Pointer<Void>) dsp_dvc_get_gain_db =
      _lib.lookupFunction<Float Function(Pointer<Void>), double Function(Pointer<Void>)>('dsp_dvc_get_gain_db');
  late final int Function(Pointer<Void>, int) dsp_dvc_enable =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32), int Function(Pointer<Void>, int)>('dsp_dvc_enable');
  late final int Function(Pointer<Void>, int) dsp_limiter_enable =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32), int Function(Pointer<Void>, int)>('dsp_limiter_enable');
  late final int Function(Pointer<Void>, double) dsp_limiter_set_threshold =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Float), int Function(Pointer<Void>, double)>('dsp_limiter_set_threshold');
  late final int Function(Pointer<Void>, double) dsp_limiter_set_release =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Float), int Function(Pointer<Void>, double)>('dsp_limiter_set_release');
  late final double Function(Pointer<Void>) dsp_limiter_get_threshold =
      _lib.lookupFunction<Float Function(Pointer<Void>), double Function(Pointer<Void>)>('dsp_limiter_get_threshold');
  late final double Function(Pointer<Void>) dsp_limiter_get_release =
      _lib.lookupFunction<Float Function(Pointer<Void>), double Function(Pointer<Void>)>('dsp_limiter_get_release');
  late final int Function(Pointer<Void>) dsp_limiter_is_enabled =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_limiter_is_enabled');
  late final int Function(Pointer<Void>, int) dsp_dither_enable =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32), int Function(Pointer<Void>, int)>('dsp_dither_enable');
  late final int Function(Pointer<Void>, int) dsp_dither_set_mode =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32), int Function(Pointer<Void>, int)>('dsp_dither_set_mode');
  late final int Function(Pointer<Void>) dsp_dither_get_mode =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_dither_get_mode');
  late final int Function(Pointer<Void>) dsp_dither_is_enabled =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_dither_is_enabled');
  late final int Function(Pointer<Void>, int) dsp_set_realtime_priority =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Int32), int Function(Pointer<Void>, int)>('dsp_set_realtime_priority');
  late final Pointer<Void> Function() dsp_backend_create =
      _lib.lookupFunction<Pointer<Void> Function(), Pointer<Void> Function()>('dsp_backend_create');
  late final void Function(Pointer<Void>) dsp_backend_destroy =
      _lib.lookupFunction<Void Function(Pointer<Void>), void Function(Pointer<Void>)>('dsp_backend_destroy');
  late final int Function(Pointer<Void>, Pointer<DspBackendConfigNative>) dsp_backend_open =
      _lib.lookupFunction<Int32 Function(Pointer<Void>, Pointer<DspBackendConfigNative>),
          int Function(Pointer<Void>, Pointer<DspBackendConfigNative>)>('dsp_backend_open');
  late final void Function(Pointer<Void>) dsp_backend_close =
      _lib.lookupFunction<Void Function(Pointer<Void>), void Function(Pointer<Void>)>('dsp_backend_close');
  late final int Function(Pointer<Void>,
          Pointer<NativeFunction<Void Function(Pointer<Void>, Pointer<Float>, Int32)>>, Pointer<Void>)
      dsp_backend_start = _lib.lookupFunction<
          Int32 Function(Pointer<Void>,
              Pointer<NativeFunction<Void Function(Pointer<Void>, Pointer<Float>, Int32)>>, Pointer<Void>),
          int Function(Pointer<Void>,
              Pointer<NativeFunction<Void Function(Pointer<Void>, Pointer<Float>, Int32)>>,
              Pointer<Void>)>('dsp_backend_start');
  late final int Function(Pointer<Void>) dsp_backend_stop =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_backend_stop');
  late final int Function(Pointer<Void>) dsp_backend_is_running =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_backend_is_running');
  late final int Function(Pointer<Void>) dsp_backend_xrun_count =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_backend_xrun_count');
  late final int Function(Pointer<Void>) dsp_backend_actual_rate =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_backend_actual_rate');
  late final int Function(Pointer<Void>) dsp_backend_actual_channels =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_backend_actual_channels');
  late final int Function(Pointer<Void>) dsp_backend_actual_buffer_frames =
      _lib.lookupFunction<Int32 Function(Pointer<Void>), int Function(Pointer<Void>)>('dsp_backend_actual_buffer_frames');

  late final Pointer<DspAcousticCalibrationSessionNative> Function() dsp_acoustic_calibration_create =
      _lib.lookupFunction<Pointer<DspAcousticCalibrationSessionNative> Function(),
          Pointer<DspAcousticCalibrationSessionNative> Function()>('dsp_acoustic_calibration_create');
  late final void Function(Pointer<DspAcousticCalibrationSessionNative>) dsp_acoustic_calibration_destroy =
      _lib.lookupFunction<Void Function(Pointer<DspAcousticCalibrationSessionNative>),
          void Function(Pointer<DspAcousticCalibrationSessionNative>)>('dsp_acoustic_calibration_destroy');
  late final int Function(Pointer<DspAcousticCalibrationSessionNative>) dsp_acoustic_calibration_reset =
      _lib.lookupFunction<Int32 Function(Pointer<DspAcousticCalibrationSessionNative>),
          int Function(Pointer<DspAcousticCalibrationSessionNative>)>('dsp_acoustic_calibration_reset');
  late final int Function(Pointer<DspAcousticCalibrationSessionNative>,
      Pointer<DspAcousticCalibrationMeasurementNative>) dsp_acoustic_calibration_add_measurement =
      _lib.lookupFunction<Int32 Function(Pointer<DspAcousticCalibrationSessionNative>,
          Pointer<DspAcousticCalibrationMeasurementNative>),
          int Function(Pointer<DspAcousticCalibrationSessionNative>,
              Pointer<DspAcousticCalibrationMeasurementNative>)>('dsp_acoustic_calibration_add_measurement');
  late final int Function(Pointer<DspAcousticCalibrationSessionNative>, Pointer<Float>, int,
      Pointer<DspDeviceAcousticCalibrationNative>) dsp_acoustic_calibration_finalize =
      _lib.lookupFunction<Int32 Function(Pointer<DspAcousticCalibrationSessionNative>,
          Pointer<Float>, Uint64, Pointer<DspDeviceAcousticCalibrationNative>),
          int Function(Pointer<DspAcousticCalibrationSessionNative>, Pointer<Float>, int,
              Pointer<DspDeviceAcousticCalibrationNative>)>('dsp_acoustic_calibration_finalize');
  late final int Function(Pointer<DspDeviceAcousticCalibrationNative>, int)
      dsp_device_acoustic_calibration_validate =
      _lib.lookupFunction<Int32 Function(Pointer<DspDeviceAcousticCalibrationNative>, Uint64),
          int Function(Pointer<DspDeviceAcousticCalibrationNative>, int)>(
              'dsp_device_acoustic_calibration_validate');
  late final Pointer<DspTrackScanSessionNative> Function() dsp_track_scan_create =
      _lib.lookupFunction<Pointer<DspTrackScanSessionNative> Function(),
          Pointer<DspTrackScanSessionNative> Function()>('dsp_track_scan_create');
  late final void Function(Pointer<DspTrackScanSessionNative>) dsp_track_scan_destroy =
      _lib.lookupFunction<Void Function(Pointer<DspTrackScanSessionNative>),
          void Function(Pointer<DspTrackScanSessionNative>)>('dsp_track_scan_destroy');
  late final int Function(Pointer<DspTrackScanSessionNative>, double) dsp_track_scan_begin =
      _lib.lookupFunction<Int32 Function(Pointer<DspTrackScanSessionNative>, Double),
          int Function(Pointer<DspTrackScanSessionNative>, double)>('dsp_track_scan_begin');
  late final int Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>, int, int, double)
      dsp_track_scan_add_audio_block = _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>, UintPtr, Uint32, Double),
          int Function(Pointer<DspTrackScanSessionNative>, Pointer<Float>, int, int, double)>(
              'dsp_track_scan_add_audio_block');
  late final int Function(Pointer<DspTrackScanSessionNative>, double, double, double, double, int, double)
      dsp_track_scan_add_block = _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>, Float, Float, Float, Double, Uint32, Float),
          int Function(Pointer<DspTrackScanSessionNative>, double, double, double, double, int, double)>(
              'dsp_track_scan_add_block');
  late final int Function(Pointer<DspTrackScanSessionNative>) dsp_track_scan_finalize =
      _lib.lookupFunction<Int32 Function(Pointer<DspTrackScanSessionNative>),
          int Function(Pointer<DspTrackScanSessionNative>)>('dsp_track_scan_finalize');
  late final int Function(Pointer<DspTrackScanSessionNative>) dsp_track_scan_cancel =
      _lib.lookupFunction<Int32 Function(Pointer<DspTrackScanSessionNative>),
          int Function(Pointer<DspTrackScanSessionNative>)>('dsp_track_scan_cancel');
  late final int Function(Pointer<DspTrackScanSessionNative>,
      Pointer<DspAdaptiveEqRequestNative>, Pointer<DspAdaptiveEqPlanNative>)
      dsp_track_scan_build_adaptive_eq_plan = _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>,
              Pointer<DspAdaptiveEqRequestNative>, Pointer<DspAdaptiveEqPlanNative>),
          int Function(Pointer<DspTrackScanSessionNative>,
              Pointer<DspAdaptiveEqRequestNative>, Pointer<DspAdaptiveEqPlanNative>)>(
          'dsp_track_scan_build_adaptive_eq_plan');
  late final int Function(Pointer<Void>, Pointer<DspTrackScanSessionNative>,
      Pointer<DspAdaptiveEqRequestNative>, Pointer<DspAdaptiveEqPlanNative>)
      dsp_track_scan_build_and_apply_adaptive_eq_plan = _lib.lookupFunction<
          Int32 Function(Pointer<Void>, Pointer<DspTrackScanSessionNative>,
              Pointer<DspAdaptiveEqRequestNative>, Pointer<DspAdaptiveEqPlanNative>),
          int Function(Pointer<Void>, Pointer<DspTrackScanSessionNative>,
              Pointer<DspAdaptiveEqRequestNative>, Pointer<DspAdaptiveEqPlanNative>)>(
          'dsp_track_scan_build_and_apply_adaptive_eq_plan');
  late final int Function(Pointer<DspTrackScanSessionNative>, Pointer<DspTrackScanSnapshotV2Native>)
      dsp_track_scan_get_snapshot_v2 = _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>, Pointer<DspTrackScanSnapshotV2Native>),
          int Function(Pointer<DspTrackScanSessionNative>, Pointer<DspTrackScanSnapshotV2Native>)>(
          'dsp_track_scan_get_snapshot_v2');
  late final int Function(Pointer<DspTrackScanSessionNative>, Pointer<DspTrackScanSnapshotNative>)
      dsp_track_scan_get_snapshot = _lib.lookupFunction<
          Int32 Function(Pointer<DspTrackScanSessionNative>, Pointer<DspTrackScanSnapshotNative>),
          int Function(Pointer<DspTrackScanSessionNative>, Pointer<DspTrackScanSnapshotNative>)>(
              'dsp_track_scan_get_snapshot');

}
