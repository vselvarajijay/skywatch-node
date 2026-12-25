cmake_minimum_required(VERSION 3.13)
set(PICO_BOARD_HEADER_DIRS ${CMAKE_CURRENT_LIST_DIR})
include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)
project(radio_board C CXX ASM)
set(CMAKE_C_STANDARD 11)

pico_sdk_init()

add_executable(radio_board
    main.c audio.c adsb.c commands.c ptt.c radio.c si5351.c usb_descriptors.c)
pico_generate_pio_header(radio_board ${CMAKE_CURRENT_LIST_DIR}/i2s.pio)
target_include_directories(radio_board PRIVATE ${CMAKE_CURRENT_LIST_DIR})
target_compile_options(radio_board PRIVATE -Wall -Wextra -Werror)
target_link_libraries(radio_board PRIVATE
    pico_stdlib pico_unique_id hardware_adc hardware_dma hardware_i2c hardware_pio hardware_pwm
    hardware_uart hardware_watchdog tinyusb_device)
# Run from RAM so the flash chip and its clock are quiet while the receivers listen.
pico_set_binary_type(radio_board copy_to_ram)
pico_add_extra_outputs(radio_board)
