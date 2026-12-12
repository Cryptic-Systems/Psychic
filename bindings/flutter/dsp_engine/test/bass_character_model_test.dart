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
}
