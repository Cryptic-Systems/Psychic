add_executable(psychic_extract_track_features extract_track_features.cpp)
target_include_directories(psychic_extract_track_features PRIVATE
    ${PROJECT_SOURCE_DIR}/src
    ${PROJECT_SOURCE_DIR}/src/core
    ${PROJECT_SOURCE_DIR}/include
)
if(UNIX AND NOT ANDROID)
    find_package(Threads QUIET)
    if(Threads_FOUND)
        target_link_libraries(psychic_extract_track_features PRIVATE Threads::Threads)
    endif()
endif()
if(MSVC)
    set_source_files_properties(extract_track_features.cpp PROPERTIES COMPILE_OPTIONS "/fp:precise")
else()
    set_source_files_properties(extract_track_features.cpp PROPERTIES COMPILE_OPTIONS "-fno-fast-math")
endif()
