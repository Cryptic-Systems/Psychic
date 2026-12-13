import 'package:flutter_test/flutter_test.dart';
import 'package:dsp_engine/dsp_engine.dart';

void main() {
  const assessment = BassCharacterScanAssessment(
    model: BassCharacterModelPrediction(
      valid: false,
      accepted: false,
      character: BassCharacterModelClass.indeterminate,
      confidence: 0,
    ),
    heuristicCharacter: BassCharacterModelClass.deepSubDominant,
    heuristicConfidence: 0.82,
    effectiveCharacter: BassCharacterModelClass.deepSubDominant,
    effectiveConfidence: 0.82,
    features: <double>[],
    trackGeneration: 7,
  );

  test('serializes autonomous DSP predictions as silver JSONL observations', () {
    final observedAt = DateTime.utc(2026, 12, 13, 10);
    final observation = LearningProgressObservation.fromBassAssessment(
      assessment: assessment,
      recordId: 'obs-0001',
      opaqueTrackId: 'track-opaque-01',
      observedAt: observedAt,
      modelVersion: 'heuristic-bass-v1',
      datasetVersion: 'psychic-dataset-v1',
    );
    final json = observation.toJson();
    expect(json['record_id'], 'obs-0001');
    expect(json['track_id'], 'track-opaque-01');
    expect(json['observed_at'], '2026-12-13T10:00:00.000Z');
    final prediction =
        (json['predictions'] as Map<String, dynamic>)['bass_character']
            as Map<String, dynamic>;
    expect(prediction['label'], 'deep_sub_dominant');
    expect(prediction['confidence'], 0.82);
    expect(prediction['source'], 'autonomous_dsp');
    expect(prediction['tier'], 'silver');
    expect(observation.toJsonLine(), contains('"tier":"silver"'));
  });

  test('does not invent a label when autonomous analysis abstains', () {
    const abstained = BassCharacterScanAssessment(
      model: BassCharacterModelPrediction(
        valid: false,
        accepted: false,
        character: BassCharacterModelClass.indeterminate,
        confidence: 0,
      ),
      heuristicCharacter: BassCharacterModelClass.indeterminate,
      heuristicConfidence: 0,
      effectiveCharacter: BassCharacterModelClass.indeterminate,
      effectiveConfidence: 0,
      features: <double>[],
      trackGeneration: 8,
    );
    final observation = LearningProgressObservation.fromBassAssessment(
      assessment: abstained,
      recordId: 'obs-0002',
      opaqueTrackId: 'track-opaque-02',
      observedAt: DateTime.utc(2026, 12, 13),
      modelVersion: 'heuristic-bass-v1',
      datasetVersion: 'psychic-dataset-v1',
    );
    expect(observation.predictions, isEmpty);
  });

  test('requires opaque identifiers and version provenance', () {
    expect(
      () => LearningProgressObservation.fromBassAssessment(
        assessment: assessment,
        recordId: 'obs-0003',
        opaqueTrackId: ' ',
        observedAt: DateTime.utc(2026, 12, 13),
        modelVersion: 'heuristic-bass-v1',
        datasetVersion: 'psychic-dataset-v1',
      ),
      throwsArgumentError,
    );
  });
}
