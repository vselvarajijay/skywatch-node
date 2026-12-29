set(sources adsbee.cpp audio.cpp contacts.cpp csbee.cpp framing.cpp phone_link.cpp protocol.cpp
    receiver.cpp remote_id.cpp si5351.cpp voice.cpp)

if(ESP_PLATFORM)
    idf_component_register(SRCS ${sources} INCLUDE_DIRS .)
    target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_20)
else()
    add_library(core ${sources})
    target_include_directories(core PUBLIC .)
    target_compile_features(core PUBLIC cxx_std_20)
    target_compile_options(core PRIVATE -Wall -Wextra -Wconversion -Wno-sign-conversion -Werror)
endif()
