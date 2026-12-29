idf_component_register(SRCS main.cpp phones.cpp REQUIRES core bt esp_wifi esp_driver_uart nvs_flash)

# Off by default. Leave the normal protocol and console configuration alone.
if(DEFINED SKYWATCH_C5_BENCH)
    if(NOT SKYWATCH_C5_BENCH MATCHES "^(ble|(wifi|both)-(hop|vary|equal|1|6|11|44|149))$")
        message(FATAL_ERROR "Use ble or {wifi,both}-{hop,vary,equal,1,6,11,44,149} for SKYWATCH_C5_BENCH")
    endif()
    target_link_libraries(${COMPONENT_LIB} PRIVATE idf::esp_driver_usb_serial_jtag idf::esp_timer)
    target_sources(${COMPONENT_LIB} PRIVATE bench.cpp)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE SKYWATCH_C5_BENCH="${SKYWATCH_C5_BENCH}")
endif()
