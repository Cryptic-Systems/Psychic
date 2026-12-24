# Unit tests and benchmarks for Psychic

add_executable(unit_tests
    unit_tests.cpp
)
target_include_directories(unit_tests PRIVATE
    ${CMAKE_SOURCE_DIR}/include
    ${CMAKE_SOURCE_DIR}/src
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_link_libraries(unit_tests PRIVATE dsp_engine)
if(NOT MSVC)
    target_compile_options(unit_tests PRIVATE -fexceptions -frtti)
endif()

if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET unit_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:unit_tests>
        COMMENT "Copy dsp_engine.dll next to unit_tests"
    )
endif()

add_test(NAME unit_tests COMMAND unit_tests)

add_executable(adaptive_controller_tests adaptive_controller_tests.cpp)
target_include_directories(adaptive_controller_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(NOT MSVC)
    target_compile_options(adaptive_controller_tests PRIVATE -fexceptions -frtti)
endif()
add_test(NAME adaptive_controller_tests COMMAND adaptive_controller_tests)

add_executable(adaptive_signal_scenarios adaptive_signal_scenarios.cpp)
target_include_directories(adaptive_signal_scenarios PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(NOT MSVC)
    target_compile_options(adaptive_signal_scenarios PRIVATE -fexceptions -frtti)
endif()
add_test(NAME adaptive_signal_scenarios COMMAND adaptive_signal_scenarios)

add_executable(track_analysis_tests track_analysis_tests.cpp)
target_include_directories(track_analysis_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(NOT MSVC)
    target_compile_options(track_analysis_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME track_analysis_tests COMMAND track_analysis_tests)
set_tests_properties(unit_tests PROPERTIES TIMEOUT 30)

add_executable(benchmarks benchmarks.cpp)
target_include_directories(benchmarks PRIVATE ${CMAKE_SOURCE_DIR}/include ${CMAKE_SOURCE_DIR}/src)
target_link_libraries(benchmarks PRIVATE dsp_engine)

if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET benchmarks POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:benchmarks>
        COMMENT "Copy dsp_engine.dll next to benchmarks"
    )
endif()

add_executable(adaptive_audio_evaluation adaptive_audio_evaluation.cpp)
target_include_directories(adaptive_audio_evaluation PRIVATE ${CMAKE_SOURCE_DIR}/include ${CMAKE_SOURCE_DIR}/src)
target_link_libraries(adaptive_audio_evaluation PRIVATE dsp_engine)

add_executable(track_intelligence_tests track_intelligence_tests.cpp)
target_include_directories(track_intelligence_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(NOT MSVC)
    target_compile_options(track_intelligence_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME track_intelligence_tests COMMAND track_intelligence_tests)

add_executable(track_intelligence_calibration_tests track_intelligence_calibration_tests.cpp)
target_include_directories(track_intelligence_calibration_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(NOT MSVC)
    target_compile_options(track_intelligence_calibration_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME track_intelligence_calibration_tests COMMAND track_intelligence_calibration_tests)

# Host-side incremental track scan lifecycle tests.
add_executable(track_scan_session_tests track_scan_session_tests.cpp)
target_include_directories(track_scan_session_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(track_scan_session_tests PRIVATE /fp:precise)
else()
    target_compile_options(track_scan_session_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME track_scan_session_tests COMMAND track_scan_session_tests)

# Host-side bounded analysis cache identity and eviction tests.
add_executable(track_analysis_cache_tests track_analysis_cache_tests.cpp)
target_include_directories(track_analysis_cache_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(track_analysis_cache_tests PRIVATE /fp:precise)
else()
    target_compile_options(track_analysis_cache_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME track_analysis_cache_tests COMMAND track_analysis_cache_tests)

# Completed whole-track report to existing playback-hint adapter.
add_executable(track_playback_hint_tests track_playback_hint_tests.cpp)
target_include_directories(track_playback_hint_tests PRIVATE ${CMAKE_SOURCE_DIR}/include ${CMAKE_SOURCE_DIR}/src)
target_link_libraries(track_playback_hint_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(track_playback_hint_tests PRIVATE /fp:precise)
else()
    target_compile_options(track_playback_hint_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET track_playback_hint_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:track_playback_hint_tests>
        COMMENT "Copy dsp_engine.dll next to track_playback_hint_tests"
    )
endif()
add_test(NAME track_playback_hint_tests COMMAND track_playback_hint_tests)

# Manual offline player: scans a WAV, applies selected hints, processes audio,
# and writes a float32 output WAV plus per-block CSV. Not an automated test.
add_executable(psychic_playback_simulator psychic_playback_simulator.cpp)
target_include_directories(psychic_playback_simulator PRIVATE
    ${CMAKE_SOURCE_DIR}/include ${CMAKE_SOURCE_DIR}/src)
target_link_libraries(psychic_playback_simulator PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(psychic_playback_simulator PRIVATE /fp:precise)
else()
    target_compile_options(psychic_playback_simulator PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET psychic_playback_simulator POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:psychic_playback_simulator>
        COMMENT "Copy dsp_engine.dll next to psychic_playback_simulator"
    )
endif()


# Lightweight Windows desktop front-end for the offline audio test simulator.
if(WIN32 AND TARGET dsp_engine)
    add_executable(psychic_test_player WIN32 psychic_test_player_win32.cpp)
    target_link_libraries(psychic_test_player PRIVATE comdlg32 shell32)
    add_dependencies(psychic_test_player psychic_playback_simulator)
    if(MSVC)
        target_compile_options(psychic_test_player PRIVATE /W4)
    endif()
    add_custom_command(TARGET psychic_test_player POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:psychic_playback_simulator>
            $<TARGET_FILE_DIR:psychic_test_player>
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:psychic_test_player>
        COMMENT "Package Psychic test player dependencies beside the GUI"
    )
endif()

# Host-side output-device policy and measured acoustic calibration validation.
add_executable(output_device_intelligence_tests output_device_intelligence_tests.cpp)
target_include_directories(output_device_intelligence_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(output_device_intelligence_tests PRIVATE /fp:precise)
else()
    target_compile_options(output_device_intelligence_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME output_device_intelligence_tests COMMAND output_device_intelligence_tests)

# Host-side adaptive 31-band EQ planning and mode/headroom regression tests.
add_executable(adaptive_eq_planner_tests adaptive_eq_planner_tests.cpp)
target_include_directories(adaptive_eq_planner_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(adaptive_eq_planner_tests PRIVATE /fp:precise)
else()
    target_compile_options(adaptive_eq_planner_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME adaptive_eq_planner_tests COMMAND adaptive_eq_planner_tests)

# Verify the independent adaptive EQ stage composes after user EQ without
# overwriting the user's settings or requiring changes to the legacy EQ API.
add_executable(adaptive_eq_processing_tests adaptive_eq_processing_tests.cpp)
target_include_directories(adaptive_eq_processing_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(adaptive_eq_processing_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(adaptive_eq_processing_tests PRIVATE /fp:precise)
else()
    target_compile_options(adaptive_eq_processing_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET adaptive_eq_processing_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:adaptive_eq_processing_tests>
        COMMENT "Copy dsp_engine.dll next to adaptive EQ processing tests"
    )
endif()
add_test(NAME adaptive_eq_processing_tests COMMAND adaptive_eq_processing_tests)

# Verify final true-peak protection is independent of the creative limiter.
add_executable(safety_guard_tests safety_guard_tests.cpp)
target_include_directories(safety_guard_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(safety_guard_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(safety_guard_tests PRIVATE /fp:precise)
else()
    target_compile_options(safety_guard_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET safety_guard_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:safety_guard_tests>
        COMMENT "Copy dsp_engine.dll next to safety guard tests"
    )
endif()
add_test(NAME safety_guard_tests COMMAND safety_guard_tests)


# Shared, safety-first headroom allocation across independent enhancement stages.
add_executable(adaptive_headroom_budget_tests adaptive_headroom_budget_tests.cpp)
target_include_directories(adaptive_headroom_budget_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(adaptive_headroom_budget_tests PRIVATE /fp:precise)
else()
    target_compile_options(adaptive_headroom_budget_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME adaptive_headroom_budget_tests COMMAND adaptive_headroom_budget_tests)


# Explicit listener-feedback learning and profile validation.
add_executable(listener_preference_tests listener_preference_tests.cpp)
target_include_directories(listener_preference_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(listener_preference_tests PRIVATE /fp:precise)
else()
    target_compile_options(listener_preference_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME listener_preference_tests COMMAND listener_preference_tests)

# Public C ABI for host-owned listener preference profile management.
add_executable(listener_preference_c_api_tests listener_preference_c_api_tests.cpp)
target_include_directories(listener_preference_c_api_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(listener_preference_c_api_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(listener_preference_c_api_tests PRIVATE /fp:precise)
else()
    target_compile_options(listener_preference_c_api_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET listener_preference_c_api_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:listener_preference_c_api_tests>)
endif()
add_test(NAME listener_preference_c_api_tests COMMAND listener_preference_c_api_tests)


# Host-side multi-sweep acoustic calibration aggregation and validation.
add_executable(acoustic_calibration_tests acoustic_calibration_tests.cpp)
target_include_directories(acoustic_calibration_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(acoustic_calibration_tests PRIVATE /fp:precise)
else()
    target_compile_options(acoustic_calibration_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME acoustic_calibration_tests COMMAND acoustic_calibration_tests)

# Public C ABI for host-side acoustic calibration sessions.
add_executable(acoustic_calibration_c_api_tests acoustic_calibration_c_api_tests.cpp)
target_include_directories(acoustic_calibration_c_api_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(acoustic_calibration_c_api_tests PRIVATE dsp_engine)
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET acoustic_calibration_c_api_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:acoustic_calibration_c_api_tests>)
endif()
add_test(NAME acoustic_calibration_c_api_tests COMMAND acoustic_calibration_c_api_tests)


# Public C ABI for host-owned whole-track scan sessions and completed reports.
add_executable(track_scan_c_api_tests track_scan_c_api_tests.cpp)
target_include_directories(track_scan_c_api_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(track_scan_c_api_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(track_scan_c_api_tests PRIVATE /fp:precise)
else()
    target_compile_options(track_scan_c_api_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET track_scan_c_api_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:track_scan_c_api_tests>)
endif()
add_test(NAME track_scan_c_api_tests COMMAND track_scan_c_api_tests)

# Advisory plan bridge from a completed whole-track scan to the existing
# device-aware adaptive EQ planner.
add_executable(track_scan_eq_plan_c_api_tests track_scan_eq_plan_c_api_tests.cpp)
target_include_directories(track_scan_eq_plan_c_api_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(track_scan_eq_plan_c_api_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(track_scan_eq_plan_c_api_tests PRIVATE /fp:precise)
else()
    target_compile_options(track_scan_eq_plan_c_api_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET track_scan_eq_plan_c_api_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:track_scan_eq_plan_c_api_tests>)
endif()
add_test(NAME track_scan_eq_plan_c_api_tests COMMAND track_scan_eq_plan_c_api_tests)

# Adaptive EQ control-thread publication and click-smoothed runtime transition tests.
add_executable(adaptive_eq_transition_tests adaptive_eq_transition_tests.cpp)
target_include_directories(adaptive_eq_transition_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(adaptive_eq_transition_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(adaptive_eq_transition_tests PRIVATE /fp:precise)
else()
    target_compile_options(adaptive_eq_transition_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET adaptive_eq_transition_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:adaptive_eq_transition_tests>)
endif()
add_test(NAME adaptive_eq_transition_tests COMMAND adaptive_eq_transition_tests)

# Deterministic host-side autonomous bass target selection.
add_executable(autonomous_bass_policy_tests autonomous_bass_policy_tests.cpp)
target_include_directories(autonomous_bass_policy_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(autonomous_bass_policy_tests PRIVATE /fp:precise)
else()
    target_compile_options(autonomous_bass_policy_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME autonomous_bass_policy_tests COMMAND autonomous_bass_policy_tests)

# Host-side fixed-memory section-like transition cue detector.
add_executable(track_section_transition_detector_tests track_section_transition_detector_tests.cpp)
target_include_directories(track_section_transition_detector_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(track_section_transition_detector_tests PRIVATE /fp:precise)
else()
    target_compile_options(track_section_transition_detector_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME track_section_transition_detector_tests COMMAND track_section_transition_detector_tests)

# Versioned offline content features for deterministic model training/inference.
add_executable(track_content_features_tests track_content_features_tests.cpp)
target_include_directories(track_content_features_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(track_content_features_tests PRIVATE /fp:precise)
else()
    target_compile_options(track_content_features_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME track_content_features_tests COMMAND track_content_features_tests)

# End-to-end host-side PCM scan into the existing Bass specialist classifier.
add_executable(bass_shared_pcm_integration_tests bass_shared_pcm_integration_tests.cpp)
target_include_directories(bass_shared_pcm_integration_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(bass_shared_pcm_integration_tests PRIVATE /fp:precise)
else()
    target_compile_options(bass_shared_pcm_integration_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME bass_shared_pcm_integration_tests COMMAND bass_shared_pcm_integration_tests)

# Host-only WAV bridge: feeds the exact shared-scene PCM16 artifact through the
# existing Bass analyzer/classifier. Python integration invokes this executable.
add_executable(bass_shared_wav_bridge bass_shared_wav_bridge.cpp)
target_include_directories(bass_shared_wav_bridge PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(bass_shared_wav_bridge PRIVATE /fp:precise)
else()
    target_compile_options(bass_shared_wav_bridge PRIVATE -fexceptions -frtti -fno-fast-math)
endif()

# Shared-scene Tonal diagnostic harness. WAV parsing and JSON serialization
# remain test-only; PSD and harmonicity measurements use the promoted module.
add_executable(tonal_shared_wav_diagnostic
    tonal_shared_wav_diagnostic.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/tonality_features.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/bark_bands.cpp)
target_include_directories(tonal_shared_wav_diagnostic PRIVATE
    ${CMAKE_SOURCE_DIR}/src
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(tonal_shared_wav_diagnostic PRIVATE /fp:precise)
else()
    target_compile_options(tonal_shared_wav_diagnostic PRIVATE -fexceptions -frtti -fno-fast-math)
endif()

find_package(Python3 COMPONENTS Interpreter QUIET)
if(Python3_Interpreter_FOUND)
    add_test(NAME shared_scene_bass_bridge_integration
        COMMAND ${CMAKE_COMMAND} -E env
            "PYTHONPATH=${CMAKE_SOURCE_DIR}"
            "PSYCHIC_BASS_WAV_BRIDGE=$<TARGET_FILE:bass_shared_wav_bridge>"
            ${Python3_EXECUTABLE} -m unittest discover
            -s ${CMAKE_SOURCE_DIR}/tests -p test_shared_scene_runner.py)
    set_tests_properties(shared_scene_bass_bridge_integration PROPERTIES
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        TIMEOUT 90)

    add_test(NAME shared_scene_four_specialist_integration
        COMMAND ${CMAKE_COMMAND} -E env
            "PYTHONPATH=${CMAKE_SOURCE_DIR}"
            "PSYCHIC_BASS_WAV_BRIDGE=$<TARGET_FILE:bass_shared_wav_bridge>"
            "PSYCHIC_TONAL_WAV_BRIDGE=$<TARGET_FILE:tonal_shared_wav_diagnostic>"
            ${Python3_EXECUTABLE} -m unittest discover
            -s ${CMAKE_SOURCE_DIR}/tests -p test_shared_scene_runner.py)
    set_tests_properties(shared_scene_four_specialist_integration PROPERTIES
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        TIMEOUT 120)

    add_test(NAME tonal_antiphase_stereo_wav_regression
        COMMAND ${CMAKE_COMMAND} -E env
            "PSYCHIC_TONAL_WAV_BRIDGE=$<TARGET_FILE:tonal_shared_wav_diagnostic>"
            ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/test_tonal_wav_stereo.py)
    set_tests_properties(tonal_antiphase_stereo_wav_regression PROPERTIES
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        TIMEOUT 30)

    add_test(NAME shared_scene_counterfactual_diagnostics
        COMMAND ${CMAKE_COMMAND} -E env
            "PYTHONPATH=${CMAKE_SOURCE_DIR}"
            "PSYCHIC_BASS_WAV_BRIDGE=$<TARGET_FILE:bass_shared_wav_bridge>"
            "PSYCHIC_TONAL_WAV_BRIDGE=$<TARGET_FILE:tonal_shared_wav_diagnostic>"
            "PSYCHIC_COUNTERFACTUAL_REPORT=${CMAKE_CURRENT_BINARY_DIR}/shared-scene-counterfactual-report.json"
            ${Python3_EXECUTABLE} -m unittest discover
            -s ${CMAKE_SOURCE_DIR}/tests -p test_shared_scene_counterfactuals.py)
    set_tests_properties(shared_scene_counterfactual_diagnostics PROPERTIES
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        TIMEOUT 120)
endif()


# Evidence-limited whole-track bass spectral/dynamic character classification.
add_executable(bass_character_intelligence_tests bass_character_intelligence_tests.cpp)
target_include_directories(bass_character_intelligence_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(bass_character_intelligence_tests PRIVATE /fp:precise)
else()
    target_compile_options(bass_character_intelligence_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME bass_character_intelligence_tests COMMAND bass_character_intelligence_tests)


# Host-side harmonic virtual-bass policy and speaker-path DSP regression tests.
add_executable(harmonic_virtual_bass_tests harmonic_virtual_bass_tests.cpp)
target_include_directories(harmonic_virtual_bass_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(harmonic_virtual_bass_tests PRIVATE /fp:precise)
else()
    target_compile_options(harmonic_virtual_bass_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME harmonic_virtual_bass_tests COMMAND harmonic_virtual_bass_tests)


# Public C ABI for platform-supplied output route evidence.
add_executable(output_route_c_api_tests output_route_c_api_tests.cpp)
target_include_directories(output_route_c_api_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(output_route_c_api_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(output_route_c_api_tests PRIVATE /fp:precise)
else()
    target_compile_options(output_route_c_api_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET output_route_c_api_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:output_route_c_api_tests>)
endif()
add_test(NAME output_route_c_api_tests COMMAND output_route_c_api_tests)

# Stage 9: host-side autonomous intelligence aggregation.
add_executable(autonomous_intelligence_coordinator_tests autonomous_intelligence_coordinator_tests.cpp)
target_include_directories(autonomous_intelligence_coordinator_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(autonomous_intelligence_coordinator_tests PRIVATE /fp:precise)
else()
    target_compile_options(autonomous_intelligence_coordinator_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
add_test(NAME autonomous_intelligence_coordinator_tests COMMAND autonomous_intelligence_coordinator_tests)

# Public C ABI for unified autonomous intelligence decision and application.
add_executable(autonomous_intelligence_c_api_tests autonomous_intelligence_c_api_tests.cpp)
target_include_directories(autonomous_intelligence_c_api_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(autonomous_intelligence_c_api_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(autonomous_intelligence_c_api_tests PRIVATE /fp:precise)
else()
    target_compile_options(autonomous_intelligence_c_api_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET autonomous_intelligence_c_api_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:autonomous_intelligence_c_api_tests>)
endif()
add_test(NAME autonomous_intelligence_c_api_tests COMMAND autonomous_intelligence_c_api_tests)

# Calibrated, abstaining bass-character model inference C ABI.
add_executable(bass_character_model_c_api_tests bass_character_model_c_api_tests.cpp)
target_include_directories(bass_character_model_c_api_tests PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_link_libraries(bass_character_model_c_api_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(bass_character_model_c_api_tests PRIVATE /fp:precise)
else()
    target_compile_options(bass_character_model_c_api_tests PRIVATE -fexceptions -frtti -fno-fast-math)
endif()
if(WIN32 AND TARGET dsp_engine)
    add_custom_command(TARGET bass_character_model_c_api_tests POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:dsp_engine>
            $<TARGET_FILE_DIR:bass_character_model_c_api_tests>
        COMMENT "Copy dsp_engine.dll beside bass model API tests"
    )
endif()
add_test(NAME bass_character_model_c_api_tests COMMAND bass_character_model_c_api_tests)

# Deterministic 24-band Bark mapping and Nyquist support tests.
add_executable(psychoacoustic_bark_tests psychoacoustic_bark_tests.cpp)
target_include_directories(psychoacoustic_bark_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
target_link_libraries(psychoacoustic_bark_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(psychoacoustic_bark_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_bark_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_bark_tests COMMAND psychoacoustic_bark_tests)

# Deterministic directional Bark masking threshold tests.
add_executable(psychoacoustic_masking_tests psychoacoustic_masking_tests.cpp)
target_include_directories(psychoacoustic_masking_tests PRIVATE ${CMAKE_SOURCE_DIR}/src)
target_link_libraries(psychoacoustic_masking_tests PRIVATE dsp_engine)
if(MSVC)
    target_compile_options(psychoacoustic_masking_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_masking_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_masking_tests COMMAND psychoacoustic_masking_tests)

# Independent mathematical oracle for the level-dependent Bark spreading
# equation. Test-only: no production SPL estimator or masking path is added.
add_executable(psychoacoustic_level_dependent_reference_tests
    psychoacoustic_level_dependent_reference_tests.cpp)
if(MSVC)
    target_compile_options(psychoacoustic_level_dependent_reference_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_level_dependent_reference_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_level_dependent_reference_tests
    COMMAND psychoacoustic_level_dependent_reference_tests)

# Independent O(N^2) DFT oracle and one-sided power/Parseval contract tests.
# This remains test-only; it is not a production transform implementation.
add_executable(psychoacoustic_spectrum_reference_tests psychoacoustic_spectrum_reference_tests.cpp)
if(MSVC)
    target_compile_options(psychoacoustic_spectrum_reference_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_spectrum_reference_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_spectrum_reference_tests COMMAND psychoacoustic_spectrum_reference_tests)

# Pinned KISS FFT candidate, isolated to tests; no production DSP linkage.
add_library(psychoacoustic_kissfft_candidate STATIC
    third_party/kissfft/kiss_fft.c
    third_party/kissfft/kiss_fftr.c)
target_include_directories(psychoacoustic_kissfft_candidate PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft)
target_compile_definitions(psychoacoustic_kissfft_candidate
    PUBLIC kiss_fft_scalar=double
    PRIVATE
        KISS_FFT_MALLOC=psycho_fft_test_alloc
        KISS_FFT_FREE=psycho_fft_test_free)
if(MSVC)
    target_compile_options(psychoacoustic_kissfft_candidate PRIVATE
        /fp:precise
        /FI${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft/kiss_fft_test_allocator.h)
else()
    target_compile_options(psychoacoustic_kissfft_candidate PRIVATE
        -fno-fast-math
        -fno-strict-aliasing
        -include ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft/kiss_fft_test_allocator.h)
endif()

add_executable(psychoacoustic_kissfft_candidate_tests
    psychoacoustic_kissfft_candidate_tests.cpp)
target_link_libraries(psychoacoustic_kissfft_candidate_tests PRIVATE
    psychoacoustic_kissfft_candidate)
if(MSVC)
    target_compile_options(psychoacoustic_kissfft_candidate_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_kissfft_candidate_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_kissfft_candidate_tests
    COMMAND psychoacoustic_kissfft_candidate_tests)

# Manual, reproducible KISS FFT candidate benchmark. Not a CI timing test.
add_executable(psychoacoustic_kissfft_benchmark
    psychoacoustic_kissfft_benchmark.cpp)
target_link_libraries(psychoacoustic_kissfft_benchmark PRIVATE
    psychoacoustic_kissfft_candidate)
if(MSVC)
    target_compile_options(psychoacoustic_kissfft_benchmark PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_kissfft_benchmark PRIVATE -fno-fast-math)
endif()

# Pure digital-level conversion and fail-closed acoustic calibration fixtures.
add_executable(psychoacoustic_calibration_tests
    psychoacoustic_calibration_tests.cpp
    ../src/audio/psychoacoustic/calibration.cpp)
target_include_directories(psychoacoustic_calibration_tests PRIVATE
    ${CMAKE_SOURCE_DIR}/src)
if(MSVC)
    target_compile_options(psychoacoustic_calibration_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_calibration_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_calibration_tests
    COMMAND psychoacoustic_calibration_tests)

# Research-only PEAQ-style spreading and synthesis reference. This target is
# test-side only and is deliberately not linked into dsp_engine.
add_executable(psychoacoustic_peaq_reference_tests
    psychoacoustic_peaq_reference.cpp
    psychoacoustic_peaq_reference_tests.cpp
)
target_include_directories(psychoacoustic_peaq_reference_tests PRIVATE
    \${CMAKE_CURRENT_SOURCE_DIR}
)
if(MSVC)
    target_compile_options(psychoacoustic_peaq_reference_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_peaq_reference_tests PRIVATE -fexceptions -fno-rtti -fno-fast-math)
endif()
add_test(NAME psychoacoustic_peaq_reference_tests COMMAND psychoacoustic_peaq_reference_tests)


# Research-only, fixed-capacity spreading contract: tagged level domains,
# model/Bark identity validation, and fail-closed calibration checks.
add_executable(psychoacoustic_spreading_contract_tests
    psychoacoustic_spreading_contract_tests.cpp)
target_include_directories(psychoacoustic_spreading_contract_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_spreading_contract_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_spreading_contract_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_spreading_contract_tests
    COMMAND psychoacoustic_spreading_contract_tests)

 
# Research-only fixed-memory PEAQ-style adapter. The adapter and its vector
# oracle remain test-side and are deliberately not linked into dsp_engine.
add_executable(psychoacoustic_peaq_bounded_adapter_tests
    psychoacoustic_peaq_reference.cpp
    psychoacoustic_peaq_bounded_adapter_tests.cpp)
target_include_directories(psychoacoustic_peaq_bounded_adapter_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_peaq_bounded_adapter_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_peaq_bounded_adapter_tests PRIVATE
        -fexceptions -fno-rtti -fno-fast-math)
endif()
add_test(NAME psychoacoustic_peaq_bounded_adapter_tests
    COMMAND psychoacoustic_peaq_bounded_adapter_tests)


# Validate the promoted bounded Bark descriptor implementation. The same
# source is compiled into dsp_engine, but no playback/decision path calls it.
add_executable(psychoacoustic_tonality_features_tests
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/tonality_features.cpp
    psychoacoustic_tonality_features_tests.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/bark_bands.cpp)
target_include_directories(psychoacoustic_tonality_features_tests PRIVATE
    ${CMAKE_SOURCE_DIR}/src
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_tonality_features_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_tonality_features_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_tonality_features_tests
    COMMAND psychoacoustic_tonality_features_tests)
if(MSVC)
    target_compile_options(psychoacoustic_tonality_features_tests PRIVATE /UNDEBUG)
else()
    target_compile_options(psychoacoustic_tonality_features_tests PRIVATE -UNDEBUG)
endif()


# Validate the promoted bounded harmonic-comb implementation compiled into dsp_engine.
add_executable(psychoacoustic_harmonicity_tests
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    psychoacoustic_harmonicity_tests.cpp)
target_include_directories(psychoacoustic_harmonicity_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_harmonicity_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_harmonicity_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_harmonicity_tests
    COMMAND psychoacoustic_harmonicity_tests)


# Synthetic PSD grid-sensitivity sweep for the research harmonicity estimator.
# This quantifies bin quantization only; it is not a window/leakage experiment.
add_executable(psychoacoustic_harmonicity_resolution_tests
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    psychoacoustic_harmonicity_resolution_tests.cpp)
target_include_directories(psychoacoustic_harmonicity_resolution_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_harmonicity_resolution_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_harmonicity_resolution_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_harmonicity_resolution_tests
    COMMAND psychoacoustic_harmonicity_resolution_tests)


# Actual time-domain FFT window/leakage sensitivity for harmonicity evidence.
# Uses the isolated test-side KISS FFT candidate; no production linkage.
add_executable(psychoacoustic_harmonicity_window_tests
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    psychoacoustic_harmonicity_window_tests.cpp)
target_include_directories(psychoacoustic_harmonicity_window_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft)
target_link_libraries(psychoacoustic_harmonicity_window_tests PRIVATE
    psychoacoustic_kissfft_candidate)
if(MSVC)
    target_compile_options(psychoacoustic_harmonicity_window_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_harmonicity_window_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_harmonicity_window_tests
    COMMAND psychoacoustic_harmonicity_window_tests)


# Seeded time-domain noise-floor sweep for harmonicity evidence. The test
# reports status, f0 error, matched peaks, and score at controlled SNR levels.
# It is an estimator robustness characterization, not perceptual validation.
add_executable(psychoacoustic_harmonicity_noise_tests
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    psychoacoustic_harmonicity_noise_tests.cpp)
target_include_directories(psychoacoustic_harmonicity_noise_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft)
target_link_libraries(psychoacoustic_harmonicity_noise_tests PRIVATE
    psychoacoustic_kissfft_candidate)
if(MSVC)
    target_compile_options(psychoacoustic_harmonicity_noise_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_harmonicity_noise_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_harmonicity_noise_tests
    COMMAND psychoacoustic_harmonicity_noise_tests)


# Stiff-string-inspired inharmonicity sweep for harmonic-comb estimator.
# Actual time-domain synthesis and test-side FFT; no production linkage.
add_executable(psychoacoustic_harmonicity_inharmonicity_tests
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    psychoacoustic_harmonicity_inharmonicity_tests.cpp)
target_include_directories(psychoacoustic_harmonicity_inharmonicity_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft)
target_link_libraries(psychoacoustic_harmonicity_inharmonicity_tests PRIVATE
    psychoacoustic_kissfft_candidate)
if(MSVC)
    target_compile_options(psychoacoustic_harmonicity_inharmonicity_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_harmonicity_inharmonicity_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_harmonicity_inharmonicity_tests
    COMMAND psychoacoustic_harmonicity_inharmonicity_tests)

# Transient-duration, onset-placement, and decay sensitivity characterization
# for the harmonic-comb estimator. Test-side synthesis/FFT only.
add_executable(psychoacoustic_harmonicity_transient_tests
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    psychoacoustic_harmonicity_transient_tests.cpp)
target_include_directories(psychoacoustic_harmonicity_transient_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft)
target_link_libraries(psychoacoustic_harmonicity_transient_tests PRIVATE
    psychoacoustic_kissfft_candidate)
if(MSVC)
    target_compile_options(psychoacoustic_harmonicity_transient_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_harmonicity_transient_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_harmonicity_transient_tests
    COMMAND psychoacoustic_harmonicity_transient_tests)

# Offline forward temporal-masking kernel; parameters remain uncalibrated.
add_executable(psychoacoustic_forward_masking_tests
    psychoacoustic_forward_masking.cpp
    psychoacoustic_forward_masking_tests.cpp)
target_include_directories(psychoacoustic_forward_masking_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_forward_masking_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_forward_masking_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_forward_masking_tests
    COMMAND psychoacoustic_forward_masking_tests)


# Offline backward temporal-masking kernel; independent and uncalibrated.
add_executable(psychoacoustic_backward_masking_tests
    psychoacoustic_backward_masking.cpp
    psychoacoustic_backward_masking_tests.cpp)
target_include_directories(psychoacoustic_backward_masking_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_backward_masking_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_backward_masking_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_backward_masking_tests
    COMMAND psychoacoustic_backward_masking_tests)

# Offline backward-masking accumulation order comparison and oracle tests.
add_executable(psychoacoustic_backward_masking_accumulation_tests
    psychoacoustic_backward_masking.cpp
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_backward_masking_bounds.cpp
    psychoacoustic_backward_masking_accumulation.cpp
    psychoacoustic_backward_masking_accumulation_tests.cpp)
target_include_directories(psychoacoustic_backward_masking_accumulation_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_backward_masking_accumulation_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_backward_masking_accumulation_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_backward_masking_accumulation_tests
    COMMAND psychoacoustic_backward_masking_accumulation_tests)

# Offline forward-masking accumulation order comparison and oracle tests.
add_executable(psychoacoustic_forward_masking_accumulation_tests
    psychoacoustic_forward_masking.cpp
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_forward_masking_bounds.cpp
    psychoacoustic_forward_masking_accumulation.cpp
    psychoacoustic_forward_masking_accumulation_tests.cpp)
target_include_directories(psychoacoustic_forward_masking_accumulation_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_forward_masking_accumulation_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_forward_masking_accumulation_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_forward_masking_accumulation_tests
    COMMAND psychoacoustic_forward_masking_accumulation_tests)

# Half-open interval routing for forward/backward/simultaneous masking.
add_executable(psychoacoustic_temporal_routing_tests
    psychoacoustic_temporal_routing.cpp
    psychoacoustic_temporal_routing_tests.cpp)
target_include_directories(psychoacoustic_temporal_routing_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_temporal_routing_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_temporal_routing_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_temporal_routing_tests
    COMMAND psychoacoustic_temporal_routing_tests)


# Conservative temporal routing when event-boundary timestamps are uncertain.
add_executable(psychoacoustic_temporal_boundary_uncertainty_tests
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_temporal_boundary_uncertainty_tests.cpp)
target_include_directories(psychoacoustic_temporal_boundary_uncertainty_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_temporal_boundary_uncertainty_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_temporal_boundary_uncertainty_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_temporal_boundary_uncertainty_tests
    COMMAND psychoacoustic_temporal_boundary_uncertainty_tests)

# Deterministic interval propagation through the forward masking kernel.
add_executable(psychoacoustic_forward_masking_bounds_tests
    psychoacoustic_forward_masking.cpp
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_forward_masking_bounds.cpp
    psychoacoustic_forward_masking_bounds_tests.cpp)
target_include_directories(psychoacoustic_forward_masking_bounds_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_forward_masking_bounds_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_forward_masking_bounds_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_forward_masking_bounds_tests
    COMMAND psychoacoustic_forward_masking_bounds_tests)

# Deterministic interval propagation through the backward masking kernel.
add_executable(psychoacoustic_backward_masking_bounds_tests
    psychoacoustic_backward_masking.cpp
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_backward_masking_bounds.cpp
    psychoacoustic_backward_masking_bounds_tests.cpp)
target_include_directories(psychoacoustic_backward_masking_bounds_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_backward_masking_bounds_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_backward_masking_bounds_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_backward_masking_bounds_tests
    COMMAND psychoacoustic_backward_masking_bounds_tests)

# Unified, uncertainty-aware dispatch across temporal masking paths.
add_executable(psychoacoustic_temporal_masking_evaluator_tests
    psychoacoustic_forward_masking.cpp
    psychoacoustic_backward_masking.cpp
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_forward_masking_bounds.cpp
    psychoacoustic_backward_masking_bounds.cpp
    psychoacoustic_temporal_masking_evaluator.cpp
    psychoacoustic_temporal_masking_evaluator_tests.cpp)
target_include_directories(psychoacoustic_temporal_masking_evaluator_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_temporal_masking_evaluator_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_temporal_masking_evaluator_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_temporal_masking_evaluator_tests
    COMMAND psychoacoustic_temporal_masking_evaluator_tests)


# Fixed-capacity batch orchestration across forward/backward temporal paths.
add_executable(psychoacoustic_temporal_masking_batch_tests
    psychoacoustic_forward_masking.cpp
    psychoacoustic_backward_masking.cpp
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_forward_masking_bounds.cpp
    psychoacoustic_backward_masking_bounds.cpp
    psychoacoustic_temporal_masking_evaluator.cpp
    psychoacoustic_forward_masking_accumulation.cpp
    psychoacoustic_backward_masking_accumulation.cpp
    psychoacoustic_temporal_masking_batch.cpp
    psychoacoustic_temporal_masking_batch_tests.cpp)
target_include_directories(psychoacoustic_temporal_masking_batch_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_temporal_masking_batch_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_temporal_masking_batch_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_temporal_masking_batch_tests
    COMMAND psychoacoustic_temporal_masking_batch_tests)

# Independent scalar-oracle stress sweep through timing bounds and full batch routing.
add_executable(psychoacoustic_temporal_masking_oracle_tests
    psychoacoustic_forward_masking.cpp
    psychoacoustic_backward_masking.cpp
    psychoacoustic_temporal_boundary_uncertainty.cpp
    psychoacoustic_forward_masking_bounds.cpp
    psychoacoustic_backward_masking_bounds.cpp
    psychoacoustic_temporal_masking_evaluator.cpp
    psychoacoustic_forward_masking_accumulation.cpp
    psychoacoustic_backward_masking_accumulation.cpp
    psychoacoustic_temporal_masking_batch.cpp
    psychoacoustic_temporal_masking_oracle_tests.cpp)
target_include_directories(psychoacoustic_temporal_masking_oracle_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_temporal_masking_oracle_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_temporal_masking_oracle_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_temporal_masking_oracle_tests
    COMMAND psychoacoustic_temporal_masking_oracle_tests)


# Paired-channel binaural input contract and deterministic synthetic fixtures.
# Research-only: no production or callback linkage.
add_executable(psychoacoustic_binaural_input_tests
    psychoacoustic_binaural_input.cpp
    psychoacoustic_binaural_synthetic.cpp
    psychoacoustic_binaural_input_tests.cpp)
target_include_directories(psychoacoustic_binaural_input_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_binaural_input_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_binaural_input_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_binaural_input_tests
    COMMAND psychoacoustic_binaural_input_tests)


# Research-only low-level binaural cue estimators; kept out of production DSP.
add_executable(psychoacoustic_binaural_cues_tests
    psychoacoustic_binaural_input.cpp
    psychoacoustic_binaural_cues.cpp
    psychoacoustic_binaural_cues_tests.cpp)
target_include_directories(psychoacoustic_binaural_cues_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_binaural_cues_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_binaural_cues_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_binaural_cues_tests
    COMMAND psychoacoustic_binaural_cues_tests)

# These research tests use assert-based oracles. Keep assertions active even
# when the surrounding CI build selects a Release configuration.
if(MSVC)
    set(_psychoacoustic_assert_flag /UNDEBUG)
else()
    set(_psychoacoustic_assert_flag -UNDEBUG)
endif()
foreach(_target
    psychoacoustic_forward_masking_tests
    psychoacoustic_backward_masking_tests
    psychoacoustic_forward_masking_accumulation_tests
    psychoacoustic_backward_masking_accumulation_tests
    psychoacoustic_temporal_routing_tests
    psychoacoustic_temporal_boundary_uncertainty_tests
    psychoacoustic_forward_masking_bounds_tests
    psychoacoustic_backward_masking_bounds_tests
    psychoacoustic_temporal_masking_evaluator_tests
    psychoacoustic_temporal_masking_batch_tests
    psychoacoustic_temporal_masking_oracle_tests
    psychoacoustic_binaural_input_tests
    psychoacoustic_binaural_cues_tests)
    target_compile_options(${_target} PRIVATE ${_psychoacoustic_assert_flag})
endforeach()


# Research-only better-ear binaural masking baseline. Uses explicit,
# separately-decomposed target/masker components; not linked into dsp_engine.
add_executable(psychoacoustic_binaural_better_ear_tests
    psychoacoustic_binaural_input.cpp
    psychoacoustic_binaural_better_ear.cpp
    psychoacoustic_binaural_better_ear_tests.cpp)
target_include_directories(psychoacoustic_binaural_better_ear_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_binaural_better_ear_tests PRIVATE /fp:precise)
else()
    target_compile_options(psychoacoustic_binaural_better_ear_tests PRIVATE -fno-fast-math)
endif()
add_test(NAME psychoacoustic_binaural_better_ear_tests
    COMMAND psychoacoustic_binaural_better_ear_tests)
if(MSVC)
    target_compile_options(psychoacoustic_binaural_better_ear_tests PRIVATE /UNDEBUG)
else()
    target_compile_options(psychoacoustic_binaural_better_ear_tests PRIVATE -UNDEBUG)
endif()


# Research-only bounded equalization-cancellation candidate. Kept out of dsp_engine.
add_executable(psychoacoustic_binaural_ec_tests
    psychoacoustic_binaural_input.cpp
    psychoacoustic_binaural_better_ear.cpp
    psychoacoustic_binaural_ec.cpp
    psychoacoustic_binaural_ec_tests.cpp)
target_include_directories(psychoacoustic_binaural_ec_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_binaural_ec_tests PRIVATE /fp:precise /UNDEBUG)
else()
    target_compile_options(psychoacoustic_binaural_ec_tests PRIVATE -fno-fast-math -UNDEBUG)
endif()
add_test(NAME psychoacoustic_binaural_ec_tests
    COMMAND psychoacoustic_binaural_ec_tests)



# Held-out synthetic comparison across better-ear, EC, and temporal-contrast
# candidates. The models retain separate units/statuses; no winner is inferred.
add_executable(psychoacoustic_binaural_model_comparison_tests
    psychoacoustic_binaural_input.cpp
    psychoacoustic_binaural_better_ear.cpp
    psychoacoustic_binaural_ec.cpp
    psychoacoustic_binaural_cues.cpp
    psychoacoustic_binaural_temporal_contrast.cpp
    psychoacoustic_binaural_model_comparison_tests.cpp)
target_include_directories(psychoacoustic_binaural_model_comparison_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_binaural_model_comparison_tests PRIVATE
        /fp:precise /UNDEBUG)
else()
    target_compile_options(psychoacoustic_binaural_model_comparison_tests PRIVATE
        -fno-fast-math -UNDEBUG)
endif()
add_test(NAME psychoacoustic_binaural_model_comparison_tests
    COMMAND psychoacoustic_binaural_model_comparison_tests)

# Research-only target-versus-masker temporal-correlation contrast.
# Reuses the cue ITD primitive; not linked into production DSP.
add_executable(psychoacoustic_binaural_temporal_contrast_tests
    psychoacoustic_binaural_input.cpp
    psychoacoustic_binaural_cues.cpp
    psychoacoustic_binaural_temporal_contrast.cpp
    psychoacoustic_binaural_temporal_contrast_tests.cpp)
target_include_directories(psychoacoustic_binaural_temporal_contrast_tests PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(psychoacoustic_binaural_temporal_contrast_tests PRIVATE /fp:precise /UNDEBUG)
else()
    target_compile_options(psychoacoustic_binaural_temporal_contrast_tests PRIVATE -fno-fast-math -UNDEBUG)
endif()
add_test(NAME psychoacoustic_binaural_temporal_contrast_tests
    COMMAND psychoacoustic_binaural_temporal_contrast_tests)


# Research-only deterministic adaptive-perception drift and recovery harness.
# Synthetic feature observations only; not linked into production DSP.
add_executable(adaptive_perceptual_drift_tests
    adaptive_perceptual_drift_tests.cpp)
if(MSVC)
    target_compile_options(adaptive_perceptual_drift_tests PRIVATE /fp:precise /UNDEBUG)
else()
    target_compile_options(adaptive_perceptual_drift_tests PRIVATE
        -fno-fast-math -UNDEBUG)
endif()
add_test(NAME adaptive_perceptual_drift_tests
    COMMAND adaptive_perceptual_drift_tests)


# Research-only multi-feature adaptive evaluator with feature attribution,
# input-quality gating, model disagreement, held-out promotion and rollback.
add_executable(adaptive_perceptual_multifeature_tests
    adaptive_perceptual_multifeature_tests.cpp)
if(MSVC)
    target_compile_options(adaptive_perceptual_multifeature_tests PRIVATE /fp:precise /UNDEBUG)
else()
    target_compile_options(adaptive_perceptual_multifeature_tests PRIVATE
        -fno-fast-math -UNDEBUG)
endif()
add_test(NAME adaptive_perceptual_multifeature_tests
    COMMAND adaptive_perceptual_multifeature_tests)


# Research-only adaptive evidence lifecycle state-machine simulation.
# In-memory transactional semantics and crash injection; not durable storage.
add_executable(adaptive_evidence_lifecycle_tests
    adaptive_evidence_lifecycle_tests.cpp)
if(MSVC)
    target_compile_options(adaptive_evidence_lifecycle_tests PRIVATE /fp:precise /UNDEBUG)
else()
    target_compile_options(adaptive_evidence_lifecycle_tests PRIVATE -fno-fast-math -UNDEBUG)
endif()
add_test(NAME adaptive_evidence_lifecycle_tests
    COMMAND adaptive_evidence_lifecycle_tests)


# Research-only diagnostics distinguish transient surprise, supported drift,
# sustained novelty, and explicit sensor/context faults. Synthetic only.
add_executable(adaptive_perceptual_change_diagnostics_tests
    adaptive_perceptual_change_diagnostics_tests.cpp)
if(MSVC)
    target_compile_options(adaptive_perceptual_change_diagnostics_tests PRIVATE
        /fp:precise /UNDEBUG)
else()
    target_compile_options(adaptive_perceptual_change_diagnostics_tests PRIVATE
        -fno-fast-math -UNDEBUG)
endif()
add_test(NAME adaptive_perceptual_change_diagnostics_tests
    COMMAND adaptive_perceptual_change_diagnostics_tests)


# Bounded single-window Tonal PCM API. Offline/background only; caller-owned
# scratch buffers and anti-phase stereo regression are exercised here.
add_executable(tonal_pcm_window_tests
    tonal_pcm_window_tests.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/tonal_pcm_window.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/tonality_features.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/harmonicity.cpp
    ${CMAKE_SOURCE_DIR}/src/audio/psychoacoustic/bark_bands.cpp)
target_include_directories(tonal_pcm_window_tests PRIVATE
    ${CMAKE_SOURCE_DIR}/src
    ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(tonal_pcm_window_tests PRIVATE /fp:precise /UNDEBUG)
else()
    target_compile_options(tonal_pcm_window_tests PRIVATE -fno-fast-math -UNDEBUG)
endif()
add_test(NAME tonal_pcm_window_tests COMMAND tonal_pcm_window_tests)
