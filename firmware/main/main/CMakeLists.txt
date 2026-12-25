idf_component_register(SRCS main.cpp bluetooth.cpp radio.cpp
    REQUIRES core bt esp_driver_gpio esp_driver_i2c esp_driver_i2s esp_driver_uart
             esp_driver_usb_serial_jtag nvs_flash)
