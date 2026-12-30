import 'package:flutter_test/flutter_test.dart';
import 'package:dsp_engine/dsp_engine.dart';

void main() {
  Map<String, dynamic> artifact() => {
        'model_schema_version': 2,
        'feature_schema_version': 1,
        'feature_count': 19,
        'task': 'bass_character',
        'model_type': 'multinomial_logistic_regression',
        'labels': ['deep_sub_dominant', 'transient_weighted'],
        'weights': [List<double>.filled(19, 0.1), List<double>.filled(19, -0.1)],
        'biases': [0.2, -0.2],
        'calibration': {'temperature': 1.25},
        'confidence_policy': {
          'global_minimum_probability': 0.65,
          'per_class_minimum_probability': {
            'deep_sub_dominant': 0.7,
            'transient_weighted': 0.8,
          },
        },
      };

  test('loads schema-v2 model and preserves artifact class ordering', () {
    final model = BassCharacterModelPayload.fromArtifactJson(artifact());
    expect(model.classIds, [
      BassCharacterModelClass.deepSubDominant,
      BassCharacterModelClass.transientWeighted,
    ]);
    expect(model.weights, hasLength(2));
    expect(model.weights.first, hasLength(19));
    expect(model.temperature, 1.25);
    expect(model.globalMinimumProbability, 0.65);
    expect(model.classMinimumProbabilities, [0.7, 0.8]);
  });

  test('loads 23-feature schema-v2 artifact with exact dimensions', () {
    final value = artifact()
      ..['feature_schema_version'] = 2
      ..['feature_count'] = 23
      ..['weights'] = [
        List<double>.filled(23, 0.1),
        List<double>.filled(23, -0.1),
      ];
    final model = BassCharacterModelPayload.fromArtifactJson(value);
    expect(model.featureSchemaVersion, 2);
    expect(model.featureCount, 23);
    expect(model.weights, everyElement(hasLength(23)));
  });

  test('rejects schema-v2 artifact with mismatched dimensions', () {
    final badCount = artifact()
      ..['feature_schema_version'] = 2
      ..['feature_count'] = 19
      ..['weights'] = [
        List<double>.filled(23, 0.1),
        List<double>.filled(23, -0.1),
      ];
    expect(() => BassCharacterModelPayload.fromArtifactJson(badCount),
        throwsFormatException);

    final badRow = artifact()
      ..['feature_schema_version'] = 2
      ..['feature_count'] = 23
      ..['weights'] = [
        List<double>.filled(22, 0.1),
        List<double>.filled(23, -0.1),
      ];
    expect(() => BassCharacterModelPayload.fromArtifactJson(badRow),
        throwsFormatException);
  });

  test('rejects unsupported schema and malformed thresholds', () {
    final wrongVersion = artifact()..['model_schema_version'] = 1;
    expect(() => BassCharacterModelPayload.fromArtifactJson(wrongVersion),
        throwsFormatException);

    final badThreshold = artifact();
    (badThreshold['confidence_policy'] as Map<String, dynamic>)
        ['per_class_minimum_probability'] = {
      'deep_sub_dominant': 1.4,
      'transient_weighted': 0.8,
    };
    expect(() => BassCharacterModelPayload.fromArtifactJson(badThreshold),
        throwsFormatException);
  });
  test('binds accepted model assessment to its originating track generation', () {
    const base = AutonomousIntelligenceRequest(
      device: OutputRouteProfile(
        kind: OutputDeviceKind.phoneSpeaker,
        classificationConfidence: 1,
        maxBassEnhancementDb: 3,
        maxTotalAdaptiveBoostDb: 4,
        bassProtectionStartHz: 120,
        routeIdentity: 42,
      ),
      routeIdentity: 42,
      trackGeneration: 42,
    );
    const accepted = BassCharacterScanAssessment(
      model: BassCharacterModelPrediction(
        valid: true,
        accepted: true,
        character: BassCharacterModelClass.transientWeighted,
        confidence: 0.91,
      ),
      heuristicCharacter: BassCharacterModelClass.broadOrBalanced,
      heuristicConfidence: 0.8,
      effectiveCharacter: BassCharacterModelClass.transientWeighted,
      effectiveConfidence: 0.91,
      features: [],
      trackGeneration: 42,
    );
    final forwarded = base.withBassCharacterAssessment(accepted);
    expect(forwarded.modelBassCharacter, BassCharacterModelClass.transientWeighted);
    expect(forwarded.modelBassCharacterAccepted, isTrue);
    expect(forwarded.trackGeneration, 42);
    expect(forwarded.modelAssessmentGeneration, 42);
    final staleBase = AutonomousIntelligenceRequest(
      device: base.device, routeIdentity: 42, trackGeneration: 43);
    final staleRequest = staleBase.withBassCharacterAssessment(accepted);
    expect(staleRequest.trackGeneration, 43);
    expect(staleRequest.modelAssessmentGeneration, 42);
  });

}
